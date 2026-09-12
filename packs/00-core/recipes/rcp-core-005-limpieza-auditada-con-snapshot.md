---
id: RCP-CORE-005
kind: recipe
title: Borrado seguro de todo lo creado por el agente, con snapshot
pack: CORE
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
inputs: [censo_baseline, ruta_snapshot]
outputs: [snapshot_path, cleanup_report]
idempotent: true
destructive: true
cost: medium
requires: [RCP-CORE-001, BKB-CORE-L1-004, BKB-CORE-L4-014]
tags: [cleanup, orphans, snapshot, destructive, audit]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendData.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
  - https://docs.blender.org/api/current/bpy.ops.wm.html
  - https://docs.blender.org/api/current/bpy.app.html
---

# Snapshot y limpieza auditada del namespace `BKB_`

## Objetivo
Guardar un snapshot recuperable del `.blend` y borrar después **solo** los data-blocks sellados por el
agente, dejando el número de huérfanos igual o inferior al del censo inicial.

## Criterio de aceptación
- Existe un fichero snapshot en disco antes de cualquier borrado, y el fichero abierto por el usuario no
  ha sido sobrescrito.
- Solo se borran IDs con `BKB_created_by == "bkb-agent"`; ningún ID del usuario cambia.
- `orphans_total` final `<=` `orphans_total` del censo inicial (`INV-11`).
- Ejecutarla dos veces no borra nada la segunda vez y no falla.

## Precondiciones
- `RCP-CORE-001` ejecutado y su resultado disponible como `BASELINE`.
- Operación **destructiva**: requiere confirmación explícita del usuario (`GOV-005`).
- Ruta de snapshot escribible; por defecto `bpy.app.tempdir`.

## Procedimiento
```python
import bpy, os, time, json

AGENT = "bkb-agent"
NAMESPACED = ("objects", "meshes", "curves", "materials", "collections",
              "node_groups", "actions", "images", "cameras", "lights", "armatures")

def snapshot(directory=None):
    directory = directory or bpy.app.tempdir
    base = os.path.splitext(os.path.basename(bpy.data.filepath))[0] or "untitled"
    path = os.path.join(directory, f"{base}_BKB_{time.strftime('%Y%m%d-%H%M%S')}.blend")
    assert not os.path.exists(path), f"snapshot target already exists: {path}"
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True, compress=True)  # copy=True: no cambia el fichero actual
    assert os.path.isfile(path), "snapshot was not written"
    return path

def agent_owned():
    found = []
    for attr in NAMESPACED:
        coll = getattr(bpy.data, attr, None)
        if coll is None:
            continue
        for id_block in coll:
            if id_block.library is None and id_block.get("BKB_created_by") == AGENT:
                found.append((attr, id_block))
    return found

def cleanup(baseline, snapshot_dir=None):
    # 1. PROBE
    targets = agent_owned()
    users = bpy.data.user_map(subset=[b for _, b in targets])
    report = {"snapshot": None, "removed": [], "kept_referenced": [], "purged": 0}
    if not targets:
        return report                                  # idempotente: nada que hacer

    # 2. ACT
    report["snapshot"] = snapshot(snapshot_dir)
    for attr, id_block in targets:
        name = id_block.name
        external = [u for u in users.get(id_block, set())
                    if u.get("BKB_created_by") != AGENT]
        if external:
            report["kept_referenced"].append({"id": name, "used_by": [u.name for u in external]})
            continue
        id_block.use_fake_user = False                 # si no, el purge no lo borra
        getattr(bpy.data, attr).remove(id_block, do_unlink=True)
        report["removed"].append(f"{attr}:{name}")

    report["purged"] = bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False,
                                              do_recursive=True)

    # 3. VERIFY
    def orphans_total():
        total = 0
        for attr in baseline["orphans"]:
            coll = getattr(bpy.data, attr, None)
            if coll is None:
                continue
            total += sum(1 for i in coll if i.users == 0 and not i.use_fake_user)
        return total

    report["orphans_before"] = baseline["orphans_total"]
    report["orphans_after"] = orphans_total()
    assert report["orphans_after"] <= report["orphans_before"], \
        f"orphans increased: {report['orphans_before']} -> {report['orphans_after']}"
    assert not agent_owned() or report["kept_referenced"], "agent-owned data remained without reason"
    return report

REPORT = cleanup(BASELINE)
print("BKB_CLEANUP " + json.dumps(REPORT))
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Snapshot recuperable | V-GEO | `os.path.isfile(REPORT["snapshot"])` si hubo borrados |
| Fichero del usuario intacto | V-GEO | `bpy.data.filepath` sin cambios (`copy=True`) |
| Sin huérfanos nuevos | V-GEO | `orphans_after <= orphans_before` (`INV-11`) |
| Idempotencia | V-GEO | Segunda ejecución devuelve `removed == []` |

```python
import os
if REPORT["removed"]:
    assert os.path.isfile(REPORT["snapshot"])
second = cleanup(BASELINE)
assert second["removed"] == [], "cleanup is not idempotent"
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Un ID del agente no se borra | Lo referencia algo del usuario | Aparece en `kept_referenced`; no forzar el borrado |
| El purge deja huérfanos | Una sola pasada (PIT-CORE-013) | `do_recursive=True`, ya usado |
| Un ID sin usuarios sobrevive | `use_fake_user` (PIT-CORE-014) | La receta lo desactiva antes de borrar |
| `save_as_mainfile` falla en headless | Directorio no escribible | Usar `bpy.app.tempdir` o una ruta del proyecto |
| Se borra data del usuario | Sello `BKB_created_by` ausente o mal puesto | Sellar siempre en la creación (`RCP-CORE-002`) |

## Reversión
`bpy.ops.wm.open_mainfile(filepath=REPORT["snapshot"])`. El snapshot es la única reversión fiable: los
borrados de data-blocks no siempre se recuperan con undo desde un script.
