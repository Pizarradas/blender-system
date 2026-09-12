---
id: BKB-MOD-L1
title: Fundamentos de mesh y topología
pack: MOD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
verification: [V-GEO, V-MOD]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/meshes/structure.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.MeshEdge.html
  - https://docs.blender.org/api/current/bpy.types.MeshPolygon.html
  - https://docs.blender.org/api/current/bpy.types.AttributeGroupMesh.html
  - https://docs.blender.org/api/current/bmesh.html
  - https://docs.blender.org/api/current/bmesh.types.html
  - https://developer.blender.org/docs/release_notes/4.1/python_api/
---

# L1 · Fundamentos

## 1. Un mesh son cuatro dominios paralelos

Un `Mesh` no es una lista de caras con coordenadas dentro. Son cuatro arrays independientes, y todo
dato adicional vive **sobre uno de esos cuatro dominios**:

| Dominio | Colección tipada | Longitud | Qué es un elemento |
|---|---|---|---|
| `POINT` | `mesh.vertices` | `len(mesh.vertices)` | una posición 3D |
| `EDGE` | `mesh.edges` | `len(mesh.edges)` | par de índices de vértice |
| `FACE` | `mesh.polygons` | `len(mesh.polygons)` | rango de loops (`loop_start`, `loop_total`) |
| `CORNER` | `mesh.loops` | `sum(p.loop_total for p in mesh.polygons)` | una esquina de una cara concreta |

El dominio `CORNER` (los *loops*, o *face corners*) es el que se olvida y el que causa la mayoría de
los errores: **las UVs y las normales partidas viven ahí**, no en los vértices. Un vértice compartido
por cuatro caras tiene cuatro loops distintos y puede tener cuatro coordenadas UV distintas. Eso es
exactamente lo que hace posible un seam.

