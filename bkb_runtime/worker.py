"""Worker cargado dentro del Python embebido de Blender."""

from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path


def _arguments() -> tuple[Path, Path]:
    if "--" not in sys.argv:
        raise ValueError("worker requires: -- REQUEST_JSON REPORT_JSON")
    extra = sys.argv[sys.argv.index("--") + 1 :]
    if len(extra) != 2:
        raise ValueError("worker requires exactly two arguments")
    return Path(extra[0]).resolve(), Path(extra[1]).resolve()


def main() -> int:
    request_path, report_path = _arguments()
    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    import bpy

    from bkb_runtime.contracts import validate_request
    from bkb_runtime.registry import get_recipe

    request = json.loads(request_path.read_text(encoding="utf-8"))
    report = {
        "protocol_version": "1.0",
        "request_id": request.get("request_id", "unknown"),
        "status": "error",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "blender": {
            "version": bpy.app.version_string,
            "version_tuple": list(bpy.app.version),
            "background": bool(bpy.app.background),
        },
        "recipe_id": request.get("recipe_id"),
        "effects": [],
        "verification": {"passed": 0, "failed": 0, "checks": []},
        "data": None,
        "error": None,
    }
    try:
        validate_request(request)
        recipe = get_recipe(request["recipe_id"])
        if tuple(bpy.app.version[:2]) < recipe.version_min:
            raise RuntimeError(
                f"Blender {bpy.app.version_string} is below recipe minimum "
                f"{recipe.version_min[0]}.{recipe.version_min[1]}"
            )
        if request["operation"] != recipe.operation:
            raise RuntimeError(
                f"operation {request['operation']!r} does not match recipe operation {recipe.operation!r}"
            )
        if request["execution"]["dry_run"] and recipe.mutates_scene:
            report["status"] = "dry_run"
            report["effects"] = list(recipe.effects)
            report["verification"] = {
                "passed": 1,
                "failed": 0,
                "checks": ["mutation skipped in dry_run"],
            }
        else:
            before_dirty = bool(bpy.data.is_dirty)
            report["data"] = recipe.handler(bpy, request["parameters"])
            after_dirty = bool(bpy.data.is_dirty)
            if not recipe.mutates_scene and after_dirty != before_dirty:
                raise AssertionError("read-only recipe changed bpy.data.is_dirty")
            report["status"] = "ok"
            report["effects"] = list(recipe.effects)
            report["verification"] = {
                "passed": 2,
                "failed": 0,
                "checks": ["recipe completed", "declared mutation policy respected"],
            }
    except Exception as exc:
        report["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
        report["verification"]["failed"] += 1
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("BKB_REPORT " + json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] in {"ok", "dry_run"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
