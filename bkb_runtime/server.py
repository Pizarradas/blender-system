"""Servidor JSON Lines agnóstico de agente sobre stdin/stdout."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from .contracts import PROTOCOL_VERSION
from .extensions import discover_extensions
from .registry import list_recipes
from .runner import BlenderRunError, run_headless


def dispatch(message: dict[str, Any]) -> dict[str, Any]:
    request_id = message.get("id")
    method = message.get("method")
    params = message.get("params", {})
    try:
        if method == "capabilities":
            result = {
                "protocol": "bkb-jsonl",
                "protocol_version": PROTOCOL_VERSION,
                "transport": "stdio",
                "methods": ["capabilities", "recipes.list", "extensions.inspect", "blender.run"],
            }
        elif method == "recipes.list":
            result = list_recipes()
        elif method == "extensions.inspect":
            if not isinstance(params, dict) or not isinstance(params.get("paths"), list):
                raise ValueError("params.paths must be an array")
            result = discover_extensions(params["paths"])
        elif method == "blender.run":
            if not isinstance(params, dict):
                raise ValueError("params must be an object")
            result = run_headless(
                Path(params["blender"]),
                params["request"],
                timeout=int(params.get("timeout", 300)),
            )
        else:
            raise ValueError(f"unknown method: {method!r}")
        return {"id": request_id, "result": result, "error": None}
    except BlenderRunError as exc:
        return {"id": request_id, "result": exc.result, "error": str(exc)}
    except Exception as exc:
        return {
            "id": request_id,
            "result": None,
            "error": {"type": type(exc).__name__, "message": str(exc)},
        }


def serve(input_stream: TextIO = sys.stdin, output_stream: TextIO = sys.stdout) -> None:
    for line in input_stream:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
            if not isinstance(message, dict):
                raise ValueError("message must be an object")
            response = dispatch(message)
        except Exception as exc:
            response = {
                "id": None,
                "result": None,
                "error": {"type": type(exc).__name__, "message": str(exc)},
            }
        output_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
        output_stream.flush()


if __name__ == "__main__":
    serve()
