# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
El versionado del repositorio es independiente del de Blender: `MAJOR` cambia al modificar un
invariante o la taxonomía, `MINOR` al añadir packs o reglas, `PATCH` al corregir contenido.

## [0.2.0] — 2026-09-12

### Añadido

- Runtime Python agnóstico de proveedor con contratos estrictos, registro de recetas y ejecución
  aislada en Blender headless.
- Transporte JSON Lines por `stdio` y CLI para capacidades, inventario y PROBE.
- Schemas de solicitud e informe de ejecución.
- Implementación ejecutable de `RCP-CORE-001` y pruebas unitarias/de integración.
- Bandeja de conocimiento candidato con procedencia, estados de maduración y scaffolding.
- Extensiones externas por manifiesto, descubrimiento sin ejecución y registro dinámico de recetas.

### Corregido

- Distinción entre agentes `advisory` y `connected` en el pack GEO.
- Perfil `eol-compatible` para Blender 5.0 y 5.1, que no son versiones LTS soportadas.

## [0.1.0] — 2026-09-12

### Añadido

- Manifiesto raíz `AGENTS.md` con orden de carga obligatorio, routing por intención, diez reglas
  duras y definición de "hecho".
- Capa de gobernanza completa: `GOV-000` a `GOV-007`.
  - Jerarquía de autoridad de siete niveles y regla de no invención.
  - Ciclo operativo PLAN → PROBE → ACT → VERIFY → REPORT.
  - Contrato de versión con perfiles y tabla de cambios rompientes de 4.4, 4.5 y 5.0.
  - Quince invariantes `INV-01` … `INV-15`.
  - Catálogo de verificación V-GEO, V-MOD, V-NODE, V-MAT, V-ANIM, V-RENDER, V-PERF.
  - Clases de operación, umbrales de coste y protocolo de operaciones destructivas.
  - Taxonomía de IDs, niveles L1-L4 y front-matter obligatorio.
  - Glosario ES↔EN y política de idioma.
- Esquemas JSON Schema para front-matter de reglas y recetas.
- Plantillas obligatorias de regla, receta y `AGENTS.md` de pack.
- `data/version-matrix.yaml` con el estado de las versiones a 2026-09-12.
- `tools/validate.py` y `tools/build_index.py`, sin dependencias obligatorias.
- Cinco packs de dominio: CORE, MOD, GEO, SHD, ANM.

### Objetivo de versión

- Blender 5.2 LTS como objetivo principal, 4.5 LTS como suelo de compatibilidad.

## Pendiente

- Migración de las 35 recetas documentales restantes al registro ejecutable.
- Batería de escenas mínimas de prueba por pack.
- Integración continua que ejecute las recetas en `blender --background`.
