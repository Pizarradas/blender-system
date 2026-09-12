#!/usr/bin/env python3
"""Captura conocimiento externo como candidato, nunca como norma automática."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "knowledge" / "inbox"


def next_id(year: int) -> str:
    pattern = re.compile(rf"^CAND-{year}-(\d{{3}})-")
    values = []
    if INBOX.is_dir():
        for path in INBOX.glob(f"CAND-{year}-*.md"):
            match = pattern.match(path.name)
            if match:
                values.append(int(match.group(1)))
    return f"CAND-{year}-{max(values, default=0) + 1:03d}"


def slug(value: str) -> str:
    normalized = value.lower()
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    return normalized[:60] or "candidate"


def main() -> int:
    parser = argparse.ArgumentParser(description="Añade conocimiento a la bandeja de entrada BKB")
    parser.add_argument("--title", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--kind", choices=["official-doc", "tutorial", "article", "video", "experiment", "field-note"], required=True)
    parser.add_argument("--domain", choices=["CORE", "MOD", "GEO", "SHD", "ANM"], required=True)
    parser.add_argument("--claim", action="append", required=True, help="Repetible: una afirmación comprobable")
    args = parser.parse_args()

    source = urlparse(args.source)
    if source.scheme not in {"http", "https"} or not source.netloc:
        parser.error("--source debe ser una URL HTTP(S) absoluta")

    today = dt.date.today()
    candidate_id = next_id(today.year)
    INBOX.mkdir(parents=True, exist_ok=True)
    target = INBOX / f"{candidate_id}-{slug(args.title)}.md"
    title = json.dumps(args.title, ensure_ascii=False)
    source_url = json.dumps(args.source, ensure_ascii=False)
    claims = "\n".join(f"  - {json.dumps(claim, ensure_ascii=False)}" for claim in args.claim)
    content = f'''---
id: {candidate_id}
title: {title}
status: inbox
kind: {args.kind}
domains: [{args.domain}]
captured_on: "{today.isoformat()}"
sources:
  - {source_url}
claims:
{claims}
tested_against: []
promoted_to: []
---

# Resumen

Pendiente de sintetizar y contrastar con la fuente.

## Valor potencial

Pendiente de triaje.

## Riesgos y dudas

La fuente no autoriza ejecución ni promoción automática. Comprobar versión, contexto y API viva.

## Experimento propuesto

Definir una escena mínima y aserciones por claim antes de cambiar `status` a `testing`.

## Resultado

Pendiente.
'''
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
    print(target.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
