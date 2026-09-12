---
id: BKB-MOD-L4
title: Modelado en producción, lotes y presupuestos
pack: MOD
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
verification: [V-GEO, V-MOD, V-PERF]
sources:
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.types.Modifier.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bmesh.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html
---

# L4 · Producción

## 1. Lo que cambia cuando hay volumen

Con un objeto, cualquier enfoque funciona. Con 500, tres cosas dejan de ser opcionales: el presupuesto
declarado, la escritura por bloque en lugar de por elemento, y el aislamiento de fallos por objeto.

### Escritura por bloque

Iterar `for v in me.vertices: v.co = ...` sobre 500k vértices es órdenes de magnitud más lento que
`foreach_set`. La regla: si escribes o lees el mismo campo en todos los elementos de un dominio, usa
`foreach_get` / `foreach_set` con un array plano.

```python
import numpy as np

n = len(me.vertices)
co = np.empty(n * 3, dtype=np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(n, 3)
co[:, 2] *= 0.5
me.vertices.foreach_set("co", co.ravel())
me.update()
```

`foreach_get`/`foreach_set` no validan longitudes con mensajes útiles: un array del tamaño equivocado
puede corromper datos silenciosamente. Calcula `n` del propio mesh, nunca de una suposición.

Para atributos genéricos el campo depende del tipo: `value` para `FLOAT`/`INT`/`BOOLEAN`, `vector` para
`FLOAT_VECTOR`/`FLOAT2`, `color` para los de color. Compruébalo antes del bucle:
`attr.data[0].bl_rna.properties.keys()`.

### Aislamiento por objeto

Un lote no puede morir por un objeto. Patrón obligatorio: un reporte por objeto, excepción capturada,
y un resumen agregado al final.

```python
report = []
for obj in targets:
    entry = {"name": obj.name, "status": "ok"}
    try:
        entry["before"] = bkb_counts(obj, evaluated=True)
        bkb_process(obj)                       # la mutación de la tarea
        entry["after"] = bkb_counts(obj, evaluated=True)
        entry["delta_faces"] = entry["after"]["faces"] - entry["before"]["faces"]
    except Exception as exc:                   # noqa: BLE001 — aislamiento deliberado
        entry["status"] = "error"
        entry["error"] = f"{type(exc).__name__}: {exc}"
    report.append(entry)

ok = sum(1 for e in report if e["status"] == "ok")
print(f"procesados {ok}/{len(report)}")
```

El resumen tiene que decir **cuántos fallaron y por qué**, no solo cuántos salieron bien.

## 2. Presupuestos y umbrales

`GOV-005` fija los límites; en producción hay que comprobarlos **antes** de mutar (`INV-14`).

| Métrica | Aviso | Bloqueo |
|---|---|---|
| verts por objeto | 1 M | 10 M |
| instancias | 100 k | 1 M |
| niveles de Subdivision Surface en viewport | 3 | 5 |
| `voxel_size` relativo a la diagonal del bbox | < diag/200 | < diag/1000 |

```python
def bkb_gate(obj, est_faces, est_verts=None):
    """Devuelve ('ok'|'warn'|'block', motivo). No muta nada."""
    v = est_verts if est_verts is not None else est_faces * 2
    if v > 10_000_000:
        return "block", f"estimación {v} verts > 10M"
    if v > 1_000_000:
        return "warn", f"estimación {v} verts > 1M"
    for m in obj.modifiers:
        if m.type in {"SUBSURF", "MULTIRES"} and m.show_viewport and m.levels >= 5:
            return "block", f"{m.name}.levels = {m.levels}"
        if m.type == "REMESH" and m.mode == "VOXEL":
            diag = bkb_bbox_diag(obj)
            if m.voxel_size < diag / 1000:
                return "block", f"voxel_size {m.voxel_size} < diag/1000"
            if m.voxel_size < diag / 200:
                return "warn", f"voxel_size {m.voxel_size} < diag/200"
    return "ok", ""
```

Un `block` no se negocia: se aborta y se reporta. Un `warn` se ejecuta y se reporta como aviso en el
resumen final. Ejecutar un `block` "porque probablemente aguante" es exactamente el fallo que `GOV-005`
existe para evitar.

Divergencia viewport/render: `levels` y `render_levels` son independientes, y `show_viewport` y
`show_render` también. En producción hay que auditarla explícitamente:

```python
def bkb_audit_viewport_render(obj):
    issues = []
    for m in obj.modifiers:
        if m.show_viewport != m.show_render:
            issues.append(f"{m.name}: viewport={m.show_viewport} render={m.show_render}")
        if m.type in {"SUBSURF", "MULTIRES"} and m.levels != m.render_levels:
            issues.append(f"{m.name}: levels={m.levels} render_levels={m.render_levels}")
    return issues
```

Esa divergencia a veces es **intencionada** (viewport ligero, render pesado). El agente no debe
"corregirla" sin instrucción: debe reportarla.

## 3. Headless y determinismo

En `blender --background --python script.py`:

- No hay áreas ni regiones utilizables, por lo que muchos operadores fallan con
  `RuntimeError: Operator ... context is incorrect`. Toda operación que dependa de la vista (unwrap con
  ajuste visual, `dyntopo_detail_size_edit`, `voxel_size_edit`) queda descartada.
- El modo activo puede no ser el que crees. Nunca asumas `OBJECT`: comprueba `bpy.context.mode` y
  restaura el modo original al terminar (`INV-12`).
