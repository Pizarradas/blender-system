# blender-agent-kb

Base de conocimiento operativa de **Blender para agentes de IA**, ordenada de lo más básico a lo más
complejo y controlada por una capa de gobernanza.

El objetivo no es documentar Blender: es que un agente conectado a Blender —vía MCP, vía scripting o
vía generación de código— **ejecute tareas sin fricción, de forma verificable y sin romper el fichero
de nadie**.

> Si eres un agente: empieza por [`AGENTS.md`](AGENTS.md) y no leas este README.

## Por qué existe

Un LLM sabe hablar de Blender. Lo que falla en la práctica es otra cosa:

- inventa `bl_idname` de nodos y nombres de operadores que nunca existieron;
- usa `bpy.ops` confiando en un contexto de interfaz que en ejecución headless no existe;
- mezcla API de versiones distintas, que rompen compatibilidad en cada release;
- da la tarea por hecha sin comprobar el resultado sobre los datos de la escena;
- aplica modificadores y sobrescribe ficheros sin red de seguridad.

Este repositorio ataca esos cinco fallos con reglas atómicas verificables, recetas idempotentes,
datos consultables y un ciclo operativo obligatorio.

## Estructura

| Capa | Directorio | Qué contiene |
|---|---|---|
| **Manifiesto** | [`AGENTS.md`](AGENTS.md) | Routing, reglas duras, definición de "hecho" |
| **Gobernanza** | [`governance/`](governance/AGENTS.md) | Jerarquía de autoridad, ciclo operativo, contrato de versión, 15 invariantes, catálogo de verificación, límites y taxonomía |
| **Conocimiento** | `packs/*/L1..L4` | Cuatro niveles de profundidad por dominio |
| **Ejecución** | `packs/*/recipes`, `packs/*/rules`, `packs/*/data` | Procedimientos, normas atómicas y datos en YAML |
| **Utillaje** | `tools/` | Validación de front-matter y generación del índice |

Packs de dominio:

| Pack | Dominio |
|---|---|
| `packs/00-core` | Data-blocks, contexto, colecciones, transformaciones, depsgraph, introspección |
| `packs/10-modeling` | Mesh, `bmesh`, topología, modificadores, booleanos, retopo, UVs |
| `packs/20-geometry-nodes` | Árboles de nodos por Python, fields, atributos, instancing, simulation zones |
| `packs/30-shading-render` | Materiales, shader nodes, texturas, luces, cámara, EEVEE/Cycles, output, bake |
| `packs/40-animation-rigging-physics` | Actions y slots, F-Curves, armatures, skinning, constraints, drivers, física |

## Cómo se usa

### Con un agente conectado a Blender (MCP o similar)

Añade al prompt de sistema, o a las instrucciones del proyecto:

```
Antes de operar sobre Blender, lee AGENTS.md de blender-agent-kb y sigue su orden de carga
obligatorio. No mutes la escena sin completar PROBE ni cierres una tarea sin VERIFY.
```

### Como skill pack local

Clona el repositorio dentro del directorio de skills de tu agente. El `AGENTS.md` raíz funciona como
manifiesto y los `AGENTS.md` de pack como routing: el agente carga solo el dominio que necesita.

### Como referencia humana

[`INDEX.md`](INDEX.md) lista todas las reglas y recetas con su ID, nivel, autoridad y rango de
versión. Se genera con `python tools/build_index.py`.

### Runtime agnóstico de proveedor

El núcleo ejecutable no conoce Claude, Codex ni ningún otro proveedor. Expone el mismo contrato por
CLI y JSON Lines sobre `stdio`; MCP y otros protocolos se implementan como adaptadores finos.

```bash
python tools/bkb.py capabilities
python tools/bkb.py recipes
python tools/bkb.py extensions --path "/ruta/a/extension"
python tools/bkb.py probe --blender "/ruta/a/blender"
python tools/bkb_server.py
```

La especificación y los envelopes JSON están en [`docs/PROTOCOL.md`](docs/PROTOCOL.md) y
[`schemas/`](schemas/). La primera receta ejecutable es `RCP-CORE-001`, un PROBE de solo lectura.
El proceso para capturar conocimiento y crear extensiones está en
[`docs/EXTENDING.md`](docs/EXTENDING.md).

## Versiones objetivo

- **Blender 5.2 LTS** (julio de 2026) como objetivo principal.
- **Blender 4.5 LTS** (soportada hasta julio de 2027) como suelo de compatibilidad.

Toda regla declara su rango. El contrato completo y los cambios rompientes conocidos están en
[`governance/02-contrato-de-version.md`](governance/02-contrato-de-version.md) y en
[`data/version-matrix.yaml`](data/version-matrix.yaml).

## Estado de verificación (leer antes de confiar)

Honestidad por delante, porque es lo que hace usable una base de conocimiento:

- Todo el contenido está verificado **contra documentación oficial** de Blender 4.5 y 5.2
  (`docs.blender.org/api/current`, el manual y las release notes de `developer.blender.org`). Cada
  regla normativa lleva sus URLs en `sources`.
- **Nada se ha ejecutado todavía en una instalación real de Blender.** `verified_against` significa
  "comprobado documentalmente para esas versiones", no "probado en ejecución".
- Los puntos que no se pudieron confirmar están marcados `authority: experimental` o con
  `confidence: partial` en los YAML de `data/`, y llevan la instrucción de introspeccionar la API
  antes de usarlos.
- La primera regla de varios packs obliga precisamente a eso: comprobar el `bl_idname`, la propiedad
  o el enum contra el RNA vivo antes de usarlo. Eso convierte una duda documental en una comprobación
  en caliente.

El runtime ya ejecuta `RCP-CORE-001` en `blender --background` sobre 4.5 y 5.2. El siguiente paso es
trasladar progresivamente las otras 35 recetas al registro ejecutable y anotar `Probado en:` en las
que pasen.

## Validación

```bash
python tools/validate.py --strict   # front-matter, IDs, referencias, enlaces, frescura
python tools/build_index.py         # regenera INDEX.md
python -m unittest discover -s tests -v
```

Sin dependencias obligatorias. Con `pyyaml` y `jsonschema` instalados, la validación es más estricta.

## Idioma

Prosa en español; identificadores, operadores, nodos, sockets y enums en inglés literal. La política
completa y el glosario están en
[`governance/07-glosario.md`](governance/07-glosario.md).

## Contribuir

Lee [`CONTRIBUTING.md`](CONTRIBUTING.md). Regla corta: si no se puede verificar, no entra.

## Licencia

Documentación bajo CC BY-SA 4.0; fragmentos de código bajo MIT. Ver [`LICENSE`](LICENSE).

Este proyecto no está afiliado a la Blender Foundation.
