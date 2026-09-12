"""Contratos mínimos compartidos por CLI, stdio y procesos de Blender."""

from __future__ import annotations

from typing import Any

PROTOCOL_VERSION = "1.0"
ALLOWED_OPERATIONS = {"probe", "execute"}


class ContractError(ValueError):
    """Una solicitud no satisface el protocolo BKB."""


def validate_request(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError("request must be an object")
    required = {"protocol_version", "request_id", "operation", "recipe_id", "parameters", "execution"}
    missing = sorted(required - value.keys())
    unknown = sorted(value.keys() - required)
    if missing:
        raise ContractError(f"missing fields: {', '.join(missing)}")
    if unknown:
        raise ContractError(f"unknown fields: {', '.join(unknown)}")
    if value["protocol_version"] != PROTOCOL_VERSION:
        raise ContractError(
            f"unsupported protocol_version {value['protocol_version']!r}; expected {PROTOCOL_VERSION!r}"
        )
    if not isinstance(value["request_id"], str) or not value["request_id"].strip():
        raise ContractError("request_id must be a non-empty string")
    if value["operation"] not in ALLOWED_OPERATIONS:
        raise ContractError(f"unsupported operation: {value['operation']!r}")
    if not isinstance(value["recipe_id"], str) or not value["recipe_id"]:
        raise ContractError("recipe_id must be a non-empty string")
    if not isinstance(value["parameters"], dict):
        raise ContractError("parameters must be an object")
    execution = value["execution"]
    if not isinstance(execution, dict):
        raise ContractError("execution must be an object")
    allowed_execution = {"dry_run", "blend_path"}
    unknown_execution = sorted(execution.keys() - allowed_execution)
    if unknown_execution:
        raise ContractError(f"unknown execution fields: {', '.join(unknown_execution)}")
    if not isinstance(execution.get("dry_run"), bool):
        raise ContractError("execution.dry_run must be a boolean")
    blend_path = execution.get("blend_path")
    if blend_path is not None and not isinstance(blend_path, str):
        raise ContractError("execution.blend_path must be a string or null")
    return value
