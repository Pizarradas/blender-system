---
id: SHD-L4
title: Producción: reproducibilidad, tandas, migración y control de calidad
pack: SHD
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
---

# L4 · Producción

Este nivel trata el render como entregable: reproducible, auditable y con coste declarado.

## 1. Un render sin escena declarada no es reproducible

Antes de cualquier tanda, el estado que determina la imagen se **lee y se registra**, no se asume:

```python
import bpy, json

def render_state(scene):
    r, vs = scene.render, scene.view_settings
    st = {
        "blender": bpy.app.version_string,
        "engine": r.engine,
        "resolution": [r.resolution_x, r.resolution_y, r.resolution_percentage],
        "frames": [scene.frame_start, scene.frame_end, scene.frame_step],
        "camera": scene.camera.name if scene.camera else None,
        "view_transform": vs.view_transform,
        "look": vs.look,
        "exposure": vs.exposure,
        "film_transparent": r.film_transparent,
        "file_format": r.image_settings.file_format,
        "color_depth": r.image_settings.color_depth,
        "filepath": r.filepath,
        "persistent_data": r.use_persistent_data,
    }
    if hasattr(r.image_settings, "media_type"):
        st["media_type"] = r.image_settings.media_type
    if r.engine == "CYCLES":
        c = scene.cycles
        st["cycles"] = {"device": c.device, "samples": c.samples,
                        "adaptive_threshold": c.adaptive_threshold,
                        "denoiser": c.denoiser if c.use_denoising else None,
                        "max_bounces": c.max_bounces, "seed": c.seed}
    elif r.engine.startswith("BLENDER_EEVEE"):
        st["eevee"] = {"taa_render_samples": scene.eevee.taa_render_samples,
                       "use_raytracing": getattr(scene.eevee, "use_raytracing", None),
                       "use_shadows": scene.eevee.use_shadows}
    return st

print(json.dumps(render_state(bpy.context.scene), indent=2))
```

Este bloque va en el REPORT (INV-13). Sin él, "el render salió distinto" no es diagnosticable.

Determinismo (INV-08): en Cycles, `use_animated_seed = False` y un `seed` fijo dan el mismo ruido
frame a frame; el denoiser puede seguir introduciendo variación entre versiones de Blender, así que
las comparaciones A/B se hacen con la misma build.

## 2. Rutas y dependencias externas

El render falla en la máquina de al lado por rutas, no por shading. Reglas:

- Rutas de textura **relativas** (`//tex/...`) y el `.blend` guardado. Con
  `bpy.data.filepath == ""` no hay base a la que ser relativo.
- Antes de entregar, auditoría de dependencias:

```python
missing = []
for img in bpy.data.images:
    if img.source in {"FILE", "SEQUENCE", "TILED"} and not img.packed_files:
        p = bpy.path.abspath(img.filepath)
        if not img.has_data and not os.path.isfile(p):
            missing.append((img.name, img.filepath))
assert not missing, f"texturas no resueltas: {missing}"
```

- Para entregables autocontenidos: `img.pack()` en todas las imágenes de disco, o
  `bpy.ops.file.pack_all()` bajo petición. Empaquetar multiplica el tamaño del `.blend`; se avisa.
- Escribir siempre dentro del directorio del proyecto o en `bpy.app.tempdir` (GOV-005 §4). Sobrescribir
  un archivo existente es irreversible fuera de Blender: exige confirmación explícita.

## 3. Nomenclatura y reutilización de materiales

- Lo creado por el agente lleva prefijo `BKB_` (INV-10). Lo que el agente **no** creó no se renombra.
- Un material por acabado, no uno por objeto. La variación se hace por atributos de objeto
  (`ShaderNodeObjectInfo`, `ShaderNodeAttribute`) o por `link='OBJECT'` en la ranura, no clonando
  árboles de nodos.
- Detectar duplicados antes de crear: nombres terminados en `.001` con el mismo árbol suelen indicar
  `append` repetido. Consolidar reasignando referencias y dejando los sobrantes sin usuarios; el
  purgado explícito es destructivo y necesita confirmación.
- Materiales enlazados desde una biblioteca (`material.library is not None`) son **de solo lectura**:
  intentar mutarlos lanza error o se pierde al recargar. La vía es override o `make_local` explícito y
  consentido.

## 4. Tandas de render

Presupuesto antes de lanzar (INV-14, GOV-005): frames avisan en 50 y bloquean en 500; las muestras de
Cycles en pruebas avisan en 128 y bloquean en 4096; las texturas a hornear avisan en 4096² y bloquean
en 8192².

```python
frames = 1 + (scene.frame_end - scene.frame_start) // max(1, scene.frame_step)
assert frames <= 50, f"{frames} frames: declara el coste y pide confirmación antes de continuar"
```

Patrón de tanda robusta:

1. Render de **un frame de prueba** con muestras bajas y resolución al 50% para validar encuadre,
   exposición y rutas.