`mesh.attributes` es la vista genérica sobre esos dominios
([AttributeGroupMesh](https://docs.blender.org/api/current/bpy.types.AttributeGroupMesh.html)):

```python
attr = mesh.attributes.new(name="BKB_weight", type="FLOAT", domain="POINT")
n = mesh.attributes.domain_size("CORNER")   # == len(mesh.loops)
```

Los dominios válidos en un mesh son `POINT`, `EDGE`, `FACE`, `CORNER`. El enum completo incluye
además `CURVE`, `INSTANCE` y `LAYER`, que no aplican a mallas
([attribute_domain_items](https://docs.blender.org/api/current/bpy_types_enum_items/attribute_domain_items.html)).
Los tipos son `FLOAT`, `INT`, `FLOAT_VECTOR`, `FLOAT_COLOR`, `BYTE_COLOR`, `STRING`, `BOOLEAN`,
`FLOAT2`, `INT8`, `INT16_2D`, `INT32_2D`, `QUATERNION`, `FLOAT4X4`
([attribute_type_items](https://docs.blender.org/api/current/bpy_types_enum_items/attribute_type_items.html)).
No hay más. Cualquier otro identificador es inventado.

## 2. Propiedades tipadas y atributos son la misma cosa vista de dos formas

Buena parte de lo que parece "una casilla" es un atributo con nombre reservado. La tabla completa está
en `data/mesh-data-model.yaml`; lo mínimo que hay que saber:

| Atributo | Dominio · Tipo | Acceso tipado equivalente |
|---|---|---|
| `position` | `POINT` · `FLOAT_VECTOR` | `mesh.vertices[i].co` |
| `sharp_edge` | `EDGE` · `BOOLEAN` | `mesh.edges[i].use_edge_sharp` |
| `sharp_face` | `FACE` · `BOOLEAN` | **inverso** de `mesh.polygons[i].use_smooth` |
| `crease_edge` | `EDGE` · `FLOAT` | `mesh.edge_creases_ensure()` lo crea |
| `crease_vert` | `POINT` · `FLOAT` | `mesh.vertex_creases_ensure()` lo crea |
| `material_index` | `FACE` · `INT` | `mesh.polygons[i].material_index` |

Dos consecuencias operativas:

- `sharp_face` y `use_smooth` tienen **polaridad opuesta**. `mesh.shade_smooth()` está documentado
  como "removing the `sharp_face` attribute", no como poner un flag a `True`
  ([Mesh](https://docs.blender.org/api/current/bpy.types.Mesh.html)).
- Los creases **no existen hasta que los creas**. `mesh.edge_creases_ensure()` devuelve el
  `FloatAttribute`; leer creases sin haberlo llamado da colección vacía, no ceros.

Los **seams** son la excepción: la referencia RNA de 5.2 no expone un nombre de atributo estable para
ellos. Usa `MeshEdge.use_seam` o `BMEdge.seam` y no inventes un nombre de atributo.

## 3. Normales: caché derivada, no dato editable

Desde 4.1 el modelo es este y solo este:

- `mesh.vertex_normals`, `mesh.polygon_normals` y `mesh.corner_normals` son **colecciones readonly**
  que Blender mantiene. `MeshLoop.normal` pasó a readonly
  ([4.1 Python API](https://developer.blender.org/docs/release_notes/4.1/python_api/)).
- `mesh.normals_domain` te dice qué dominio está usando Blender: `POINT`, `FACE` o `CORNER`. Lo elige
  él según haya custom normals y según la mezcla de caras/aristas sharp y smooth
  ([4.1 Modeling](https://developer.blender.org/docs/release_notes/4.1/modeling/)).
- El estado base de una malla en 4.1+ **equivale a Auto Smooth activado con 180°**. No hay una casilla
  de auto smooth que activar.
- `Mesh.use_auto_smooth`, `Mesh.auto_smooth_angle`, `calc_normals_split`, `create_normals_split` y
  `free_normals_split` **fueron eliminados**. Escribirlos lanza `AttributeError`.

Lo único que se escribe son las **custom split normals**, y solo por dos métodos:
`mesh.normals_split_custom_set(normals)` (una por loop) o
`mesh.normals_split_custom_set_from_vertices(normals)` (una por vértice; los vectores cero mantienen
la automática). `mesh.has_custom_normals` te dice si existen.

Para nitidez por ángulo hay cuatro vías reales, y la elección importa:

| Vía | Qué hace | Destructivo | Modo |
|---|---|---|---|
| `mesh.set_sharp_from_angle(angle=...)` | rellena `sharp_edge` desde datos | sí (sobrescribe) | Object |
| `bpy.ops.object.shade_smooth_by_angle(angle=...)` | rellena `sharp_edge` | sí | Object |
| `bpy.ops.mesh.set_sharpness_by_angle(angle=..., extend=...)` | rellena `sharp_edge` | sí | Edit |
| `bpy.ops.object.shade_auto_smooth(angle=...)` | **añade un modificador** node group | no | Object |

`shade_auto_smooth` es el único no destructivo: añade el asset "Smooth by Angle" de la biblioteca
Essentials ([manual](https://docs.blender.org/manual/en/latest/modeling/modifiers/normals/smooth_by_angle.html)).
Eso implica que **depende de que la biblioteca Essentials esté disponible**, y que el resultado es un
modificador en el stack que hay que contar y ordenar como cualquier otro.

## 4. `bmesh`: cuándo, y el ciclo que no es opcional

Criterio de decisión, en este orden:

1. **API de mesh directa** (`mesh.vertices`, `foreach_get/foreach_set`, `mesh.attributes`) cuando solo
   lees o escribes valores sin cambiar la topología. Es la más rápida y no necesita conversión.
2. **`bmesh`** cuando la operación es topológica: añadir/quitar geometría, recorrer adyacencias
   (`v.link_faces`, `e.link_faces`, `f.loops`), comprobar manifold, biselar o soldar por código.
3. **`bpy.ops`** solo cuando no hay equivalente y siempre con `temp_override` (`INV-02`).

Los dos ciclos, y no son intercambiables
([bmesh](https://docs.blender.org/api/current/bmesh.html)):

```python
import bmesh

# A) Object Mode — el BMesh es tuyo
bm = bmesh.new()
bm.from_mesh(obj.data)          # from_mesh(mesh, *, face_normals=True, vertex_normals=True, ...)
# ... mutar ...
bm.to_mesh(obj.data)
bm.free()                       # obligatorio: es tuyo
obj.data.update()

# B) Edit Mode — el BMesh es de Blender
bm = bmesh.from_edit_mesh(obj.data)
# ... mutar ...
bmesh.update_edit_mesh(obj.data, destructive=True)
# NO llamar bm.free(): bm.is_wrapped == True
```

`destructive=True` en `update_edit_mesh` es necesario cuando añadiste o quitaste geometría; con
`False` Blender asume que solo moviste cosas y puede dejar la teselación inconsistente.

Tras añadir o eliminar elementos, `bm.verts[i]` no funciona hasta llamar de nuevo a
`bm.verts.ensure_lookup_table()`. Es la causa número uno de `IndexError` en scripts de `bmesh`.

Para leer el resultado **con modificadores aplicados** sin destruir nada:

```python
dg = bpy.context.evaluated_depsgraph_get()
bm = bmesh.new()
bm.from_object(obj, dg)   # from_object(object, depsgraph, *, cage=False, ...)
# solo lectura
bm.free()
```

## 5. Los modificadores no modifican el mesh

Un modificador es una operación que se evalúa cada vez que el depsgraph lo pide; el `Mesh` original no
cambia ([manual](https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html)). De
ahí tres consecuencias que hay que interiorizar:

- **El stack se evalúa del índice 0 hacia abajo.** `obj.modifiers.new()` **siempre añade al final**.
  Para colocar en otra posición: `obj.modifiers.move(from_index, to_index)`.
- `show_viewport` y `show_render` son independientes. Un stack con `show_render = False` produce un
  render distinto del viewport sin ningún aviso.
- `mod.execution_time` existe, pero **solo está poblado en el objeto evaluado**, y la propia
  documentación advierte de que no es fiable si varios modificadores corren en paralelo.

La API de datos es completa para el stack: `obj.modifiers.new(name, type)`,
`obj.modifiers.remove(mod)`, `obj.modifiers.clear()`, `obj.modifiers.move(from_index, to_index)`,
`obj.modifiers.active`
([ObjectModifiers](https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html)). Solo
**aplicar** exige operador: `bpy.ops.object.modifier_apply(modifier=mod.name)`.

## 6. Quads, tris y n-gons: por qué importa aquí y no en el render

El manual lo dice sin ambigüedad: los triángulos son siempre planos y baratos; los quads "deforman
bien" y son los preferidos para animación y modelado por subdivisión
([structure](https://docs.blender.org/manual/en/latest/modeling/meshes/structure.html)). Traducido a
criterios que un agente puede aplicar:

- **Subdivision Surface espera quads.** Un tri produce un polo de valencia 3 y un n-gon produce un
  polo de valencia N tras el primer nivel. Visualmente: pinchazos y arrugas.
- **Deformación por armature espera quads con edge flow alineado al pliegue.** Tris en un codo dan
  colapso de volumen.
- **El render final no distingue**: internamente todo se tesela a `loop_triangles`. Por eso
  `mesh.calc_loop_triangles()` y `len(mesh.loop_triangles)` son la medida honesta del coste de render,
  y `len(mesh.polygons)` la medida del coste de edición.

Un n-gon no es un error por sí mismo. Es un error en una superficie que se va a subdividir o deformar.

## 7. Los cinco errores que lo rompen todo

1. **Verificar sobre `obj.data` cuando el efecto está en el evaluado.** Añades un Bevel, cuentas
   `len(obj.data.polygons)`, no cambió, concluyes que falló. El mesh original nunca cambia.
2. **Llamar a `bm.free()` sobre un BMesh de `from_edit_mesh`.** Corrompe la sesión de edición.
3. **Escribir un enum con el identificador del subsistema equivocado.** `bmesh.ops.triangulate` usa
   `quad_method='SHORT_EDGE'`; el modificador `TRIANGULATE` usa `'SHORTEST_DIAGONAL'`. Copiar de uno
   a otro es `TypeError`. Igual con `miter_outer`: `'SHARP'` en `bmesh.ops.bevel`, `'MITER_SHARP'` en
   `BevelModifier`.
4. **Asumir que existe `auto_smooth`.** Eliminado en 4.1. Todo tutorial anterior a esa versión miente.
5. **Ignorar `obj.scale`.** Bevel, Solidify y Shrinkwrap trabajan en espacio local; con escala no
   uniforme el grosor y el bisel salen deformados y no hay ningún mensaje de error.

## 8. Vocabulario mínimo, sin traducir

`vertex` / `edge` / `polygon` / `loop` / `face corner` · `loop_triangles` · `manifold` ·
`non-manifold` · `winding` · `pole` (vértice de valencia ≠ 4) · `edge flow` · `doubles` ·
`degenerate face` · `interior geometry` · `sharp edge` · `crease` · `seam` · `custom split normals` ·
`UV island` · `texel density` · `retopology` · `voxel remesh` · `dyntopo` · `multires`.
