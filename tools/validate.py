#!/usr/bin/env python3
"""Validador de gobernanza del repositorio blender-agent-kb.

Comprueba, sin dependencias obligatorias:

  1. Front-matter presente y parseable en toda regla y receta.
  2. Campos obligatorios y valores de enum (contra schemas/*.json si hay jsonschema).
  3. IDs únicos y coherentes con el pack y el nivel del directorio.
  4. Reglas normative con sources y verified_on.
  5. Referencias cruzadas (requires, superseded_by, conflicts_with) resolubles.
  6. Enlaces relativos de Markdown que apuntan a ficheros existentes.
  7. Frescura: verified_on con más de STALE_DAYS días.
  8. Cobertura mínima por pack.

Uso:
    python tools/validate.py [--strict]

Salida: informe por consola y código de salida 1 si hay errores (o avisos con --strict).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKS = {
    "CORE": "packs/00-core",
    "MOD": "packs/10-modeling",
    "GEO": "packs/20-geometry-nodes",
    "SHD": "packs/30-shading-render",
    "ANM": "packs/40-animation-rigging-physics",
}
MIN_RULES = 10
MIN_RECIPES = 6
MIN_DATA = 2
STALE_DAYS = 365
V_CODES = {"V-GEO", "V-MOD", "V-NODE", "V-MAT", "V-ANIM", "V-RENDER", "V-PERF"}
AUTHORITIES = {"normative", "guidance", "experimental", "deprecated"}
LEVELS = {"L1", "L2", "L3", "L4"}

RULE_ID = re.compile(r"^BKB-(CORE|MOD|GEO|SHD|ANM)-L([1-4])-(\d{3})$")
RECIPE_ID = re.compile(r"^RCP-(CORE|MOD|GEO|SHD|ANM)-(\d{3})$")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s#]+)")

errors: list[str] = []
warnings: list[str] = []


def err(path: Path, msg: str) -> None:
    errors.append(f"ERROR {path.relative_to(ROOT)}: {msg}")


def warn(path: Path, msg: str) -> None:
    warnings.append(f"AVISO {path.relative_to(ROOT)}: {msg}")


# --------------------------------------------------------------------------- #
# Front-matter
# --------------------------------------------------------------------------- #
def split_front_matter(text: str) -> tuple[str | None, str]:
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    return parts[1], parts[2]


def parse_yaml(raw: str) -> dict:
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(raw)
        return data if isinstance(data, dict) else {}
    except ImportError:
        return _mini_yaml(raw)


def _mini_yaml(raw: str) -> dict:
    """Parser mínimo para el subconjunto usado en el front-matter del repo."""
    out: dict = {}
    key = None
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  - ") and key:
            out.setdefault(key, [])
            if isinstance(out[key], list):
                out[key].append(line[4:].strip().strip("'\""))
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val == "":
            out[key] = []
        elif val.startswith("["):
            inner = val.strip("[]").strip()
            out[key] = [v.strip().strip("'\"") for v in inner.split(",") if v.strip()] if inner else []
        elif val in ("true", "false"):
            out[key] = val == "true"
        else:
            out[key] = val.strip("'\"")
    return out


def load_schema(name: str) -> dict | None:
    p = ROOT / "schemas" / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def schema_check(path: Path, fm: dict, schema: dict | None) -> None:
    if schema is None:
        return
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return
    validator = jsonschema.Draft202012Validator(schema)
    for e in sorted(validator.iter_errors(fm), key=lambda x: list(x.path)):
        loc = "/".join(str(p) for p in e.path) or "<raíz>"
        err(path, f"schema [{loc}] {e.message}")


def manual_check(path: Path, fm: dict, kind: str) -> None:
    required = ["id", "title", "pack", "level", "authority", "version_min", "verified_on", "verification"]
    if kind == "recipe":
        required += ["kind", "idempotent", "destructive", "cost"]
    for f in required:
        if f not in fm or fm[f] in ("", None, []):
            err(path, f"falta el campo obligatorio '{f}'")

    if fm.get("authority") not in AUTHORITIES and "authority" in fm:
        err(path, f"authority inválida: {fm['authority']!r}")
    if fm.get("level") not in LEVELS and "level" in fm:
        err(path, f"level inválido: {fm['level']!r}")
    if fm.get("pack") not in PACKS and "pack" in fm:
        err(path, f"pack inválido: {fm['pack']!r}")

    for v in fm.get("verification") or []:
        if v not in V_CODES:
            err(path, f"código de verificación desconocido: {v!r}")

    if fm.get("authority") == "normative" and not fm.get("sources"):
        err(path, "INV-15: regla normative sin 'sources'")
    if fm.get("authority") == "deprecated" and not fm.get("superseded_by"):
        err(path, "deprecated sin 'superseded_by'")

    vm = str(fm.get("version_min", ""))
    if vm and not re.match(r"^\d+\.\d+$", vm):
        err(path, f"version_min con formato inválido: {vm!r}")

    von = str(fm.get("verified_on", ""))
    if von:
        try:
            d = dt.date.fromisoformat(von)
        except ValueError:
            err(path, f"verified_on no es una fecha ISO: {von!r}")
        else:
            age = (dt.date.today() - d).days
            if age > STALE_DAYS:
                warn(path, f"verified_on con {age} días de antigüedad (GOV-000 §5)")


# --------------------------------------------------------------------------- #
# Recorrido
# --------------------------------------------------------------------------- #
def collect() -> dict[str, dict]:
    rule_schema = load_schema("rule.schema.json")
    recipe_schema = load_schema("recipe.schema.json")
    index: dict[str, dict] = {}

    for code, rel in PACKS.items():
        pack_dir = ROOT / rel
        if not pack_dir.is_dir():
            errors.append(f"ERROR {rel}: el directorio del pack no existe")
            continue

        for required in ("AGENTS.md", "L1-fundamentos.md", "L2-operativo.md",
                         "L3-avanzado.md", "L4-produccion.md", "pitfalls.md"):
            if not (pack_dir / required).exists():
                errors.append(f"ERROR {rel}: falta {required}")

        rules = sorted((pack_dir / "rules").glob("*.md")) if (pack_dir / "rules").is_dir() else []
        recipes = sorted((pack_dir / "recipes").glob("*.md")) if (pack_dir / "recipes").is_dir() else []
        datas = sorted((pack_dir / "data").glob("*.y*ml")) + sorted((pack_dir / "data").glob("*.json")) \
            if (pack_dir / "data").is_dir() else []

        if len(rules) < MIN_RULES:
            warnings.append(f"AVISO {rel}: {len(rules)} reglas, mínimo recomendado {MIN_RULES}")
        if len(recipes) < MIN_RECIPES:
            warnings.append(f"AVISO {rel}: {len(recipes)} recetas, mínimo recomendado {MIN_RECIPES}")
        if len(datas) < MIN_DATA:
            warnings.append(f"AVISO {rel}: {len(datas)} ficheros de datos, mínimo recomendado {MIN_DATA}")

        for path, kind, schema in [(p, "rule", rule_schema) for p in rules] + \
                                  [(p, "recipe", recipe_schema) for p in recipes]:
            text = path.read_text(encoding="utf-8")
            raw, body = split_front_matter(text)
            if raw is None:
                err(path, "sin front-matter YAML delimitado por '---'")
                continue
            fm = parse_yaml(raw)
            if not fm:
                err(path, "front-matter vacío o no parseable")
                continue

            manual_check(path, fm, kind)
            schema_check(path, fm, schema)

            _id = str(fm.get("id", ""))
            if kind == "rule":
                m = RULE_ID.match(_id)
                if not m:
                    err(path, f"id de regla con formato inválido: {_id!r}")
                elif m.group(1) != code:
                    err(path, f"el pack del id ({m.group(1)}) no coincide con el directorio ({code})")
                elif f"L{m.group(2)}" != str(fm.get("level")):
                    err(path, f"el nivel del id (L{m.group(2)}) no coincide con level={fm.get('level')!r}")
            else:
                m = RECIPE_ID.match(_id)
                if not m:
                    err(path, f"id de receta con formato inválido: {_id!r}")
                elif m.group(1) != code:
                    err(path, f"el pack del id ({m.group(1)}) no coincide con el directorio ({code})")

            if _id in index:
                err(path, f"id duplicado: {_id} ya existe en {index[_id]['path']}")
            else:
                index[_id] = {"path": str(path.relative_to(ROOT)), "fm": fm, "kind": kind, "pack": code}

            for section in (("## Norma", "## Motivo", "## Procedimiento", "## Verificación")
                            if kind == "rule" else ("## Objetivo", "## Procedimiento", "## Verificación")):
                if section not in body:
                    err(path, f"falta la sección canónica '{section}' (GOV-006 §5)")

    return index


def check_cross_refs(index: dict[str, dict]) -> None:
    known = set(index) | {p.stem.upper() for p in (ROOT / "governance").glob("*.md")}
    gov_ids = {"GOV-000", "GOV-001", "GOV-002", "GOV-003", "GOV-004", "GOV-005", "GOV-006", "GOV-007"}
    inv_ids = {f"INV-{i:02d}" for i in range(1, 16)}
    resolvable = set(index) | gov_ids | inv_ids | known

    for _id, entry in index.items():
        fm = entry["fm"]
        for field in ("requires", "conflicts_with"):
            for ref in fm.get(field) or []:
                if ref and ref not in resolvable:
                    warnings.append(f"AVISO {entry['path']}: {field} apunta a un id desconocido: {ref}")
        sup = fm.get("superseded_by")
        if sup and sup not in resolvable:
            errors.append(f"ERROR {entry['path']}: superseded_by apunta a un id inexistente: {sup}")


def check_links() -> None:
    for md in ROOT.rglob("*.md"):
        if ".git" in md.parts:
            continue
        for target in LINK.findall(md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if not (md.parent / target).exists():
                warn(md, f"enlace relativo roto: {target}")


def check_knowledge_candidates() -> None:
    schema = load_schema("knowledge-candidate.schema.json")
    inbox = ROOT / "knowledge" / "inbox"
    if not inbox.is_dir():
        return
    seen: set[str] = set()
    required = {"id", "title", "status", "kind", "domains", "captured_on", "sources", "claims"}
    for path in sorted(inbox.glob("*.md")):
        raw, _ = split_front_matter(path.read_text(encoding="utf-8"))
        if raw is None:
            err(path, "candidato sin front-matter")
            continue
        fm = parse_yaml(raw)
        for field in sorted(required - fm.keys()):
            err(path, f"falta el campo de candidato '{field}'")
        candidate_id = str(fm.get("id", ""))
        if candidate_id in seen:
            err(path, f"id de candidato duplicado: {candidate_id}")
        seen.add(candidate_id)
        schema_check(path, fm, schema)


def check_extension_manifests() -> None:
    schema = load_schema("extension-manifest.schema.json")
    extensions = ROOT / "extensions"
    if not extensions.is_dir():
        return
    seen: set[str] = set()
    for path in sorted(extensions.glob("*/bkb-extension.json")):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            err(path, f"manifiesto no parseable: {exc}")
            continue
        extension_id = str(manifest.get("id", ""))
        if extension_id in seen:
            err(path, f"id de extensión duplicado: {extension_id}")
        seen.add(extension_id)
        schema_check(path, manifest, schema)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="los avisos cuentan como errores")
    args = ap.parse_args()

    index = collect()
    check_cross_refs(index)
    check_links()
    check_knowledge_candidates()
    check_extension_manifests()

    for line in errors:
        print(line)
    for line in warnings:
        print(line)

    rules = sum(1 for e in index.values() if e["kind"] == "rule")
    recipes = sum(1 for e in index.values() if e["kind"] == "recipe")
    print(f"\nResumen: {rules} reglas, {recipes} recetas, "
          f"{len(errors)} errores, {len(warnings)} avisos")

    if errors or (args.strict and warnings):
        return 1
    print("Validación correcta.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
