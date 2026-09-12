---
id: GOV-002
title: Contrato de versión y control de drift
authority: normative
applies_to: all
verified_on: 2026-09-12
sources:
  - https://www.blender.org/download/lts/
  - https://developer.blender.org/docs/release_notes/
  - https://developer.blender.org/docs/release_notes/compatibility/
  - https://developer.blender.org/docs/handbook/release_process/lts/
---

# Contrato de versión

La API de Python de Blender rompe compatibilidad entre versiones y las LTS **no reciben cambios de
API** por diseño ([Blender LTS](https://www.blender.org/download/lts/)). Por tanto, ninguna afirmación
de este repo es válida sin una versión asociada.

## 1. Resolución obligatoria

Primer bloque de código de cualquier sesión:

```python
import bpy
version = bpy.app.version          # p. ej. (5, 2, 1)
version_string = bpy.app.version_string
print(version, version_string, bpy.app.build_date)
```

Compara contra `data/version-matrix.yaml` y clasifica el perfil:

| Perfil | Significado | Comportamiento del agente |
|---|---|---|
| `supported` | Versión con reglas verificadas en el repo | Operación normal. |
| `lts-legacy` | LTS anterior aún soportada por Blender | Solo reglas con `version_min` compatible; avisa de features no disponibles. |
| `eol-compatible` | Versión no LTS ya EOL pero dentro del rango técnico | Solo lectura o ejecución con aviso explícito; no se promete soporte. |
| `bleeding` | Versión más nueva que el repo | Opera con cautela: introspecciona antes de usar cualquier API no verificada y márcalo en el REPORT. |
| `unsupported` | Anterior al mínimo del repo, o alpha/beta | No ejecutes recetas. Informa al usuario y pide confirmación explícita. |

## 2. Estado de versiones (a 2026-09-12)

| Versión | Fecha | Estado |
|---|---|---|
| **5.2 LTS** | 14 jul 2026 (5.2.1 el 25 ago 2026) | LTS actual, estable ([blender.org](https://www.blender.org/download/lts/)) |
| 5.1 | 17 mar 2026 | EOL desde el 14 jul 2026 ([release notes](https://developer.blender.org/docs/release_notes/)) |
| 5.0 | 18 nov 2025 | Superada; introdujo cambios rompientes de API ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| **4.5 LTS** | 15 jul 2025 | LTS soportada hasta jul 2027 ([release notes](https://developer.blender.org/docs/release_notes/)) |
| 4.2 LTS | jul 2024 | Fin de soporte jul 2026 ([compatibility](https://developer.blender.org/docs/release_notes/compatibility/)) |

Cadencia: tres releases estables al año, una de ellas LTS con dos años de correcciones
([release cycle](https://developer.blender.org/docs/handbook/release_process/release_cycle/)). Esto
implica una revisión programada del repo cada cuatro meses.

## 3. Cambios rompientes que un agente debe conocer

Verificados contra las notas oficiales. Cada uno tiene su tratamiento detallado en el pack
correspondiente.

| Desde | Cambio | Impacto |
|---|---|---|
| 4.4 | `bpy.types.Sequence` y tipos relacionados renombrados a `bpy.types.Strip` | Todo script de VSE anterior falla ([compatibility](https://developer.blender.org/docs/release_notes/compatibility/)) |
| 4.4 | Asignar un `Action` puede no bastar para animar: hay que asignar también un **action slot** | Rompe scripts de animación clásicos; ver pack 40 ([compatibility](https://developer.blender.org/docs/release_notes/compatibility/)) |
| 4.4 | Subclases de tipos de Blender con `__init__`/`__new__` propios deben llamar a la función del padre | Add-ons y operadores ([compatibility](https://developer.blender.org/docs/release_notes/compatibility/)) |
| 5.0 | Las propiedades de `bpy.props` ya no comparten contenedor con las Custom Properties: se elimina el acceso tipo diccionario | `bpy.context.scene['cycles']` deja de funcionar; usar `obj.property_unset(...)` y `obj.bl_system_properties_get()` ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| 5.0 | Nuevos accesores `get_transform` / `set_transform` en `bpy.props` | Alternativa rápida a `get`/`set`; `set` sin `get` es error ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| 5.0 | Longitud máxima de nombre de data-block: de 63 a 255 bytes | Ficheros 5.x no abren en < 4.5; el enlazado desde 5.x a 4.5 falla con nombres largos ([compatibility](https://developer.blender.org/docs/release_notes/compatibility/)) |
| 5.0 | Fin de builds Intel en macOS, fin de big-endian, fin de Collada I/O | Pipelines de intercambio: migrar a USD/glTF/FBX ([compatibility](https://developer.blender.org/docs/release_notes/compatibility/)) |
| 5.0 | `gpu.types.GPUShader` por constructor: eliminado (deprecado en 4.5) | Usar `gpu.shader.*` ([4.5 Python API](https://developer.blender.org/docs/release_notes/4.5/python_api/)) |

## 4. Compatibilidad hacia atrás de ficheros

- Un `.blend` guardado con 5.0+ **solo** lo abren 5.x y 4.5; las anteriores lo declaran inválido.
- Antes de guardar sobre un fichero del usuario, comprueba si su pipeline exige una versión menor. Si
  hay duda, guarda como copia nueva.
- Los ficheros de node group creados con nodos nuevos no son compatibles hacia atrás.

## 5. Cómo se escribe una regla sensible a versión

```yaml
version_min: "4.5"      # obligatorio
version_max: "5.1"      # opcional; vacío = sin límite superior conocido
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
```

Si `bpy.app.version` queda fuera del rango, la regla **no se aplica** y el agente busca su sucesora
vía `superseded_by`. Ante ausencia de sucesora, aplica `00-principios.md` §4.
