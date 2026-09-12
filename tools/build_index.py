#!/usr/bin/env python3
"""Genera INDEX.md a partir del front-matter de reglas y recetas.

El índice es la superficie de consulta rápida para un agente: permite localizar la regla aplicable
por ID, pack, nivel, versión y autoridad sin cargar los cuerpos.

Uso:
    python tools/build_index.py            # escribe INDEX.md
    python tools/build_index.py --check    # falla si INDEX.md está desactualizado
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import PACKS, parse_yaml, split_front_matter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PACK_NAMES = {
    "CORE": "Fundamentos",
    "MOD": "Modelado y topología",
    "GEO": "Geometry Nodes y procedural",
    "SHD": "Materiales, luces y render",
    "ANM": "Animación, rigging y física",
}
BADGE = {"normative": "norma", "guidance": "guía", "experimental": "experimental",
         "deprecated": "obsoleta"}


def entries(kind: str, pack_dir: Path) -> list[dict]:
    sub = "rules" if kind == "rule" else "recipes"
    out = []
    for p in sorted((pack_dir / sub).glob("*.md")) if (pack_dir / sub).is_dir() else []:
        raw, _ = split_front_matter(p.read_text(encoding="utf-8"))
        if raw is None:
            continue
        fm = parse_yaml(raw)
        if fm.get("id"):
            fm["_path"] = p.relative_to(ROOT).as_posix()
            out.append(fm)
    return sorted(out, key=lambda f: str(f.get("id")))


def rng(fm: dict) -> str:
    lo = fm.get("version_min") or "?"
    hi = fm.get("version_max") or ""
    return f"{lo}+" if not hi else f"{lo}–{hi}"


def build() -> str:
    lines = [
        "# INDEX.md — índice generado",
        "",
        "> Generado por `tools/build_index.py`. **No editar a mano.**",
        f"> Última generación: {dt.date.today().isoformat()}",
        "",
        "Consulta este índice para localizar la regla o receta aplicable antes de cargar cuerpos"
        " completos. La gobernanza está en [`governance/AGENTS.md`](governance/AGENTS.md).",
        "",
    ]
    totals = {"rule": 0, "recipe": 0}

    for code, rel in PACKS.items():
        pack_dir = ROOT / rel
        if not pack_dir.is_dir():
            continue
        rules = entries("rule", pack_dir)
        recipes = entries("recipe", pack_dir)
        totals["rule"] += len(rules)
        totals["recipe"] += len(recipes)

        lines += [f"## {code} — {PACK_NAMES.get(code, code)}", "",
                  f"Routing: [`{rel}/AGENTS.md`]({rel}/AGENTS.md) · "
                  f"{len(rules)} reglas · {len(recipes)} recetas", ""]

        if rules:
            lines += ["### Reglas", "",
                      "| ID | Nivel | Título | Autoridad | Versión | Verificación |",
                      "|---|---|---|---|---|---|"]
            for fm in rules:
                ver = ", ".join(fm.get("verification") or []) or "—"
                lines.append(
                    f"| [`{fm['id']}`]({fm['_path']}) | {fm.get('level','?')} | {fm.get('title','')} "
                    f"| {BADGE.get(str(fm.get('authority')), '?')} | {rng(fm)} | {ver} |")
            lines.append("")

        if recipes:
            lines += ["### Recetas", "",
                      "| ID | Título | Coste | Destructiva | Idempotente | Versión |",
                      "|---|---|---|---|---|---|"]
            for fm in recipes:
                lines.append(
                    f"| [`{fm['id']}`]({fm['_path']}) | {fm.get('title','')} | {fm.get('cost','?')} "
                    f"| {'sí' if fm.get('destructive') else 'no'} "
                    f"| {'sí' if fm.get('idempotent') else 'no'} | {rng(fm)} |")
            lines.append("")

    lines += ["## Totales", "",
              f"- Reglas: **{totals['rule']}**",
              f"- Recetas: **{totals['recipe']}**",
              f"- Packs: **{len(PACKS)}**", ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    content = build()
    target = ROOT / "INDEX.md"

    if args.check:
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        # ignora la línea de fecha para no fallar por el simple paso del tiempo
        strip = lambda t: "\n".join(l for l in t.splitlines() if not l.startswith("> Última"))
        if strip(current) != strip(content):
            print("INDEX.md está desactualizado. Ejecuta: python tools/build_index.py")
            return 1
        print("INDEX.md al día.")
        return 0

    target.write_text(content, encoding="utf-8")
    print(f"Escrito {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
