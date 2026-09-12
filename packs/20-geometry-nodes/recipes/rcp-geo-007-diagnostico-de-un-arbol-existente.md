---
id: RCP-GEO-007
kind: recipe
title: Diagnóstico completo de un node group existente y de su modifier
pack: GEO
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [objeto o node_group]
outputs: [informe de problemas, mapa de identificadores]
idempotent: true
destructive: false
cost: low
requires: [BKB-GEO-L4-012]
tags: [depuracion, node_warnings, auditoria, informe]
verification: [V-NODE, V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterface.html
  - https://docs.blender.org/api/current/bpy.types.NodeLink.html
  - https://docs.blender.org/manual/en/latest/editors/spreadsheet.html
---

# Diagnóstico de un árbol existente

## Objetivo

Producir un informe legible del estado de un árbol de Geometry Nodes y de su modifier —avisos,
nodos silenciados, sockets de geometría sin conectar, nodos con `bl_idname` desconocido, salida sin
enlazar, identificadores expuestos— sin modificar nada.

## Criterio de aceptación

- La receta no muta el árbol ni la escena (solo lectura y `update_tag`).
- Devuelve una lista de problemas vacía cuando el árbol es correcto.
- Detecta `NodeUndefined`, nodos muted, `Group Output` desconectado y avisos del modifier.

## Precondiciones

- El objeto tiene al menos un modifier `NODES` con `node_group` asignado.

## Procedimiento

```python
import bpy

OBJ_NAME = "Suelo"
GEOMETRY_LIKE = {'NodeSocketGeometry', 'NodeSocketObject',
                 'NodeSocketCollection', 'NodeSocketMaterial'}

def diagnose(obj):
    report = {"object": obj.name, "modifiers": []}
    for mod in [m for m in obj.modifiers if m.type == 'NODES']:
        entry = {"name": mod.name, "group": getattr(mod.node_group, "name", None),
                 "problems": [], "inputs": {}}
        tree = mod.node_group
        if tree is None:
            entry["problems"].append("modifier NODES sin node_group asignado")
            report["modifiers"].append(entry)
            continue

        for w in mod.node_warnings:
            entry["problems"].append(f"warning[{w.type}]: {w.message}")

        for node in tree.nodes:
            if node.bl_idname == 'NodeUndefined':
                entry["problems"].append(f"{node.name}: bl_idname desconocido "
                                         "(nodo de otra versión o add-on ausente)")
            if node.mute:
                entry["problems"].append(f"{node.name}: muted")
            if node.bl_idname in {'NodeFrame', 'NodeReroute'}:
                continue
            for s in node.inputs:
                if (not s.is_linked) and s.enabled and not s.hide \
                        and s.bl_idname in GEOMETRY_LIKE:
                    entry["problems"].append(f"{node.name}.{s.name}: "
                                             f"{s.bl_idname} sin conectar")

        actives = [n for n in tree.nodes
                   if n.bl_idname == 'NodeGroupOutput' and n.is_active_output]
        if len(actives) != 1:
            entry["problems"].append(f"{len(actives)} NodeGroupOutput activos (se espera 1)")
        elif not actives[0].inputs[0].is_linked:
            entry["problems"].append("el Group Output activo no recibe geometría")

        entry["problems"] += [f"link inválido: {l.from_node.name} -> {l.to_node.name}"
                              for l in tree.links if not l.is_valid]

        for item in tree.interface.items_tree:
            if item.item_type == 'SOCKET' and item.in_out == 'INPUT':
                entry["inputs"][item.name] = {
                    "identifier": item.identifier,
                    "type": item.bl_socket_idname,
                    "visible": mod.is_input_visible(item.identifier),
                    "used": mod.is_input_used(item.identifier),
                }
        report["modifiers"].append(entry)
    return report

obj = bpy.data.objects[OBJ_NAME]
obj.update_tag()
bpy.context.view_layer.update()      # los avisos se pueblan tras evaluar
report = diagnose(obj)

for mod_entry in report["modifiers"]:
    print(f"[{mod_entry['name']}] grupo={mod_entry['group']}")
    for name, info in mod_entry["inputs"].items():
        print(f"  {name}: {info['identifier']} ({info['type']}) "
              f"visible={info['visible']} used={info['used']}")
    for p in mod_entry["problems"]:
        print(f"  PROBLEMA: {p}")

problems = [p for m in report["modifiers"] for p in m["problems"]]
assert not problems, problems
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| Informe sin problemas | V-NODE | `problems == []` |
| Avisos del modifier leídos | V-MOD | se recorre `mod.node_warnings` tras `view_layer.update()` |
| Identificadores listados | V-MOD | cada input con `identifier`, `visible` y `used` |
| Sin mutación | V-MOD | el árbol conserva el mismo número de nodos y links |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `node_warnings` está vacío pese al error visible | Se leyó antes de evaluar | `obj.update_tag()` + `bpy.context.view_layer.update()` |
| Falsos positivos de "socket sin conectar" | Sockets que aceptan valor por defecto | Limitar la auditoría a sockets tipo geometría/datablock |
| `NodeUndefined` tras abrir un fichero | El fichero se creó en una versión con nodos que aquí no existen | Abrir en la versión original o reconstruir el nodo |
| El informe no ve nada | El modifier no tiene `node_group` | Asignar el árbol (`RCP-GEO-001`) |

## Reversión

No aplica: la receta es de solo lectura.
