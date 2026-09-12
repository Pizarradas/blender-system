"""Ejecución aislada de solicitudes BKB en Blender headless."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .contracts import validate_request


class BlenderRunError(RuntimeError):
    def __init__(self, message: str, result: dict[str, Any]):
        super().__init__(message)
        self.result = result


def build_command(blender: Path, request: dict[str, Any], request_path: Path, report_path: Path) -> list[str]:
    worker = Path(__file__).resolve().with_name("worker.py")
    command = [str(blender), "--background", "--factory-startup"]
    blend_path = request["execution"].get("blend_path")
    if blend_path:
        command.append(str(Path(blend_path).resolve()))
    command.extend(
        ["--python-exit-code", "1", "--python", str(worker), "--", str(request_path), str(report_path)]
    )
    return command


def run_headless(blender: str | Path, request: dict[str, Any], timeout: int = 300) -> dict[str, Any]:
    validate_request(request)
    executable = Path(blender).resolve()
    if not executable.is_file():
        raise FileNotFoundError(f"Blender executable not found: {executable}")
    with tempfile.TemporaryDirectory(prefix="bkb-") as folder:
        temporary = Path(folder)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        command = build_command(executable, request, request_path, report_path)
        process = subprocess.run(command, capture_output=True, text=True, timeout=timeout, shell=False)
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else None
        result = {
            "command": command,
            "returncode": process.returncode,
            "report": report,
            "stdout_tail": process.stdout[-4000:],
            "stderr_tail": process.stderr[-4000:],
        }
        if process.returncode != 0 or not report or report.get("status") not in {"ok", "dry_run"}:
            raise BlenderRunError("Blender execution failed", result)
        return result
