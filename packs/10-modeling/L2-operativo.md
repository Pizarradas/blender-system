---
id: BKB-MOD-L2
title: Operativa de modelado, modificadores y UVs
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
verification: [V-GEO, V-MOD, V-PERF]
sources:
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html
  - https://docs.blender.org/api/current/bpy.types.Modifier.html
  - https://docs.blender.org/api/current/bpy.types.UVLoopLayers.html
  - https://docs.blender.org/api/current/bpy.ops.mesh.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.ops.uv.html
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/booleans.html
---

# L2 · Operativa

Este nivel asume L1. Todo lo que sigue es el ciclo **PROBE → PLAN → MUTATE → VERIFY** aplicado al
dominio de modelado. Las propiedades y enums citados están transcritos literalmente en
`data/mesh-modifiers.yaml`, `data/bmesh-ops.yaml`, `data/mesh-data-model.yaml` y
`data/operators-context.yaml`.

## 1. PROBE: la función de conteo que va antes de todo

Sin una medición previa no hay verificación posible (`INV-05`). El probe canónico de este pack:

```python
import bpy, bmesh

def bkb_counts(obj, evaluated=False):
    """Conteos de topología. evaluated=True mide el resultado del stack."""
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get()
        me = obj.evaluated_get(dg).to_mesh()
        try:
            return _bkb_counts_mesh(me)
        finally:
            obj.evaluated_get(dg).to_mesh_clear()
    return _bkb_counts_mesh(obj.data)

def _bkb_counts_mesh(me):
    me.calc_loop_triangles()
    ngons = sum(1 for p in me.polygons if p.loop_total > 4)
    tris  = sum(1 for p in me.polygons if p.loop_total == 3)
    return {
        "verts": len(me.vertices),
        "edges": len(me.edges),
        "faces": len(me.polygons),
        "loops": len(me.loops),
        "tris_render": len(me.loop_triangles),
        "ngons": ngons,
        "tris": tris,
        "quads": len(me.polygons) - ngons - tris,
        "uv_layers": [l.name for l in me.uv_layers],
        "custom_normals": me.has_custom_normals,
        "normals_domain": me.normals_domain,
    }
```

Dos cosas no negociables:

- `to_mesh()` **siempre** va emparejado con `to_mesh_clear()` en un `finally`. Si no, el mesh temporal
  queda vivo y el fichero crece (`INV-11`).
- `evaluated=False` mide el data-block; `evaluated=True` mide el efecto de los modificadores. Declarar
  cuál usas en el PLAN evita la mitad de los falsos negativos de este dominio.

Probe de salud, complementario:

```python
def bkb_health(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    try:
        non_manifold_e = [e for e in bm.edges if not e.is_manifold]
        boundary_e     = [e for e in bm.edges if e.is_boundary]
        wire_e         = [e for e in bm.edges if e.is_wire]
        loose_v        = [v for v in bm.verts if not v.link_edges]
        degenerate_f   = [f for f in bm.faces if f.calc_area() < 1e-8]
        poles          = [v for v in bm.verts if len(v.link_edges) not in (0, 3, 4)]
        return {
            "non_manifold_edges": len(non_manifold_e),
            "boundary_edges": len(boundary_e),
            "wire_edges": len(wire_e),
            "loose_verts": len(loose_v),
            "degenerate_faces": len(degenerate_f),
            "high_valence_poles": len(poles),
            "volume_signed": bm.calc_volume(signed=True),
            "is_closed": len(non_manifold_e) == 0 and len(boundary_e) == 0,
        }
    finally:
        bm.free()
```

`calc_volume(signed=True)` negativo en una malla cerrada indica **winding invertido global**: es la
prueba más rápida de normales al revés, y no depende de la cámara ni del shading.

## 2. Construcción programática

### `from_pydata`

