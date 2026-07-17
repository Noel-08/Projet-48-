"""CLI PatchPilot AI.

Exemples ::
    python -m patchpilot.cli download
    python -m patchpilot.cli index --data data/BugsInPy --out data/index
    python -m patchpilot.cli submit --description "..." --target examples/demo_project
    python -m patchpilot.cli serve
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agents.orchestrator import PatchPilotOrchestrator
from .config import load_settings
from .index_builder import build_index
from .reporting import render_markdown, save_report
from .schemas import Ticket


def _load_orchestrator(args) -> PatchPilotOrchestrator:
    settings = load_settings(args.config)
    index_dir = Path(args.index_dir or settings.index_dir)
    try:
        return PatchPilotOrchestrator.from_index(index_dir, settings)
    except Exception as exc:
        print(
            f"[avertissement] index introuvable ({exc}) — mode sans RAG",
            file=sys.stderr,
        )
        return PatchPilotOrchestrator(settings=settings)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="patchpilot")
    parser.add_argument("--config", default=None, help="fichier YAML de config")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dl = sub.add_parser("download", help="télécharge BugsInPy")
    p_dl.add_argument("--data-path", default="data")

    p_ix = sub.add_parser("index", help="construit l'index vectoriel")
    p_ix.add_argument("--data", default="data/BugsInPy")
    p_ix.add_argument("--out", default="data/index")
    p_ix.add_argument("--embedder", default="auto")
    p_ix.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    p_ix.add_argument("--projects", nargs="*", default=None)
    p_ix.add_argument("--max-bugs", type=int, default=None)

    p_sb = sub.add_parser("submit", help="soumet un ticket")
    p_sb.add_argument("--title", default="")
    p_sb.add_argument("--description", default=None)
    p_sb.add_argument("--ticket-file", default=None, help="fichier texte du ticket")
    p_sb.add_argument("--project", default=None)
    p_sb.add_argument("--target", default=None, help="projet Python à réparer")
    p_sb.add_argument("--index-dir", default=None)
    p_sb.add_argument("--json-out", default=None)
    p_sb.add_argument("--report-out", default=None)

    p_sv = sub.add_parser("serve", help="lance l'API FastAPI")
    p_sv.add_argument("--host", default="127.0.0.1")
    p_sv.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)

    if args.cmd == "download":
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
        from download_bugsinpy import download_dataset

        download_dataset(args.data_path)
        return 0

    if args.cmd == "index":
        retriever = build_index(
            data_path=args.data,
            out_dir=args.out,
            embedder_kind=args.embedder,
            model_name=args.model,
            projects=args.projects,
            max_bugs=args.max_bugs,
        )
        print(f"Index construit : {len(retriever.documents)} bugs -> {args.out}")
        return 0

    if args.cmd == "submit":
        description = args.description
        if args.ticket_file:
            description = Path(args.ticket_file).read_text(encoding="utf-8")
        if not description:
            print("Erreur : --description ou --ticket-file requis", file=sys.stderr)
            return 2
        orchestrator = _load_orchestrator(args)
        ticket = Ticket(
            title=args.title,
            description=description,
            project=args.project,
            target_path=args.target,
        )
        report = orchestrator.run(ticket)
        print(render_markdown(report))
        if args.json_out:
            Path(args.json_out).write_text(
                report.model_dump_json(indent=2), encoding="utf-8"
            )
        if args.report_out:
            save_report(report, args.report_out)
            print(f"\nRapport écrit -> {args.report_out}", file=sys.stderr)
        return 0 if report.final_patch else 1

    if args.cmd == "serve":
        import uvicorn

        from .api.main import create_app

        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