2. Restaurar `resolution_percentage` y muestras a los valores finales (y verificarlo).
3. `use_overwrite = False` + `use_placeholder = True` si hay varios procesos, para que se repartan
   frames sin pisarse ([bpy.types.RenderSettings](https://docs.blender.org/api/current/bpy.types.RenderSettings.html)).
4. `use_persistent_data = True` solo si la geometría no cambia radicalmente entre frames.
5. Recuento final: número de archivos escritos == número de frames (V-RENDER).

```python
import glob, os
out_dir = os.path.dirname(bpy.path.abspath(scene.render.filepath))
written = len(glob.glob(os.path.join(out_dir, "*" + scene.render.file_extension)))
assert written == frames, f"escritos {written} de {frames}"
```

### Ejecución sin interfaz

Para tandas se usa Blender en línea de comandos, con el script como argumento:

```
blender -b scene.blend -o //render/shot_#### -F PNG -s 1 -e 120 -a
```

Con Cycles esto funciona en cualquier máquina. Con EEVEE la ejecución sin display **depende del
entorno gráfico** de la máquina: es un rasterizador que solo usa GPU y no ofrece render por CPU
([manual: EEVEE Limitations](https://docs.blender.org/manual/en/latest/render/eevee/limitations.html)).
No se promete un render headless con EEVEE sin haberlo comprobado en la máquina objetivo.

## 5. Control de calidad de la imagen

Checklist previa a la entrega, en este orden:

| Aspecto | Comprobación | Síntoma si falla |
|---|---|---|
| Espacios de color | todo mapa no-color en `'Non-Color'` | materiales "lavados", normales suaves de más |
| View transform | el esperado y documentado | contraste y saturación distintos entre entregas |
| `resolution_percentage` | 100 en final | imagen a la mitad |
| Alfa | `film_transparent` coherente con `color_mode='RGBA'` | fondo negro o alfa perdido |
| Clipping de cámara | `clip_end` cubre la escena | geometría lejana ausente, Depth bandeado |
| Ruido | comparación a dos números de muestras | "ya converge" sin evidencia |
| Fireflies | `sample_clamp_indirect` / `blur_glossy` documentados | puntos brillantes aislados |
| Bit depth | 16 bits en mapas horneados y en intermedios | banding en gradientes |
| Archivos | existen, tamaño > 0, extensión correcta | tanda "terminada" sin salida |
| Huérfanos | nada creado con `users == 0` | escena sucia al reabrir |

Un render que se ve mal no se arregla subiendo muestras. El orden de diagnóstico es: exposición y
view transform → unidades de luz → espacios de color de las texturas → geometría de normales →
ajustes de motor.

## 6. Migración 4.5 → 5.x

Lista de puntos que rompen scripts de shading y render, con la fuente en cada línea:

| Área | 4.5 | 5.x |
|---|---|---|
| Identificador EEVEE | `BLENDER_EEVEE_NEXT` | `BLENDER_EEVEE` ([5.0 EEVEE](https://developer.blender.org/docs/release_notes/5.0/eevee/)) |
| `use_nodes` | obligatorio antes de `node_tree` | deprecado, sin efecto, se elimina en 6.0 ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| Compositing | `scene.node_tree` + `CompositorNodeComposite` | `scene.compositing_node_group` + `NodeGroupOutput` ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| File Output | `base_path`, `file_slots` | `directory`, `file_name`, `file_output_items` ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| Formato de salida | `file_format` directo | `media_type` **antes** de `file_format` ([ImageFormatSettings](https://docs.blender.org/api/current/bpy.types.ImageFormatSettings.html)) |
| AO en EEVEE | `scene.eevee.gtao_distance` | `view_layer.eevee.ambient_occlusion_distance` ([5.0 EEVEE](https://developer.blender.org/docs/release_notes/5.0/eevee/)) |
| Nombres de pass | `DiffCol`, `IndexMA`, `Z` | `Diffuse Color`, `Material Index`, `Depth` ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)) |
| Materiales EEVEE | `blend_method` | `surface_render_method` ([Material](https://docs.blender.org/api/current/bpy.types.Material.html)) |
| Gestión de color | sin working space configurable | working space + views ACES ([5.0 Color Management](https://developer.blender.org/docs/release_notes/5.0/color_management/)) |

Estrategia de compatibilidad: `hasattr` sobre la propiedad nueva, nunca comparación de versión como
única guarda; y para los enums (motor, denoiser, view transform, colorspace) introspección del enum
vivo, porque además dependen de build, hardware y configuración OCIO.

## 7. Qué se escala y qué no en el pipeline

- **Escala bien**: un material por acabado + variación por atributos; texturas relativas y
  empaquetado solo al final; view layers separados por necesidad de comp real; EXR half como
  intermedio.
- **No escala**: materiales duplicados por objeto; rutas absolutas; `BLENDED` en EEVEE cuando se
  necesitan passes; muestras altas como sustituto de iluminación correcta; bakes sin guardar; tandas
  sin recuento de archivos.

## 8. Cierre de tarea

Un trabajo de este pack se cierra con: el bloque `render_state`, la ruta de los archivos escritos con
su tamaño, la lista de data-blocks creados con prefijo `BKB_`, el coste real frente al declarado, y
las decisiones sesgadas que se tomaron (clamping, denoising, cáusticas desactivadas). Si alguna
aserción de VERIFY falló dos veces por motivos distintos, se para y se pregunta (GOV-005 §6).
