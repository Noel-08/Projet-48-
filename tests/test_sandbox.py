import pytest

from patchpilot.sandbox.runner import (
    PatchApplyError,
    SandboxRunner,
    apply_unified_diff,
)
from patchpilot.schemas import TestStatus

GUARD_PATCH = """\
--- a/mini_request.py
+++ b/mini_request.py
@@ -8,6 +8,8 @@
 def parse_headers(raw_headers):
     \"\"\"Transforme une liste de lignes 'Clé: Valeur' en dict.\"\"\"
     headers = {}
+    if not raw_headers:
+        return {}
     for line in raw_headers:
         key, _, value = line.partition(":")
         headers[key.strip()] = value.strip()
"""


def test_baseline_has_two_failures(demo_project):
    with SandboxRunner(demo_project, timeout_s=60) as sandbox:
        result = sandbox.run_tests()
    assert result.status == TestStatus.FAILURE
    assert result.passed == 2
    assert result.failed == 2
    assert len(result.failures) == 2


def test_patch_fixes_failures_without_regression(demo_project):
    with SandboxRunner(demo_project, timeout_s=60) as sandbox:
        before = sandbox.run_tests()
        sandbox.apply_patch(GUARD_PATCH)
        after = sandbox.run_tests()
    assert after.status == TestStatus.SUCCESS
    assert after.passed == 4
    assert after.failed == 0


def test_reset_restores_original_state(demo_project):
    with SandboxRunner(demo_project, timeout_s=60) as sandbox:
        sandbox.apply_patch(GUARD_PATCH)
        sandbox.reset()
        result = sandbox.run_tests()
    assert result.failed == 2


def test_invalid_patch_raises(demo_project):
    with SandboxRunner(demo_project, timeout_s=60) as sandbox:
        with pytest.raises(PatchApplyError):
            sandbox.apply_patch("ceci n'est pas un diff unifié")


def test_python_fallback_applier(tmp_path):
    target = tmp_path / "mod.py"
    target.write_text("a = 1\nb = 2\n", encoding="utf-8")
    apply_unified_diff(
        "--- a/mod.py\n+++ b/mod.py\n@@ -1,2 +1,2 @@\n a = 1\n-b = 2\n+b = 3\n",
        tmp_path,
    )
    assert target.read_text(encoding="utf-8") == "a = 1\nb = 3\n"


def test_timeout_is_reported(tmp_path):
    (tmp_path / "test_slow.py").write_text(
        "import time\n\ndef test_slow():\n    time.sleep(30)\n", encoding="utf-8"
    )
    with SandboxRunner(tmp_path, timeout_s=3) as sandbox:
        result = sandbox.run_tests()
    assert result.status == TestStatus.TEST_ERROR
    assert "Timeout" in result.output
