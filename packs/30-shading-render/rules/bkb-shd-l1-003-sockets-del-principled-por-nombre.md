---
id: BKB-SHD-L1-003
title: Escribe los sockets del Principled BSDF por nombre introspeccionado, nunca por índice
pack: SHD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["ShaderNodeBsdfPrincipled", "NodeSocket"]
requires: ["BKB-SHD-L1-002"]
conflicts_with: []
superseded_by: ""
tags: ["principled", "sockets", "version", "pbr"]
verification: ["V-NODE"]
sources:
  - https://developer.blender.org/docs/release_notes/4.0/python_api/
  - https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html
  - https://docs.blender.org/api/current/bpy.types.ShaderNodeBsdfPrincipled.html
---

# Escribe los sockets del Principled BSDF por nombre introspeccionado, nunca por índice

## Norma
Accede a las entradas del Principled BSDF por nombre, comprobando antes `node.inputs.keys()`, y
prueba los alias históricos; no uses índices numéricos ni asumas un nombre concreto.

## Motivo
Blender 4.0 renombró entradas del nodo (`Subsurface` → `Subsurface Weight`, `Specular` →
`Specular IOR Level`, `Transmission` → `Transmission Weight`, `Coat` → `Coat Weight`, `Sheen` →
`Sheen Weight`, `Emission` → `Emission Color`), eliminó `Subsurface Color` y cambió `Specular Tint`
de float a color. Cada revisión del modelo (5.2 sigue OpenPBR y añade `Thin Wall` y el panel
*Thin Film*) reordena e introduce sockets, de modo que los índices no son estables entre versiones.
Un índice equivocado escribe en el socket erróneo **sin lanzar excepción**: el material queda mal y no
hay traza del fallo.

## Procedimiento
```python
import bpy

def set_socket(node, candidates, value):
    """Escribe en el primer socket existente. Devuelve el nombre usado o None."""
    keys = node.inputs.keys()
    for name in candidates:
        if name in keys:
            node.inputs[name].default_value = value
            return name
    return None

nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")

used = {}
used["base"] = set_socket(bsdf, ["Base Color"], (0.75, 0.05, 0.05, 1.0))
used["metallic"] = set_socket(bsdf, ["Metallic"], 0.0)
used["roughness"] = set_socket(bsdf, ["Roughness"], 0.4)
used["ior"] = set_socket(bsdf, ["IOR"], 1.45)
used["spec"] = set_socket(bsdf, ["Specular IOR Level", "Specular"], 0.5)
used["transmission"] = set_socket(bsdf, ["Transmission Weight", "Transmission"], 0.0)
used["subsurface"] = set_socket(bsdf, ["Subsurface Weight", "Subsurface"], 0.0)
print({k: v for k, v in used.items()})   # deja traza de qué nombre existía (INV-13)
```

## Verificación
```python
assert all(v is not None for v in used.values()), f"sockets no encontrados: {used}"
assert abs(bsdf.inputs["Roughness"].default_value - 0.4) < 1e-6
assert "Subsurface Color" not in bsdf.inputs.keys()   # eliminado en 4.0
```