- `bpy.context.mode` devuelve `'OBJECT'`, `'EDIT_MESH'`, `'SCULPT'`, mientras
  `bpy.ops.object.mode_set(mode=...)` espera `'OBJECT'`, `'EDIT'`, `'SCULPT'`. **No son el mismo
  vocabulario**: no reutilices el valor leído como argumento.
- El depsgraph no se actualiza solo tras cada cambio de propiedad. Antes de medir el evaluado:
  `bpy.context.view_layer.update()`.

Estrategia: en headless, todo por `bmesh` y API de datos; los operadores que quedan (aplicar
modificador, remesh, unwrap) se envuelven en `temp_override` con el objeto explícito y se verifica el
resultado por conteo, nunca visualmente.

## 4. Higiene de data-blocks

Un pipeline de modelado genera basura con facilidad y `INV-11` la prohíbe.

- Cada `obj.data.copy()` crea un `Mesh` nuevo. Si lo usas como snapshot y luego lo descartas, quítalo
  con `bpy.data.meshes.remove(me_backup)`. Si tiene que sobrevivir al guardado, `use_fake_user = True`.
- Cada `to_mesh()` **exige** su `to_mesh_clear()`, en `finally`.
- Cada `bmesh.new()` **exige** su `free()`, en `finally`. Los de `from_edit_mesh` no.
- Aplicar un modificador sobre un mesh multiusuario falla salvo `single_user=True`, que **crea una copia
  nueva**: el conteo de data-blocks sube.
- Duplicar objetos para snapshot multiplica meshes; preferible copiar solo el data-block.

Auditoría al final del lote:

```python
orphan_meshes = [m.name for m in bpy.data.meshes if m.users == 0 and not m.use_fake_user]
```

Ese número debe ser el mismo antes y después del script, o la diferencia debe estar justificada en el
reporte.

## 5. Intercambio y exportación

Lo que el pack MOD debe garantizar antes de entregar a un exportador:

- **Triangulación**: el destino manda. Si exige tris, `TRIANGULATE` como **último** modificador, con
  `min_vertices=4`, y sin aplicarlo si el pipeline permite triangular en la exportación (menos
  destructivo). Recuerda `keep_custom_normals` si las hay.
- **Escala y unidades**: `obj.scale` uniforme y aplicada donde el formato no soporta escala de objeto.
  `scene.unit_settings.scale_length` documentado en el reporte (`INV-07`).
- **UVs**: `active_render` apuntando al UV map correcto, no solo `active`. Nombres estables (`UVMap`,
  `UVMap_lightmap`), no autogenerados.
- **Normales**: decidir explícitamente si se exportan custom split normals. `has_custom_normals`
  documentado en el reporte.
- **Materiales**: `mesh.validate_material_indices()` devuelve `True` si tuvo que corregir índices fuera
  de rango. Ejecutarlo y reportar el resultado.
- **Manifold**: para impresión 3D o simulación, `non_manifold_edges == 0` y `boundary_edges == 0` son
  precondiciones duras, no recomendaciones.
- **Nombres**: sin caracteres que el formato destino no soporte, y sin sufijos `.001` accidentales de
  duplicados.

## 6. Reversibilidad

`INV-06` exige que toda operación destructiva sea reversible o que el snapshot sea explícito. En este
dominio las operaciones destructivas son: aplicar cualquier modificador, `voxel_remesh`,
`quadriflow_remesh`, `mesh.split_faces()`, `mesh.clear_geometry()`,
`customdata_custom_splitnormals_clear()`, `remove_doubles`, `dissolve_degenerate`, y aplicar escala.

```python
def bkb_snapshot(obj, tag="pre"):
    me = obj.data.copy()
    me.name = f"BKB_snap_{tag}_{obj.data.name}"
    me.use_fake_user = True
    return me

def bkb_restore(obj, snap):
    old = obj.data
    obj.data = snap
    if old.users == 0:
        bpy.data.meshes.remove(old)
```

No confíes en la pila de undo: en headless no hay undo fiable, y en un lote el undo no es granular por
objeto. El snapshot explícito es la única garantía.

## 7. Estructura del reporte final

Un trabajo de modelado en producción entrega, como mínimo:

1. **Versión**: `bpy.app.version_string` y qué rama de API se usó donde hubo bifurcación (`INV-01`).
2. **Objetos procesados**: nombres, con `ok` / `warn` / `error` por objeto.
3. **Deltas de topología**: `verts`, `faces`, `tris_render`, `ngons` antes → después, medidos sobre el
   evaluado, con el delta explícito.
4. **Salud**: `non_manifold_edges`, `degenerate_faces`, `loose_verts`, signo del volumen.
5. **Stack**: por objeto, lista ordenada de `(index, name, type, show_viewport, show_render)`.
6. **Presupuesto**: estimación previa, límite declarado, resultado real.
7. **Capas de datos**: UV maps, atributos y `has_custom_normals` antes → después.
8. **Snapshots**: nombres de los data-blocks de respaldo y si se conservan o se eliminaron.
9. **Advertencias**: todo lo aproximado (por ejemplo, la detección de solape UV por rejilla de L3) y
   todo lo que no se pudo verificar. Silenciar una limitación es peor que no medirla.

Lo que **no** se debe reportar: "quedó bien", "se ve correcto", "debería funcionar". Sin número medido
sobre el mesh evaluado, no hay verificación (`INV-05`, `INV-13`).
