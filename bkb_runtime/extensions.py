"""Descubrimiento explícito de extensiones BKB instaladas fuera del núcleo."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

from .contracts import PROTOCOL_VERSION
from .registry import register_recipe


class ExtensionError(ValueError):
    """Un manifiesto o módulo de extensión no es válido."""


def read_manifest(extension_dir: str | Path) -> dict[str, Any]:
    root = Path(extension_dir).resolve()
    manifest_path = root / "bkb-extension.json"
    if not manifest_path.is_file():
        raise ExtensionError(f"manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    required = {"schema_version", "id", "version", "title", "domains", "knowledge", "recipe_modules"}
    missing = sorted(required - manifest.keys())
    unknown = sorted(manifest.keys() - required)
    if missing:
        raise ExtensionError(f"missing manifest fields: {', '.join(missing)}")
    if unknown:
        raise ExtensionError(f"unknown manifest fields: {', '.join(unknown)}")
    if manifest["schema_version"] != PROTOCOL_VERSION:
        raise ExtensionError(
            f"extension schema {manifest['schema_version']!r} is incompatible with {PROTOCOL_VERSION!r}"
        )
    for field in ("domains", "knowledge", "recipe_modules"):
        if not isinstance(manifest[field], list):
            raise ExtensionError(f"{field} must be an array")
    for relative in [*manifest["knowledge"], *manifest["recipe_modules"]]:
        candidate = (root / relative).resolve()
        if root not in candidate.parents:
            raise ExtensionError(f"extension path escapes its root: {relative}")
        if not candidate.is_file():
            raise ExtensionError(f"extension file not found: {relative}")
    manifest["_root"] = str(root)
    return manifest


def discover_extensions(paths: list[str | Path]) -> list[dict[str, Any]]:
    """Lee metadatos; no ejecuta código de las extensiones."""
    manifests = [read_manifest(path) for path in paths]
    ids = [manifest["id"] for manifest in manifests]
    duplicates = sorted({item for item in ids if ids.count(item) > 1})
    if duplicates:
        raise ExtensionError(f"duplicate extension ids: {', '.join(duplicates)}")
    return manifests


def activate_extension(extension_dir: str | Path) -> dict[str, Any]:
    """Carga módulos declarados. Debe llamarse solo tras confianza explícita del usuario."""
    manifest = read_manifest(extension_dir)
    root = Path(manifest["_root"])
    for index, relative in enumerate(manifest["recipe_modules"]):
        module_path = (root / relative).resolve()
        name = f"bkb_extension_{manifest['id'].replace('-', '_')}_{index}"
        spec = importlib.util.spec_from_file_location(name, module_path)
        if spec is None or spec.loader is None:
            raise ExtensionError(f"cannot load module: {relative}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        register = getattr(module, "register", None)
        if not callable(register):
            raise ExtensionError(f"extension module must expose register(): {relative}")
        register()
    return manifest
