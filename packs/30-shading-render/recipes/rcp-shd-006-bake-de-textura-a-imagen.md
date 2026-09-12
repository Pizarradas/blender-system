---
id: RCP-SHD-006
kind: recipe
title: Bake de un pass a textura de imagen guardada en disco
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["obj: Object (MESH con UV)", "bake_type: str", "size: int", "margin: int"]
outputs: ["Image 'BKB_Bake_<type>' guardada en //bake/", "ShaderNodeTexImage activo con esa imagen"]
idempotent: true
destructive: false
cost: high
requires: ["BKB-SHD-L1-001", "BKB-SHD-L2-006", "BKB-SHD-L3-015"]
tags: ["bake", "textures", "cycles", "uv"]
verification: ["V-MAT", "V-RENDER"]
sources:
  - https://docs.blender.org/manual/en/latest/render/cycles/baking.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.types.BakeSettings.html
  - https://docs.blender.org/api/current/bpy.types.Image.html
---

# Bake de un pass a textura de imagen guardada en disco

## Objetivo
Hornear un pass (DIFFUSE, NORMAL, AO, ROUGHNESS…) del objeto a una textura de imagen y dejarla escrita
en disco con el espacio de color correcto.

## Criterio de aceptación
- La imagen tiene el tamaño pedido, `has_data == True` y `is_dirty == False` tras guardar.
- El archivo existe en `//bake/` con tamaño mayor que 0.
- El mapa de normales o de datos queda en `'Non-Color'`.
- El motor de escena se restaura al valor previo.

## Precondiciones
- `obj.type == 'MESH'` con al menos un UV map sin solapes.
- El objeto tiene material con `node_tree`.
- `size <= 4096` (GOV-005: aviso a 4096², bloqueo a 8192²).
- El bake usa los ajustes de Cycles: el motor se conmuta temporalmente a `CYCLES`.

## Procedimiento
```python
import bpy, os

def bake_pass(obj, bake_type="DIFFUSE", size=2048, margin=16, pass_filter=None):
    # 1. PROBE
    scene = bpy.context.scene
    assert obj.type == "MESH", f"{obj.name} no es MESH"
    assert obj.data.uv_layers, "el bake exige UV map"
    assert obj.data.materials and obj.data.materials[0], "sin material en el slot 0"
    assert size <= 4096, "GOV-005: declara el coste y pide confirmación por encima de 4096"
    prev_engine = scene.render.engine
    mat = obj.data.materials[0]
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    prev_active = nt.nodes.active

    # 2. ACT
    scene.render.engine = "CYCLES"
    name = f"BKB_Bake_{bake_type.title()}"
    img = bpy.data.images.get(name)
    if img is None or tuple(img.size) != (size, size):
        img = bpy.data.images.new(name, width=size, height=size, alpha=False,
                                  float_buffer=(bake_type == "NORMAL"))
    img.colorspace_settings.name = "Non-Color" if bake_type in {"NORMAL", "ROUGHNESS"} else "sRGB"

    tex = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image is img), None) \
          or nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.label = f"BKB_BakeTarget_{bake_type}"
    nt.nodes.active = tex                       # el bake escribe en el nodo ACTIVO

    kwargs = dict(type=bake_type, width=size, height=size, margin=margin,
                  margin_type="EXTEND", target="IMAGE_TEXTURES",
                  use_clear=True, save_mode="INTERNAL")
    if bake_type == "NORMAL":
        kwargs.update(normal_space="TANGENT", normal_r="POS_X",
                      normal_g="POS_Y", normal_b="POS_Z")
    if pass_filter:
        kwargs["pass_filter"] = set(pass_filter)

    with bpy.context.temp_override(active_object=obj, selected_objects=[obj]):
        result = bpy.ops.object.bake(**kwargs)    # INV-02: sin equivalente en API de datos
    assert result == {"FINISHED"}, result

    out_dir = bpy.path.abspath("//bake/")
    os.makedirs(out_dir, exist_ok=True)
    img.filepath_raw = f"//bake/{name}.png"
    img.file_format = "PNG"
    img.save()

    # 3. VERIFY
    path = bpy.path.abspath(img.filepath_raw)
    assert tuple(img.size) == (size, size)
    assert img.has_data and not img.is_dirty
    assert os.path.isfile(path) and os.path.getsize(path) > 0
    scene.render.engine = prev_engine
    nt.nodes.active = prev_active
    return img, path

img, path = bake_pass(bpy.context.object, "NORMAL", size=2048, margin=16)
print(path)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Tamaño y datos | V-MAT | `img.size == (size, size)` y `has_data` |
| Persistencia | V-MAT | `not img.is_dirty` y archivo en disco > 0 bytes |
| Espacio de color | V-MAT | `'Non-Color'` en NORMAL/ROUGHNESS |
| Motor restaurado | V-RENDER | `scene.render.engine == prev_engine` |
| Coste declarado | V-PERF | `size <= 4096` o confirmación explícita |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| "No active image found" | el `ShaderNodeTexImage` activo no tiene imagen | asignar imagen y `nt.nodes.active = tex` |
| "Circular dependency" al hornear | la textura destino está conectada al shader | dejar el nodo destino desconectado |
| Costuras negras en los bordes de isla | margen insuficiente | subir `margin` y usar `margin_type='EXTEND'` |
| Bake perdido al cerrar | imagen solo en memoria | `img.save()` o `img.pack()` |
| Bake en negro | motor no Cycles, o sin luces para COMBINED/DIFFUSE con DIRECT | conmutar a `CYCLES`, revisar `pass_filter` |
| Resultado a rayas | UV solapadas | rehacer UV sin solapes |

## Reversión
```python
if os.path.isfile(path):
    os.remove(path)
if img.users == 0:
    bpy.data.images.remove(img)
```
