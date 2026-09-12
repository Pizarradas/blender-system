---
id: RCP-SHD-001
kind: recipe
title: Material PBR completo a partir de un set de texturas en disco
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["obj: Object (MESH con UV map)", "tex_dir: str (ruta con base_color/roughness/metallic/normal)", "name: str"]
outputs: ["Material 'BKB_<name>' asignado al slot 0", "ShaderNodeTexImage por mapa encontrado"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-SHD-L1-002", "BKB-SHD-L1-003", "BKB-SHD-L2-006", "BKB-SHD-L2-007"]
tags: ["material", "pbr", "textures", "principled"]
verification: ["V-MAT", "V-NODE"]
sources:
  - https://docs.blender.org/api/current/bpy.types.ShaderNodeTexImage.html
  - https://docs.blender.org/api/current/bpy.types.ShaderNodeNormalMap.html
  - https://developer.blender.org/docs/release_notes/4.0/python_api/
  - https://docs.blender.org/manual/en/latest/render/color_management.html
---

# Material PBR completo a partir de un set de texturas en disco

## Objetivo
Construir un material Principled con base color, roughness, metallic y normal map correctamente
conectados y con el espacio de color adecuado, y asignarlo al objeto sin duplicar data-blocks.

## Criterio de aceptación
- `obj.material_slots[0].material` es el material esperado y no hay slots `None`.
- Cada `ShaderNodeTexImage` creado tiene `image.has_data == True`.
- Los mapas de datos (roughness, metallic, normal) están en `'Non-Color'`; base color, no.
- El normal map pasa por `ShaderNodeNormalMap` antes del socket `Normal` del Principled.
- Ejecutar la receta dos veces no crea nodos ni materiales adicionales.

## Precondiciones
- `obj.type == 'MESH'` y `obj.data.uv_layers` no vacío.
- `tex_dir` existe y contiene al menos un archivo reconocible por su nombre.
- Blender 4.5+ (en 4.5 se activa `use_nodes`; en 5.x es no-op deprecado).

## Procedimiento
```python
import bpy, os

MAPS = {
    "base_color": {"keys": ("basecolor", "base_color", "albedo", "diffuse", "color"),
                   "socket": ["Base Color"], "cs": "sRGB"},
    "roughness":  {"keys": ("roughness", "rough"), "socket": ["Roughness"], "cs": "Non-Color"},
    "metallic":   {"keys": ("metallic", "metalness", "metal"), "socket": ["Metallic"], "cs": "Non-Color"},
    "normal":     {"keys": ("normal", "nrm"), "socket": ["Normal"], "cs": "Non-Color"},
}

def build_pbr(obj, tex_dir, name):
    # 1. PROBE
    assert obj.type == "MESH", f"{obj.name} no es MESH"
    assert obj.data.uv_layers, "sin UV map: las texturas no tendrán coordenadas"
    root = bpy.path.abspath(tex_dir)
    assert os.path.isdir(root), root
    files = {f.lower(): os.path.join(tex_dir, f) for f in os.listdir(root)}
    found = {}
    for slot, cfg in MAPS.items():
        hit = next((p for fn, p in files.items() if any(k in fn for k in cfg["keys"])), None)
        if hit:
            found[slot] = hit
    assert found, f"ningún mapa reconocido en {root}"

    # 2. ACT
    mat = bpy.data.materials.get(f"BKB_{name}") or bpy.data.materials.new(f"BKB_{name}")
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None) \
           or nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None) \
          or nt.nodes.new("ShaderNodeOutputMaterial")
    if not out.inputs["Surface"].is_linked:
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex_node(label, path, colorspace, x, y):
        node = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeTexImage"
                     and n.label == label), None) or nt.nodes.new("ShaderNodeTexImage")
        node.label = label
        node.location = (x, y)
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        if not img.has_data:
            img.reload()
        assert img.has_data, f"sin datos: {path}"
        node.image = img
        node.interpolation = "Linear"      # capitalizado, no 'LINEAR'
        node.extension = "REPEAT"
        return node

    y = 400
    for slot, path in found.items():
        cfg = MAPS[slot]
        tn = tex_node(slot, path, cfg["cs"], -700, y)
        y -= 300
        if slot == "normal":
            nm = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeNormalMap"), None) \
                 or nt.nodes.new("ShaderNodeNormalMap")
            nm.space = "TANGENT"
            nm.uv_map = obj.data.uv_layers.active.name
            nm.location = (-380, y + 300)
            if not nm.inputs["Color"].is_linked:
                nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            if not bsdf.inputs["Normal"].is_linked:
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            target = next((s for s in cfg["socket"] if s in bsdf.inputs.keys()), None)
            assert target, f"socket ausente en esta versión: {cfg['socket']}"
            if not bsdf.inputs[target].is_linked:
                nt.links.new(tn.outputs["Color"], bsdf.inputs[target])

    while len(obj.data.materials) < 1:
        obj.data.materials.append(None)
    obj.material_slots[0].link = "DATA"
    obj.data.materials[0] = mat

    # 3. VERIFY
    assert obj.material_slots[0].material is mat
    assert None not in list(obj.data.materials)
    for n in nt.nodes:
        if n.bl_idname == "ShaderNodeTexImage":
            assert n.image and n.image.has_data
            if n.label in {"roughness", "metallic", "normal"}:
                assert n.image.colorspace_settings.name == "Non-Color", n.label
    assert out.inputs["Surface"].is_linked
    return mat, found

mat, found = build_pbr(bpy.context.object, "//tex/wood/", "Wood_Oak")
print(sorted(found))
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Slot 0 con material, sin `None` | V-MAT | `obj.material_slots[0].material is mat` |
| Imágenes con datos | V-MAT | `image.has_data` en todos los `ShaderNodeTexImage` |
| Espacios de color | V-MAT | mapas de datos en `'Non-Color'` |
| Normal encadenado | V-NODE | `ShaderNodeNormalMap` entre textura y `Normal` |
| Salida conectada | V-NODE | `out.inputs["Surface"].is_linked` |
| Idempotencia | INV-09 | segunda ejecución sin nodos nuevos (`len(nt.nodes)` estable) |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `KeyError: 'Specular'` | nombre de socket previo a 4.0 | usar la lista de alias de `data/shader-nodes.yaml` |
| Render magenta | imagen sin datos o ruta no resuelta | `bpy.path.abspath` + `img.reload()` (BKB-SHD-L2-007) |
| Relieve invertido | normal map DirectX | invertir canal verde con Separate/Math/Combine |
| Material "lavado" | roughness leído como sRGB | forzar `'Non-Color'` (BKB-SHD-L2-006) |
| Textura sin coordenadas | objeto sin UV map | crear UV antes (pack MOD) |

## Reversión
```python
obj.data.materials.clear()
for n in [n for n in mat.node_tree.nodes if n.label in MAPS]:
    mat.node_tree.nodes.remove(n)
if mat.users == 0:
    bpy.data.materials.remove(mat)
```
