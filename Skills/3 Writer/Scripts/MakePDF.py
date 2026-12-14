#!/usr/bin/env python3
"""One command: approved JSON → letter text → check_letter → PDF, then print the user message."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Approve import approve_letter
from Lib.Configutil import config_language
from Lib.Docs import default_output_paths
from Lib.Letter import make_pdf
from Lib.Outline import OutlineError, hydrate_fixed_outline
from Lib.Paths import job_folder, pending_path, project_root, tracker_path
from Lib.Status import Status
from Lib.Tracker import set_status
from Lib.WritingMemory import record_approved_outline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Cover Letter (and tailored CV) PDFs from the approved JSON")
    parser.add_argument("--input", required=True, help="Approved outline JSON")
    parser.add_argument("--cv", default="", help="Path to master CV YAML (defaults to Profile/CV.yaml when cv block is present)")
    parser.add_argument("--jd", default="", help="Optional path to raw JD text file to verify bolded skill items")
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="", help="zh or en for the user-facing message")
    parser.add_argument("--outdir", default="", help="Override Data/Cover Letter/<No> <Short Company>/")
    parser.add_argument("--name", default="", help="Candidate name if not in the JSON")
    parser.add_argument("--banned", action="append", default=[], help="Previous company name; repeatable")
    parser.add_argument("--no-status", action="store_true", help="Do not update tracker status")
    parser.add_argument("--draft-only", action="store_true", help="Set Drafts Ready instead of one-step Approved")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    source = Path(args.input)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"Cannot read {source}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit("Outline JSON must be an object")
    company = str(data.get("company") or "").strip()
    job_no = str(data.get("job_no") or "").strip()
    folder = Path(args.outdir) if args.outdir else job_folder(root, job_no or "000", company)
    language = config_language(root, args.language or data.get("language") or None)

    cv_path: Path | None = Path(args.cv) if args.cv else None
    jd_text: str | None = None
    if args.jd:
        jd_path = Path(args.jd)
        try:
            jd_text = jd_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SystemExit(f"Cannot read JD file {jd_path}: {exc}") from exc

    try:
        payload = make_pdf(
            data,
            folder,
            name=args.name,
            banned_names=args.banned,
            root=root,
            language=language,
            cv_data=cv_path,
            jd_text=jd_text,
        )
    except OutlineError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    out_paths = default_output_paths(folder, company)
    out_paths["check"].write_text(json.dumps(payload["check"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if payload.get("cv_check") is not None:
        out_paths["cv_check"].write_text(
            json.dumps(payload["cv_check"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if not payload["ok"]:
        err_report = {"cover_letter": payload["check"]}
        if payload.get("cv_check") is not None:
            err_report["cv"] = payload["cv_check"]
        print(json.dumps(err_report, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    if not args.no_status and job_no and tracker_path(root).is_file():
        if args.draft_only:
            set_status(tracker_path(root), job_no, {"Status": Status.DRAFTS_READY.value})
            print(payload["message"])
        else:
            next_msg = approve_letter(
                tracker_path(root),
                job_no,
                language=language,
                pending_path=pending_path(root),
            )
            try:
                hydrated = hydrate_fixed_outline(data, root=root)
                record_approved_outline(root, hydrated, job_no=job_no, company=company)
            except Exception:
                pass
            paths_info = payload["message"].split("\n\n")
            path_block = paths_info[1] if len(paths_info) > 1 else ""
            if path_block:
                print(f"{next_msg}\n\n{path_block}")
            else:
                print(next_msg)
    else:
        print(payload["message"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
