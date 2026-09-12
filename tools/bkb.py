#!/usr/bin/env python3
"""CLI humana y automatizable del runtime BKB."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bkb_runtime.contracts import PROTOCOL_VERSION  # noqa: E402
from bkb_runtime.extensions import discover_extensions  # noqa: E402
from bkb_runtime.registry import list_recipes  # noqa: E402
from bkb_runtime.runner import BlenderRunError, run_headless  # noqa: E402


def request_for(args: argparse.Namespace) -> dict:
    return {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": args.request_id or str(uuid.uuid4()),
        "operation": "probe",
        "recipe_id": "RCP-CORE-001",
        "parameters": {},
        "execution": {
            "dry_run": bool(args.dry_run),
            "blend_path": str(Path(args.blend).resolve()) if args.blend else None,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Blender Agent Knowledge Base runtime")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("capabilities")
    sub.add_parser("recipes")
    extensions = sub.add_parser("extensions")
    extensions.add_argument("--path", action="append", required=True)
    probe = sub.add_parser("probe")
    probe.add_argument("--blender", required=True)
    probe.add_argument("--blend")
    probe.add_argument("--request-id")
    probe.add_argument("--dry-run", action="store_true")
    probe.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()

    if args.command == "capabilities":
        value = {
            "protocol": "bkb-jsonl",
            "protocol_version": PROTOCOL_VERSION,
            "transports": ["cli", "stdio"],
            "recipes": len(list_recipes()),
        }
    elif args.command == "recipes":
        value = list_recipes()
    elif args.command == "extensions":
        value = discover_extensions(args.path)
    else:
        try:
            value = run_headless(args.blender, request_for(args), timeout=args.timeout)["report"]
        except BlenderRunError as exc:
            print(json.dumps(exc.result, ensure_ascii=False, indent=2), file=sys.stderr)
            return 2
    print(json.dumps(value, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