Firma literal: `from_pydata(vertices, edges, faces, shade_flat=True)`
([Mesh](https://docs.blender.org/api/current/bpy.types.Mesh.html)).

```python
me = bpy.data.meshes.new("BKB_plate")
me.from_pydata(
    [(0,0,0), (1,0,0), (1,1,0), (0,1,0)],
    [],                       # dejar vacío y derivar de faces
    [(0,1,2,3)],
)
me.update(calc_edges=True)    # update(*, calc_edges=False, calc_edges_loose=False)
if me.validate(verbose=False):
    raise RuntimeError("from_pydata produjo geometría inválida")
obj = bpy.data.objects.new("BKB_plate", me)
bpy.context.collection.objects.link(obj)
```

Reglas:

- **El orden de los índices de cada cara define el winding**, y por tanto la normal. Antihorario visto
  desde donde debe apuntar la normal. Si construyes por generación algorítmica, no confíes en el orden:
  ejecuta `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)` al final.
- Pasar `edges=[]` es lo correcto cuando hay caras, pero **obliga** a `me.update(calc_edges=True)`.
- `me.validate()` devuelve `True` cuando **encontró y corrigió** problemas. Un `True` es una alarma,
  no un éxito. `clean_customdata` está documentado como Deprecated / sin efecto: no lo pases.
- `validate_material_indices()` es aparte, y también devuelve `True` si tuvo que corregir.
- `shade_flat=True` es el default: si quieres smooth, pásalo a `False` o llama a `me.shade_smooth()`.

### Primitivas deterministas

`bpy.ops.mesh.primitive_*` depende del contexto, del modo y de la posición del cursor 3D. La vía
determinista es `bmesh.ops.create_*` con una matriz explícita:

```python
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=2.0, matrix=mathutils.Matrix.Identity(4), calc_uvs=True)
bm.to_mesh(me)
bm.free()
```

Disponibles: `create_cube`, `create_grid`, `create_circle`, `create_uvsphere`, `create_icosphere`,
`create_cone`, `create_monkey` ([bmesh.ops](https://docs.blender.org/api/current/bmesh.ops.html)).

## 3. Limpieza de topología

Orden correcto, y el orden importa porque cada paso puede crear trabajo para el siguiente:

1. **Doubles** — `bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)`. Ojo: el default de `dist`
   en la firma es `0`, que no fusiona nada. Para auditar sin mutar,
   `bmesh.ops.find_doubles(...)` devuelve `{'targetmap': ...}` y no toca la malla.
2. **Geometría suelta** — vértices sin aristas y aristas wire:
   `bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context='VERTS')`.
   El enum de `context` es `VERTS`, `EDGES`, `FACES_ONLY`, `EDGES_FACES`, `FACES`,
   `FACES_KEEP_BOUNDARY`, `TAGGED_ONLY`.
3. **Caras degeneradas** — `bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)`.
4. **Normales** — `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)`.
5. **Recuento y verificación** — repetir `bkb_health` y comparar.

Hacerlo al revés (normales primero) desperdicia el trabajo, porque disolver degeneradas cambia la
adyacencia y vuelve a dejar normales indefinidas.

Equivalentes por operador, solo si ya estás en Edit Mode por otra razón:
`bpy.ops.mesh.remove_doubles(threshold=0.0001, use_centroid=True, use_unselected=False, use_sharp_edge_from_normals=False)`,
`bpy.ops.mesh.delete_loose(use_verts=True, use_edges=True, use_faces=False)`,
`bpy.ops.mesh.dissolve_degenerate(threshold=0.0001)`,
`bpy.ops.mesh.normals_make_consistent(inside=False)`. Todos exigen selección previa; ninguno la hace
por ti.

## 4. Modificadores: alta idempotente y orden

### Alta idempotente

`INV-09` + `INV-10`: nombre con prefijo `BKB_` y `get` antes de `new`.

```python
def bkb_mod(obj, name, mtype):
    mod = obj.modifiers.get(name)
    if mod is None:
        mod = obj.modifiers.new(name=name, type=mtype)
    elif mod.type != mtype:
        raise RuntimeError(f"{name} existe con type={mod.type}, se esperaba {mtype}")
    return mod

bev = bkb_mod(obj, "BKB_Bevel", "BEVEL")
```

`obj.modifiers.new(name, type)` puede **renombrar** si el nombre ya existe (`BKB_Bevel.001`), por lo
que llamarlo dos veces sin el `get` deja dos modificadores y una verificación que pasa por accidente.
Nunca guardes el nombre como identidad: guarda la referencia (`INV-04`).

### Orden

`obj.modifiers.new()` añade **siempre al final** del stack; el manual lo dice explícitamente
([modifiers intro](https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html)).
Para reordenar, la API de datos: `obj.modifiers.move(from_index, to_index)`. El operador
`bpy.ops.object.modifier_move_to_index(modifier=..., index=...)` existe pero es la segunda opción.

```python
def bkb_enforce_order(obj, wanted):          # wanted: lista de nombres BKB_*
    for target, name in enumerate(wanted):
        cur = next(i for i, m in enumerate(obj.modifiers) if m.name == name)
        if cur != target:
            obj.modifiers.move(cur, target)
```

Órdenes verificados y sus razones están en `data/mesh-modifiers.yaml` → `stack_orders`. El resumen
operativo para hard surface: `MIRROR → ARRAY → BOOLEAN → BEVEL → WELD → SUBSURF → TRIANGULATE`.
Antipatrones concretos: Bevel antes de Boolean (el solver ve caras casi coplanares), Subsurf antes de
Boolean (multiplica el coste ~×4 por nivel sin beneficio), Triangulate en cualquier posición que no
sea la última.

### Los defaults que sorprenden

Verificados en RNA, y cada uno ha costado horas a alguien:

| Modificador | Propiedad | Default | Por qué importa |
|---|---|---|---|
| `BEVEL` | `segments` | `1` | un solo segmento es un chaflán, no un redondeo |
| `BEVEL` | `offset_type` | `'OFFSET'` | `width` **no** es la anchura visible salvo con `'WIDTH'` |
| `BEVEL` | `limit_method` | `'ANGLE'` con `angle_limit=0.523599` (30°) | biselará aristas que no esperas |
| `SOLIDIFY` | `offset` | `-1.0` | el grosor crece **hacia dentro**; para simétrico, `0.0` |
| `ARRAY` | `use_relative_offset` | `True` | si activas `use_constant_offset` los dos se **suman** |
| `MIRROR` | `use_axis` | `(False, False, False)` | array de 3 bools, no un enum; ningún eje activo por defecto desde la API |
| `SUBSURF` | `levels` / `render_levels` | `1` / `2` | viewport y render difieren de fábrica |
| `DECIMATE` | `decimate_type` | `'COLLAPSE'` | `ratio` solo aplica a COLLAPSE; con UNSUBDIV manda `iterations`, con DISSOLVE `angle_limit` |
| `WELD` | `mode` | `'ALL'` | suelda vértices sin conexión topológica: cierra huecos que querías |
| `TRIANGULATE` | `min_vertices` | `4` | ponlo a `5` para triangular solo n-gons |
| `DISPLACE` | `mid_level` | `0.5` | textura negra desplaza `-0.5 * strength` |
| `SHRINKWRAP` | `target` | `None` | sin target es **no-op silencioso**, sin excepción |

### Aplicar

`bpy.ops.object.modifier_apply(modifier='', report=False, merge_customdata=True, single_user=False, all_keyframes=False, use_selected_objects=False)`.
Es destructivo, no tiene alternativa por API de datos, y exige:

- **Snapshot previo** (`INV-06`): `me_backup = obj.data.copy()` o un duplicado del objeto.
- `temp_override` con `object`, `active_object` y `selected_editable_objects` (`INV-02`, `INV-12`).
- Consciencia de que **falla si el mesh es multiusuario** salvo `single_user=True`.
- Consciencia de que `merge_customdata=True` fusiona UVs que comparten vértice: puede alterarlas.

```python
with bpy.context.temp_override(object=obj, active_object=obj,
                               selected_objects=[obj], selected_editable_objects=[obj]):
    bpy.ops.object.modifier_apply(modifier=bev.name)
```

Para **leer** el resultado sin aplicar, la vía correcta no es aplicar y deshacer: es
`obj.evaluated_get(dg).to_mesh()`.

## 5. Booleanos

El manual es explícito: "Only Manifold meshes are guaranteed to give proper results. Non-manifold ones
(especially meshes with holes) will usually work well, but might give odd glitches and artifacts.
However, the Manifold Solver will not work at all on non-manifold meshes"
([booleans](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/booleans.html)).

Procedimiento obligatorio:

1. **Precondición** en ambos operandos: `non_manifold_edges == 0`. Si no se cumple, o se limpia primero
   o se prohíbe `solver='MANIFOLD'`.
2. **Solver por versión.** El identificador rápido cambió de nombre:

```python
FAST = "FAST" if bpy.app.version < (5, 0) else "FLOAT"
mod.solver = "EXACT"      # 'EXACT' existe en ambas ramas y es el default
```

En 4.5 los valores son `FAST`, `EXACT`, `MANIFOLD`
([4.5 RNA](https://docs.blender.org/api/4.5/bpy.types.BooleanModifier.html)); en 5.x son `FLOAT`,
`EXACT`, `MANIFOLD` ([5.2 RNA](https://docs.blender.org/api/5.2/bpy.types.BooleanModifier.html)).
Escribir el identificador de la otra rama lanza `TypeError`.

3. **`operation`**: `INTERSECT`, `UNION`, `DIFFERENCE` (default `DIFFERENCE`).
4. **`operand_type`**: `OBJECT` o `COLLECTION`. Con `COLLECTION` la propiedad `object` se ignora.
5. **Escala uniforme y no-cero** en ambos objetos.
6. **`use_self` y `use_hole_tolerant`** son mitigaciones, no soluciones: encarecen y no garantizan
   resultado.
7. **Verificación**: `bkb_counts(obj, evaluated=True)` debe mostrar delta de caras distinto de cero;
   `degenerate_faces` sobre el evaluado debe ser 0; el volumen firmado debe tener el signo esperado
   (una `DIFFERENCE` reduce volumen).

Un boolean que "no hace nada" casi siempre es: solver no soportado silenciosamente, operandos que no
se intersecan, `object` sin asignar, o el modificador está por debajo de otro que ya cerró la malla.

## 6. Normales y sombreado

```python
me.shade_smooth()                       # elimina el atributo sharp_face
me.set_sharp_from_angle(angle=0.5236)   # 30° -> rellena sharp_edge
```

`set_sharp_from_angle` está documentado como "Reset and fill the 'sharp_edge' attribute based on the
angle of faces neighboring manifold edges". **Resetea**: pierdes los sharp marcados a mano.

Si necesitas no destructivo, `bpy.ops.object.shade_auto_smooth(use_auto_smooth=True, angle=0.523599)`
añade el modificador node group "Smooth by Angle". Eso implica que el stack gana un modificador de tipo
`NODES` que hay que contar en la verificación y que depende de la biblioteca Essentials.

Custom split normals:

```python
me.normals_split_custom_set_from_vertices(vecs)   # una normal por vértice
assert me.has_custom_normals
```

Los vectores cero mantienen la normal automática. Para limpiarlas:
`bpy.ops.mesh.customdata_custom_splitnormals_clear()`, y verificar
`me.has_custom_normals is False`.

Advertencia de interacción: `TRIANGULATE` tiene `keep_custom_normals` (default `False`) y `BEVEL`
tiene `harden_normals`. Si has invertido esfuerzo en custom normals, cualquier modificador que cambie
la topología por encima puede invalidarlas.

## 7. UVs

Un UV map es un atributo de dominio `CORNER` y tipo `FLOAT2`. Se crea por API de datos:

```python
uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap", do_init=True)
```

`UVLoopLayers.new(*, name='UVMap', do_init=True)`
([UVLoopLayers](https://docs.blender.org/api/current/bpy.types.UVLoopLayers.html)). Lectura y
escritura por `layer.uv[i].vector`; **`layer.data` está marcada Deprecated** en RNA, usa `uv`, `pin`,
`vertex_select`, `edge_select`
([MeshUVLoopLayer](https://docs.blender.org/api/current/bpy.types.MeshUVLoopLayer.html)).

`active` y `active_render` son **independientes**: puedes estar editando un UV map y renderizando otro.
Verifica los dos.

El unwrap sí exige operador. Secuencia mínima en Edit Mode con todo seleccionado:

```python
kwargs = dict(method="CONFORMAL", margin_method="SCALED", margin=0.001, correct_aspect=True)
if bpy.app.version >= (5, 0):
    kwargs["use_original_bounds"] = False      # no existe en 4.5
bpy.ops.uv.unwrap(**kwargs)
bpy.ops.uv.average_islands_scale(scale_uv=False, shear=False)
bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, rotate_method="ANY",
                        scale=False, margin_method="SCALED", margin=0.001,
                        shape_method="CONCAVE")
```

Notas verificadas:

- `method` ∈ `ANGLE_BASED`, `CONFORMAL`, `MINIMUM_STRETCH`. El default es `CONFORMAL` tanto en 4.5
  como en 5.2.
- `use_original_bounds` **no existe en 4.5**: filtra los kwargs por versión o `TypeError`.
- `pack_islands` tiene `scale=True` por defecto, lo que **deshace** la densidad uniforme que acabas de
  conseguir con `average_islands_scale`. Si te importa el texel density, pásalo a `False`.
- `unwrap` solo desenvuelve **caras seleccionadas**. Sin selección no hace nada y no avisa.
- Los seams son `MeshEdge.use_seam`. Para reconstruirlos desde UVs importadas:
  `bpy.ops.uv.seams_from_islands(mark_seams=True, mark_sharp=False)`.

Auditoría de UVs sin abrir el editor:

```python
def bkb_uv_audit(obj, uv_name="UVMap"):
    me = obj.data
    if uv_name not in me.uv_layers:
        return {"error": f"no existe el UV map {uv_name}"}
    me.calc_loop_triangles()
    uv = me.uv_layers[uv_name].uv
    area_uv = area_3d = 0.0
    out_of_bounds = 0
    for t in me.loop_triangles:
        a, b, c = (uv[i].vector for i in t.loops)
        area_uv += abs((b - a).cross(c - a)) * 0.5
        area_3d += t.area
        for v in (a, b, c):
            if not (0.0 <= v.x <= 1.0 and 0.0 <= v.y <= 1.0):
                out_of_bounds += 1
    return {"uv_area": area_uv, "mesh_area": area_3d,
            "texel_ratio": (area_uv / area_3d) if area_3d else None,
            "corners_out_of_0_1": out_of_bounds}
```

`uv_area` sensiblemente menor que 1.0 significa espacio de textura desperdiciado. `uv_area` mayor que
el número de tiles UDIM implica solape. La suma de áreas **no detecta** solape por sí sola: para eso
hace falta comparación por islas, y eso está en L3.

## 8. VERIFY: el bloque mínimo por tarea

`V-GEO` + `V-MOD` en toda tarea del pack, `V-PERF` si intervino `SUBSURF`, `MULTIRES`, `REMESH`,
`BOOLEAN` o `ARRAY` con `count` alto.

```python
before = bkb_counts(obj, evaluated=True)
# ... MUTATE ...
after = bkb_counts(obj, evaluated=True)

assert after["faces"] > 0, "el stack produjo geometría vacía"
assert bkb_health(obj)["degenerate_faces"] == 0
m = obj.modifiers.get("BKB_Bevel")
assert m is not None and m.type == "BEVEL"
assert list(obj.modifiers).index(m) == expected_index
assert m.show_viewport and m.show_render, "viewport y render divergen"
assert after["tris_render"] <= budget_tris
```

Y el reporte, siempre con el delta explícito: `faces 512 → 2048 (+1536)`. Un número absoluto sin delta
no es una verificación, es una anécdota.
