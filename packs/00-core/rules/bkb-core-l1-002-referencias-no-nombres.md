---
id: BKB-CORE-L1-002
title: Identifica data-blocks por referencia o session_uid, nunca por el nombre que pediste
pack: CORE
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.ID]
requires: []
conflicts_with: []
superseded_by: ""
tags: [naming, identity, libraries]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
---

# Referencias, no nombres

## Norma
Guarda la referencia devuelta por la API (o su `session_uid`) y no reconstruyas nunca el nombre que
solicitaste; con librerías presentes, resuelve por el par `(nombre, ruta_de_librería)`.

## Motivo
Los gotchas oficiales avisan: "un error habitual es asumir que los datos recién creados reciben el
nombre solicitado". Blender recorta nombres demasiado largos, añade sufijo `.001` si el nombre ya
existe y sustituye el nombre vacío. Además `ID.name` solo es único por tipo **y por librería**, así que
un mismo nombre puede resolver a un ID enlazado en lugar del local. `session_uid` es único durante toda
la sesión y "estable frente a renombrados y realojamientos de memoria".

## Procedimiento
```python
import bpy

mesh = bpy.data.meshes.new("BKB_Plate")     # el nombre real puede diferir
obj = bpy.data.objects.new(mesh.name, mesh)
handle = obj.session_uid                     # identidad estable dentro de la sesión

def resolve(uid, collection):
    for id_block in collection:
        if id_block.session_uid == uid:
            return id_block
    raise LookupError(f"session_uid {uid} no longer present")

local_only = bpy.data.objects.get((obj.name, None))          # fuerza data local
from_lib = bpy.data.objects.get(("Hero", "//chars.blend"))   # ID de esa librería
```

## Verificación
```python
assert resolve(handle, bpy.data.objects) is obj
assert local_only is obj and local_only.library is None
# no dependas del nombre pedido:
assert obj.name.startswith("BKB_Plate")
```
