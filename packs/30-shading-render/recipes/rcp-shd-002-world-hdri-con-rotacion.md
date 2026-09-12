---
id: RCP-SHD-002
kind: recipe
title: World con HDRI, rotación controlada y fondo opcionalmente transparente
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["hdri_path: str", "strength: float", "rotation_z: float (radianes)", "transparent: bool"]
outputs: ["World 'BKB_World' asignado a la escena", "cadena TexCoord -> Mapping -> Environment -> Background -> Output"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-SHD-L1-002", "BKB-SHD-L2-007"]
tags: ["world", "hdri", "lighting", "environment"]
verification: ["V-NODE", "V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.types.World.html
  - https://docs.blender.org/api/current/bpy.types.ShaderNodeTexEnvironment.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# World con HDRI, rotación controlada y fondo opcionalmente transparente

## Objetivo
Iluminar la escena con un HDRI, poder rotarlo por Python y decidir si el fondo aparece en la imagen o
se entrega con alfa.

## Criterio de aceptación
- `scene.world` es el world creado y su árbol termina en `ShaderNodeOutputWorld`.
- El `ShaderNodeTexEnvironment` tiene imagen con datos.
- La rotación es un valor leído en `mapping.inputs["Rotation"].default_value[2]`.
- Con `transparent=True`, `scene.render.film_transparent` es `True` y `color_mode` es `'RGBA'`.

## Precondiciones
- Archivo HDRI (`.exr`/`.hdr`) accesible; ruta relativa solo si el `.blend` está guardado.

## Procedimiento
```python
import bpy, os, math

def setup_hdri(hdri_path, strength=1.0, rotation_z=0.0, transparent=False):
    # 1. PROBE
    p = bpy.path.abspath(hdri_path)
    assert os.path.isfile(p), p
    scene = bpy.context.scene

    # 2. ACT
    world = bpy.data.worlds.get("BKB_World") or bpy.data.worlds.new("BKB_World")
    scene.world = world
    if getattr(world, "node_tree", None) is None:
        world.use_nodes = True
    nt = world.node_tree

    def node(bl_idname, x, y):
        n = next((k for k in nt.nodes if k.bl_idname == bl_idname), None) \
            or nt.nodes.new(bl_idname)
        n.location = (x, y)
        return n

    coord = node("ShaderNodeTexCoord", -1000, 0)
    mapping = node("ShaderNodeMapping", -800, 0)
    env = node("ShaderNodeTexEnvironment", -500, 0)
    bg = node("ShaderNodeBackground", -200, 0)
    out = node("ShaderNodeOutputWorld", 0, 0)

    img = bpy.data.images.load(hdri_path, check_existing=True)
    if not img.has_data:
        img.reload()
    assert img.has_data, f"HDRI sin datos: {p}"
    env.image = img
    mapping.vector_type = "POINT"
    mapping.inputs["Rotation"].default_value[2] = rotation_z
    bg.inputs["Strength"].default_value = strength

    for a, b in ((coord.outputs["Generated"], mapping.inputs["Vector"]),
                 (mapping.outputs["Vector"], env.inputs["Vector"]),
                 (env.outputs["Color"], bg.inputs["Color"]),
                 (bg.outputs["Background"], out.inputs["Surface"])):
        if not b.is_linked:
            nt.links.new(a, b)

    scene.render.film_transparent = bool(transparent)
    if transparent:
        im = scene.render.image_settings
        if hasattr(im, "media_type"):
            im.media_type = "IMAGE"
        if "RGBA" in [i.identifier for i in im.bl_rna.properties["color_mode"].enum_items]:
            im.color_mode = "RGBA"

    # 3. VERIFY
    assert scene.world is world and out.inputs["Surface"].is_linked
    assert env.image.has_data
    return world

world = setup_hdri("//hdri/studio.exr", strength=1.0, rotation_z=math.radians(35), transparent=False)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| World asignado | V-RENDER | `scene.world is world` |
| Salida conectada | V-NODE | `ShaderNodeOutputWorld.inputs["Surface"].is_linked` |
| HDRI con datos | V-MAT | `env.image.has_data` |
| Rotación aplicada | V-NODE | `mapping.inputs["Rotation"].default_value[2] == rotation_z` |
| Alfa coherente | V-RENDER | `film_transparent` y `color_mode='RGBA'` a la vez |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Escena negra | `scene.world` sin asignar o `Strength` a 0 | asignar world y revisar el socket |
| HDRI plano o costura visible | `projection` incorrecta en el Environment | `EQUIRECTANGULAR` para latlong |
| Fondo negro en PNG con alfa | `color_mode='RGB'` con `film_transparent` | poner `'RGBA'` |
| Rotación sin efecto | Mapping conectado tras el Environment | Mapping va **antes**, al socket `Vector` |
| HDRI en `'Non-Color'` | tratado como mapa de datos | dejar el espacio de color lineal/HDR |

## Reversión
```python
scene.render.film_transparent = False
if world.users <= 1:
    bpy.context.scene.world = None
    bpy.data.worlds.remove(world)
```
