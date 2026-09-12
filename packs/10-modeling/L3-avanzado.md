---
id: BKB-MOD-L3
title: Casos difíciles, retopología y preservación de datos
pack: MOD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
verification: [V-GEO, V-MOD, V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html
  - https://docs.blender.org/manual/en/latest/sculpt_paint/sculpting/tool_settings/dyntopo.html
  - https://docs.blender.org/api/current/bpy.types.Sculpt.html
  - https://docs.blender.org/api/current/bpy.types.MultiresModifier.html
  - https://docs.blender.org/api/current/bpy.types.RemeshModifier.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.ops.sculpt.html
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/booleans.html
---

# L3 · Avanzado

## 1. Diagnóstico de booleanos que fallan

Un boolean tiene cuatro modos de fallo distintos y confundirlos hace perder mucho tiempo.

**(a) No hace nada.** El conteo evaluado no cambia. Causas, en orden de frecuencia:
`mod.object is None`; los objetos no se intersecan realmente (comprueba solape de bounding box en
espacio mundo); `operand_type == 'COLLECTION'` con la colección vacía; el modificador está desactivado
(`show_viewport` False) o por debajo de otro que ya consumió la geometría.

```python
def bkb_bbox_overlap(a, b):
    import mathutils
    pa = [a.matrix_world @ mathutils.Vector(c) for c in a.bound_box]
    pb = [b.matrix_world @ mathutils.Vector(c) for c in b.bound_box]
    for i in range(3):
        if max(p[i] for p in pa) < min(p[i] for p in pb): return False
        if max(p[i] for p in pb) < min(p[i] for p in pa): return False
    return True
```

**(b) Artefactos: caras finas, agujeros, geometría interior.** Causa habitual: coplanaridad exacta
entre superficies de los dos operandos. El solver tiene que decidir de qué lado cae una cara con
producto escalar cero. Remedio: desplazar el operando una cantidad no significativa para el resultado
pero mayor que la tolerancia (del orden de `1e-4` en unidades de escena), o usar `double_threshold`
(default `1e-06`) con criterio.

**(c) `MANIFOLD` no funciona en absoluto.** No es un bug: el manual dice que ese solver no trabaja
sobre mallas no-manifold ([booleans](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/booleans.html)).
Verifica el operando **y** el objeto base con `e.is_manifold` antes de seleccionarlo.

**(d) Coste insostenible.** `EXACT` es exacto y caro; escala mal con caras casi coplanares y con
n-gons grandes. Estrategia: triangular temporalmente el operando (no el objeto base), reducir su
densidad, y no meter `SUBSURF` por encima del boolean.

Matriz de decisión de solver, sabiendo que el identificador rápido es `FAST` en 4.5 y `FLOAT` en 5.x:

| Situación | Solver | Motivo |
|---|---|---|
| Ambos operandos manifold cerrados, se busca velocidad | `MANIFOLD` | el más rápido cuando la precondición se cumple |
| Caso general, geometría dudosa | `EXACT` | default; tolera no-manifold con artefactos |
| Mallas grandes donde `EXACT` no termina y basta aproximar | `FAST` / `FLOAT` | rápido, resultado no garantizado |

## 2. Precisión numérica y escala

Tres fuentes de problemas, todas silenciosas:

**Escala no uniforme del objeto.** Bevel, Solidify y Shrinkwrap operan en espacio local. Con
`obj.scale == (1, 1, 3)` un bisel de anchura constante sale con anchuras distintas según la
orientación de la arista. No hay excepción ni aviso.

```python
def bkb_scale_uniform(obj, tol=1e-4):
    sx, sy, sz = obj.scale
    return abs(sx - sy) < tol and abs(sy - sz) < tol and abs(sx) > tol
```

Si no es uniforme: o se aplica la escala (destructivo, `INV-06` exige snapshot) o se compensa el
parámetro, o se rechaza la tarea explicando por qué. Nunca continuar en silencio.

**Escena en escala equivocada.** `scene.unit_settings.scale_length` y el tamaño real de los objetos
determinan si `1e-4` es una tolerancia razonable o absurda. Un `merge_threshold` de `0.001` en un
objeto de 0.01 m de lado fusiona el objeto entero. Regla operativa: **expresa las tolerancias como
fracción de la diagonal del bounding box**, no como constantes.

```python
def bkb_bbox_diag(obj):
    import mathutils
    pts = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    lo = mathutils.Vector((min(p[i] for p in pts) for i in range(3)))
    hi = mathutils.Vector((max(p[i] for p in pts) for i in range(3)))
    return (hi - lo).length

def bkb_tol(obj, frac=1e-4):
    return max(bkb_bbox_diag(obj) * frac, 1e-6)
```

**Lejanía del origen.** Geometría a decenas de miles de unidades del origen pierde precisión en
`float`. Síntoma: jitter en el viewport y booleanos inestables. Remedio: trabajar cerca del origen y
mover el objeto después.

## 3. Retopología: cuándo cada herramienta

El manual establece la restricción dura: "Remeshing only works on the original mesh data – it ignores
modifiers, shape keys and so on. Remeshing is not possible on objects with a Multiresolution Modifier"
([retopology](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html)).

| Herramienta | Salida | Preserva atributos | Coste | Usar cuando |
|---|---|---|---|---|
| `REMESH` modificador, `mode='VOXEL'` | tris/quads uniformes | no (es un modificador: el original sigue intacto) | alto | necesitas topología uniforme no destructiva |
| `bpy.ops.object.voxel_remesh()` | tris uniformes | **no: "All data layers will be lost"** | alto | esculpido, malla intermedia |
| `bpy.ops.object.quadriflow_remesh(...)` | quads | solo con `preserve_attributes=True` | bloqueante | necesitas quads de verdad para deformar |
| dyntopo | tris de densidad variable | no | medio | esculpido exploratorio, cambios de topología grandes |
| `MULTIRES` + `multires_subdivide` | subdivisión con niveles | sí (la base se mantiene) | alto | esculpido de detalle sobre topología ya buena |
| `DECIMATE` `COLLAPSE` | tris | vertex groups sí, edge flow no | bajo | ajustar presupuesto de polígonos, **no** retopologizar |

Puntos que se olvidan:

- **Multires y Remesh son incompatibles.** Comprueba
  `any(m.type == "MULTIRES" for m in obj.modifiers)` antes de intentar cualquier remesh.
- **Los niveles de Multires no se añaden por API de datos.** `MultiresModifier.total_levels` es
  readonly; hay que usar `bpy.ops.object.multires_subdivide(modifier=name, mode='CATMULL_CLARK')`.
  El enum de `mode` es `CATMULL_CLARK`, `SIMPLE`, `LINEAR`.
- **`quadriflow_remesh` tiene `seed`.** Fíjalo (`INV-08`) o dos ejecuciones dan mallas distintas. Su
  `mode` decide qué objetivo manda: `target_faces`, `target_ratio` o `target_edge_length`.
- **El panel Remesh del Object Data no es el modificador.** `mesh.remesh_mode` ∈ `VOXEL`, `QUAD` con
  `remesh_voxel_size`, `remesh_voxel_adaptivity`, `use_remesh_fix_poles`,
  `use_remesh_preserve_volume`, `use_remesh_preserve_attributes`; es lo que lee
  `bpy.ops.object.voxel_remesh()`.

### Dyntopo por API de datos

Los ajustes viven en `scene.tool_settings.sculpt` ([Sculpt](https://docs.blender.org/api/current/bpy.types.Sculpt.html)):

```python
s = bpy.context.scene.tool_settings.sculpt
s.detail_type_method = "CONSTANT"     # RELATIVE | CONSTANT | BRUSH | MANUAL  (default RELATIVE)
s.constant_detail_resolution = 8.0    # default 3.0
s.detail_refine_method = "SUBDIVIDE_COLLAPSE"  # SUBDIVIDE | COLLAPSE | SUBDIVIDE_COLLAPSE (default)
# s.detail_size es en PÍXELES (0.5–40, default 12.0): depende del zoom, no es determinista
```

`detail_size` en píxeles significa que el resultado **depende del estado del viewport**. Para trabajo
programático usa `CONSTANT` con `constant_detail_resolution`, que es independiente de la vista. Con
`CONSTANT` o `MANUAL` hace falta `bpy.ops.sculpt.detail_flood_fill()` para aplicar el detalle a toda
la malla ([dyntopo](https://docs.blender.org/manual/en/latest/sculpt_paint/sculpting/tool_settings/dyntopo.html)).

## 4. Preservar datos a través de una operación destructiva

Todo remesh y buena parte de los aplicados pierden capas de datos. El patrón de rescate:

1. **Snapshot** del data-block: `me_backup = obj.data.copy()`. Un `Mesh` con `users == 0` se descarta
   al guardar salvo que le pongas `use_fake_user = True` (`INV-11`).
2. Operar sobre el mesh nuevo.
3. **Transferir** los datos que importan del backup al resultado. El camino soportado es el modificador
   `DATA_TRANSFER` (categoría edit) o `bpy.ops.object.data_transfer`. Es la única vía razonable para
   llevar UVs, vertex groups o custom normals de una topología a otra.
4. Verificar que la capa existe **y tiene contenido**, no solo que existe.

```python
def bkb_layers_report(me):
    return {
        "uv": [l.name for l in me.uv_layers],
        "color": [l.name for l in me.color_attributes],
        "attrs": [(a.name, a.domain, a.data_type) for a in me.attributes],
        "custom_normals": me.has_custom_normals,
    }
```

Comparar el reporte antes y después es la verificación honesta. Un `len(me.uv_layers) == 1` después de
un voxel remesh no significa que las UVs sean válidas: significa que hay un UV map, probablemente
inservible.

## 5. Detección real de solape de UVs

La suma de áreas no detecta solape. La comprobación correcta agrupa loops en islas por conectividad en
espacio UV y compara pares de triángulos. Versión practicable: rasterizar a una rejilla y contar
celdas con más de una isla.

```python
def bkb_uv_overlap_grid(obj, uv_name="UVMap", res=512):
    """Heurística: cuenta celdas de rejilla cubiertas por >1 cara. Aproximada por diseño."""
    me = obj.data
    me.calc_loop_triangles()
    uv = me.uv_layers[uv_name].uv
    seen = {}
    collisions = 0
    for t in me.loop_triangles:
        pts = [uv[i].vector for i in t.loops]
        xs = [int(p.x * res) for p in pts]
        ys = [int(p.y * res) for p in pts]
        for cx in range(min(xs), max(xs) + 1):
            for cy in range(min(ys), max(ys) + 1):
                key = (cx, cy)
                if key in seen and seen[key] != t.polygon_index:
                    collisions += 1
                seen[key] = t.polygon_index
    return {"grid_res": res, "colliding_cells": collisions}
```

Esto es una **heurística con falsos positivos** en los bordes de celda: caras adyacentes legítimas
comparten celdas. Sirve para detectar solape masivo (islas apiladas), no para certificar ausencia de
solape. Declararlo así en el reporte es obligatorio; presentarlo como prueba exacta es una violación de
`INV-13`.

Verificación complementaria y exacta: el área UV total. Si `uv_area > 1.0` y todas las UVs están dentro
de `[0,1]`, hay solape con certeza matemática. Es una condición suficiente, no necesaria.

## 6. Interacción entre modificadores: los casos que rompen

**`BOOLEAN` + `BEVEL`.** El bisel debe ir después. Si va antes, el solver recibe cadenas de caras casi
coplanares. Si va después, hay que limitar qué aristas biselar: `limit_method='ANGLE'` con el default
de 30° biselará las aristas nuevas del corte, lo cual normalmente es lo que quieres, pero también
cualquier arista del modelo original que pase el umbral. Alternativa controlada: `limit_method='WEIGHT'`
leyendo el atributo nombrado en `edge_weight`.

**`MIRROR` + `BOOLEAN`.** El Mirror debe ir antes para que el boolean vea el objeto completo. Con
`use_mirror_merge` activo (default) y `merge_threshold` demasiado grande, los vértices del plano de
simetría se fusionan y pueden crear caras degeneradas justo donde el boolean va a cortar.

**`ARRAY` + `WELD`.** `ARRAY` tiene su propio `use_merge_vertices` con `merge_threshold=0.01`. Si
además pones un `WELD` con `mode='ALL'`, sueldas geometría no conectada de copias distintas. Usa
`mode='CONNECTED'` cuando solo quieras cerrar costuras.

**`SUBSURF` + custom normals.** `SubsurfModifier.use_custom_normals` existe (default `False`) y
`MultiresModifier` también lo tiene. Sin activarlo, las custom normals se descartan al subdividir.

**`SHRINKWRAP` sin `target`.** No-op silencioso. Verifica siempre `mod.target is not None`.

**`DISPLACE` sin densidad.** No añade geometría. Un plano de 4 vértices con Displace no se mueve más
que sus 4 vértices. Necesita `SUBSURF` o un grid denso **por encima** en el stack.

**`show_on_cage` y `show_in_editmode`.** Cambian lo que ves en Edit Mode, no el resultado. Un agente
que "verifica visualmente" puede concluir mal por esto.

## 7. Coste: estimación antes de ejecutar

`GOV-005` fija los umbrales; aquí van las fórmulas para llegar a ellos **sin ejecutar nada**.

| Operación | Estimación de caras resultantes |
|---|---|
| `SUBSURF` nivel `n` sobre `F` quads | `F * 4**n` |
| `ARRAY` `count=c` | `F * c` |
| `MIRROR` con `k` ejes activos | `F * 2**k` |
| `REMESH` `VOXEL` sobre bbox `(x,y,z)` y `voxel_size=s` | orden de `(x*y*z)/s**3` celdas; caras del mismo orden |
| `DECIMATE` `COLLAPSE` `ratio=r` | `F * r` aproximadamente |
| `MULTIRES` nivel `n` | `F * 4**n` |

```python
def bkb_estimate_stack(obj):
    f = len(obj.data.polygons)
    for m in obj.modifiers:
        if not m.show_viewport:
            continue
        if m.type in {"SUBSURF", "MULTIRES"}:
            f *= 4 ** m.levels
        elif m.type == "ARRAY" and m.fit_type == "FIXED_COUNT":
            f *= m.count
        elif m.type == "MIRROR":
            f *= 2 ** sum(1 for a in m.use_axis if a)
        elif m.type == "DECIMATE" and m.decimate_type == "COLLAPSE":
            f = int(f * m.ratio)
    return f
```

Es una estimación de orden de magnitud, no una predicción. Su función es **abortar antes** de un
`SUBSURF` de nivel 6 sobre 200k caras, no predecir el número exacto. Declarar el límite en el PLAN y
compararlo contra esta estimación satisface `INV-14`.

Para `REMESH` y `voxel_remesh`, el criterio de `GOV-005` es relativo a la diagonal del bounding box:
`voxel_size` menor que `diag/200` es aviso y menor que `diag/1000` es bloqueo. Calcúlalo, no lo
adivines.

## 8. Determinismo

Fuentes de no determinismo en este dominio, y cómo neutralizarlas (`INV-08`):

- `bpy.ops.object.quadriflow_remesh(seed=...)` — fijar.
- `bmesh.ops.subdivide_edges(seed=..., fractal=...)` — fijar si usas `fractal`.
- `scene.tool_settings.sculpt.detail_size` en píxeles — depende del viewport; usar `CONSTANT`.
- `bpy.ops.uv.pack_islands(rotate=True, rotate_method='ANY')` — el resultado depende del orden de las
  islas; `rotate=False` da resultados reproducibles a costa de eficiencia.
- Iterar `bm.faces` tras mutaciones sin `index_update()` — el orden puede cambiar entre ejecuciones.
- `set` de Python para recoger geometría — el orden de iteración no está garantizado entre procesos;
  usa listas ordenadas por índice cuando el orden afecte al resultado.

## 9. Cuándo la respuesta correcta es Geometry Nodes

Un agente de modelado tiene que saber reconocer cuándo su propio dominio es la herramienta equivocada:

- Repetición paramétrica con variación → nodos, no `ARRAY` + edición manual.
- Distribución sobre superficie (scatter) → nodos, no duplicados.
- Selecciones por atributo que deben recalcularse al cambiar la malla base → nodos.
- Topología fija que se edita a mano una vez → mesh y modificadores, no nodos.

El PLAN debe declarar cuál de los dos manda, y no mezclar ambos sobre la misma parte de la geometría.
El detalle de la implementación es del pack `20-geometry-nodes`.
