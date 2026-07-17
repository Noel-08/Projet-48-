"""Exécution sécurisée des tests dans une copie isolée du projet cible.

- copie du projet dans un répertoire temporaire (le code original n'est
  jamais modifié) ;
- application de patchs au format diff unifié (``git apply`` puis repli
  sur un appliqueur Python interne) ;
- exécution de pytest en sous-processus avec timeout ;
- rapport structuré (pass/fail, régressions) via JUnit XML.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from ..schemas import TestResult, TestStatus

_OUTPUT_TAIL_CHARS = 4000


# --------------------------------------------------------------------------- #
# Application de diff unifié (repli sans binaire git)                          #
# --------------------------------------------------------------------------- #
class PatchApplyError(Exception):
    pass


_HUNK_RE = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _apply_file_hunks(old_lines: list[str], hunks: list[dict]) -> list[str]:
    new_lines: list[str] = []
    cursor = 0  # index dans old_lines
    for hunk in hunks:
        start = hunk["old_start"] - 1
        # recopie les lignes inchangées avant le hunk
        if start < cursor:
            raise PatchApplyError("Hunks qui se chevauchent")
        new_lines.extend(old_lines[cursor:start])
        pos = start
        for op, content in hunk["lines"]:
            if op in (" ", "-"):
                if pos >= len(old_lines):
                    raise PatchApplyError("Contexte hors limites")
                # vérifie que le contexte / la suppression correspondent
                if old_lines[pos].rstrip("\n") != content.rstrip("\n"):
                    raise PatchApplyError(
                        f"Contexte inattendu ligne {pos + 1} : "
                        f"{old_lines[pos].rstrip()!r} != {content.rstrip()!r}"
                    )
                if op == " ":
                    new_lines.append(old_lines[pos])
                pos += 1
            elif op == "+":
                new_lines.append(content)
        cursor = pos
    new_lines.extend(old_lines[cursor:])
    return new_lines


def apply_unified_diff(diff_text: str, root: Path) -> None:
    """Applique un diff unifié simple (fichiers multiples supportés)."""
    # découpe le diff en sections par fichier
    sections: list[list[str]] = []
    current: list[str] = []
    for line in diff_text.splitlines(keepends=True):
        if line.startswith("--- ") and current:
            sections.append(current)
            current = []
        if line.startswith(("diff --git", "--- ", "+++ ", "@@", " ", "+", "-", "\\")):
            current.append(line)
    if current:
        sections.append(current)

    if not sections:
        raise PatchApplyError("Aucune section de fichier dans le diff")

    for section in sections:
        old_name = new_name = None
        hunks: list[dict] = []
        hunk: dict | None = None
        for line in section:
            if line.startswith("--- "):
                old_name = line[4:].strip().removeprefix("a/").split("\t")[0]
            elif line.startswith("+++ "):
                new_name = line[4:].strip().removeprefix("b/").split("\t")[0]
            elif line.startswith("@@"):
                m = _HUNK_RE.search(line)
                if not m:
                    raise PatchApplyError(f"En-tête de hunk invalide : {line}")
                hunk = {"old_start": int(m.group(1)), "lines": []}
                hunks.append(hunk)
            elif hunk is not None and line.startswith((" ", "-", "+")):
                hunk["lines"].append((line[0], line[1:]))

        target_rel = new_name or old_name
        if not target_rel or not hunks:
            raise PatchApplyError("Section de diff incomplète")
        target = root / target_rel
        old_lines = (
            target.read_text(encoding="utf-8").splitlines(keepends=True)
            if target.exists()
            else []
        )
        merged = _apply_file_hunks(old_lines, hunks)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("".join(merged), encoding="utf-8")


# --------------------------------------------------------------------------- #
# Sandbox                                                                      #
# --------------------------------------------------------------------------- #
class SandboxRunner:
    """Copie isolée d'un projet Python pour tester des patchs."""

    def __init__(self, target_path: str | Path, timeout_s: int = 120):
        self.target_path = Path(target_path).resolve()
        if not self.target_path.is_dir():
            raise FileNotFoundError(f"Projet cible introuvable : {target_path}")
        self.timeout_s = timeout_s
        self._tmp: tempfile.TemporaryDirectory | None = None
        self.workdir: Path | None = None

    # Context manager ----------------------------------------------------- #
    def __enter__(self) -> "SandboxRunner":
        self._tmp = tempfile.TemporaryDirectory(prefix="patchpilot_")
        self.workdir = Path(self._tmp.name) / self.target_path.name
        shutil.copytree(self.target_path, self.workdir)
        return self

    def __exit__(self, *exc) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()
        self._tmp = None
        self.workdir = None

    # ------------------------------------------------------------------ #
    def reset(self) -> None:
        """Restaure la copie de travail à l'état initial."""
        if self.workdir is None:
            raise RuntimeError("Sandbox non initialisée (utiliser 'with')")
        shutil.rmtree(self.workdir)
        shutil.copytree(self.target_path, self.workdir)

    # ------------------------------------------------------------------ #
    def apply_patch(self, diff_text: str) -> None:
        """Applique un patch ; lève PatchApplyError si non applicable."""
        if self.workdir is None:
            raise RuntimeError("Sandbox non initialisée")
        patch_file = self.workdir / ".patchpilot.diff"
        patch_file.write_text(diff_text, encoding="utf-8")
        try:
            proc = subprocess.run(
                ["git", "apply", "--whitespace=fix", str(patch_file)],
                cwd=self.workdir,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0:
                return
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
        # Repli : appliqueur Python interne
        apply_unified_diff(diff_text, self.workdir)

    # ------------------------------------------------------------------ #
    def run_tests(self, test_path: str | None = None) -> TestResult:
        """Exécute pytest dans la sandbox et produit un rapport structuré."""
        if self.workdir is None:
            raise RuntimeError("Sandbox non initialisée")
        report_xml = self.workdir / ".patchpilot_junit.xml"
        cmd = [
            sys.executable, "-m", "pytest", "-q", "--tb=short",
            f"--junitxml={report_xml}",
        ]
        if test_path:
            cmd.append(test_path)
        start = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                cwd=self.workdir,
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
            )
        except subprocess.TimeoutExpired:
            return TestResult(
                status=TestStatus.TEST_ERROR,
                output=f"Timeout après {self.timeout_s}s",
                duration_s=self.timeout_s,
            )
        duration = time.monotonic() - start
        output = (proc.stdout + proc.stderr)[-_OUTPUT_TAIL_CHARS:]
        result = self._parse_junit(report_xml, output)
        result.duration_s = round(duration, 2)
        return result

    # ------------------------------------------------------------------ #
    @staticmethod
    def _parse_junit(report_xml: Path, output: str) -> TestResult:
        if not report_xml.exists():
            return TestResult(status=TestStatus.TEST_ERROR, output=output)
        try:
            tree = ET.parse(report_xml)
        except ET.ParseError:
            return TestResult(status=TestStatus.TEST_ERROR, output=output)
        root = tree.getroot()
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        passed = failed = 0
        failures: list[str] = []
        for suite in suites:
            n_tests = int(suite.get("tests", 0))
            n_fail = int(suite.get("failures", 0))
            n_err = int(suite.get("errors", 0))
            n_skip = int(suite.get("skipped", 0))
            failed += n_fail + n_err
            passed += n_tests - n_fail - n_err - n_skip
            for case in suite.iter("testcase"):
                for bad in list(case.iter("failure")) + list(case.iter("error")):
                    name = f"{case.get('classname', '')}::{case.get('name', '')}"
                    first_line = (bad.text or "").strip().splitlines()
                    failures.append(
                        f"{name} — {first_line[-1] if first_line else ''}".strip(" —")
                    )
        status = TestStatus.SUCCESS if failed == 0 else TestStatus.FAILURE
        return TestResult(
            status=status, passed=passed, failed=failed,
            failures=failures, output=output,
        )
