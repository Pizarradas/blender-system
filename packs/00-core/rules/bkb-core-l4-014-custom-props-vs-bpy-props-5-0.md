---
id: BKB-CORE-L4-014
title: Guarda el estado del agente en custom properties con prefijo BKB_ y no accedas por diccionario a propiedades ajenas
pack: CORE
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.bpy_struct, bpy.types.ID]
requires: [BKB-CORE-L3-012]
conflicts_with: []
superseded_by: ""
tags: [custom-properties, bpy-props, versioning, blender-5]
verification: [V-GEO]
sources:
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
  - https://docs.blender.org/api/current/bpy.types.bpy_struct.html
  - https://developer.blender.org/docs/release_notes/compatibility/
---

# Custom properties propias, RNA para lo ajeno

## Norma
Persiste el estado del agente como custom properties con prefijo `BKB_` sobre el ID afectado; lee las
propiedades definidas con `bpy.props` por su ruta RNA y nunca por sintaxis de diccionario, y resetea con
`property_unset()`.

## Motivo
En Blender 5.0 el almacenamiento de las propiedades definidas con `bpy.props` se separó de las Custom
Properties: ya no hay acceso de tipo diccionario a esas propiedades, así que `bpy.context.scene['cycles']`
deja de funcionar. El reseteo se hace con `obj.property_unset('cycles')`, y el acceso al almacenamiento
de sistema para versionado con `obj.bl_system_properties_get()`. Además, al cargar ficheros de 4.5 o
anteriores en 5.x los `IDProperties` de custom data se duplican en el almacenamiento de sistema, lo que
puede generar usos de ID que nunca se limpian y coste de rendimiento; borrar esas rutas antiguas rompe la
compatibilidad hacia delante. Las custom properties solo existen en `ID`, `Bone` y `PoseBone`.

## Procedimiento
```python
import bpy, time

def stamp(id_block, rule_ids):
    id_block["BKB_created_by"] = "bkb-agent"
    id_block["BKB_rules"] = ",".join(rule_ids)
    id_block["BKB_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    id_block["BKB_blender"] = bpy.app.version_string

def read_engine_prop(scene, path, default=None):
    # RUTA RNA, nunca scene['cycles']
    try:
        return scene.path_resolve(path)
    except (ValueError, AttributeError):
        return default

def reset(id_block, prop):
    if not id_block.is_property_readonly(prop):
        id_block.property_unset(prop)

obj = bpy.data.objects["BKB_Plate"]
stamp(obj, ["BKB-CORE-L4-014"])
samples = read_engine_prop(bpy.context.scene, "cycles.samples", default=None)
```

## Verificación
```python
assert obj.get("BKB_created_by") == "bkb-agent"
assert "BKB_ts" in obj.keys()
if bpy.app.version >= (5, 0, 0):
    assert bpy.context.scene.get("cycles") is None, "dict access to bpy.props storage must not be used"
```
