# AGENTS.md — Pack MOD: Modelado y topología

> Fichero de **routing**, no de contenido. El detalle está en `L1..L4`.

## Cuándo cargar este pack

La petición menciona: mesh, vértices/aristas/caras, topología, quads/tris/n-gons, `bmesh`,
`from_pydata`, normales, shade smooth/flat, auto smooth, custom split normals, sharp edges, creases,
seams, UV maps, unwrap, modificadores de mesh (Bevel, Solidify, Array, Mirror, Boolean, Subdivision
Surface, Multires, Remesh, Decimate, Weld, Triangulate, Shrinkwrap, Displace), booleanos, retopología,
voxel remesh, quadriflow, dyntopo, esculpido, limpieza de geometría, doubles, caras degeneradas.

## Cuándo NO cargarlo

| Señal | Pack correcto |
|---|---|
| Generación procedural con nodos, instancing, atributos por nodos, scatter | `20-geometry-nodes` |
| Materiales, texturas, bake, UV **para shading** (no para layout de islas) | `30-shading-render` |
| Skinning, vertex groups para deformar, shape keys animadas, cloth, softbody | `40-animation-rigging-physics` |
| Data-blocks, contexto, colecciones, transformaciones de objeto, `matrix_world` | `00-core` |
| Curves, Grease Pencil, Volumes, Point Cloud como tipo de dato | fuera de este pack |

Un modificador `NODES` (Geometry Nodes) que aparece en el stack se gestiona en `20-geometry-nodes`;
aquí solo importa su **posición en el stack** y su coste.

## Modelo mental en cinco líneas

1. Un `Mesh` son cuatro dominios paralelos: `POINT` (vertices), `EDGE` (edges), `FACE` (polygons) y
   `CORNER` (loops). Todo lo demás son **atributos** sobre uno de esos dominios.
2. Las normales, la nitidez y las UVs no son "ajustes": son atributos (`sharp_edge`, `sharp_face`,
   `UVMap`) o cachés derivadas readonly (`vertex_normals`, `corner_normals`).
3. Los modificadores **no tocan el mesh**: producen un mesh evaluado. Lo que verificas tiene que ser
   el evaluado, no `obj.data`.
4. `bmesh` es la única vía razonable para topología no trivial. El ciclo
   `from_mesh` → mutar → `to_mesh` → `free` no es opcional.
5. Desde 4.1 no existe "Auto Smooth" como propiedad: es el atributo `sharp_edge` más, opcionalmente,
   un modificador de node group.

## Routing interno

| Si la tarea… | Lee |
|---|---|
| necesita entender la estructura de datos, dominios, atributos, normales o el ciclo de `bmesh` | `L1-fundamentos.md` |
| es construir geometría, añadir/ordenar modificadores, limpiar una malla, biselar, hacer un boolean, desenvolver UVs | `L2-operativo.md` |
| falla el boolean, las normales quedan raras, el orden del stack da resultados inesperados, hay que preservar atributos en un remesh, precisión numérica | `L3-avanzado.md` |
| tiene volumen (muchos objetos, muchos vértices), es headless, es exportación/intercambio o hay presupuesto de rendimiento | `L4-produccion.md` |
| falló algo y no sabes por qué | `pitfalls.md` |

## Reglas duras del dominio

1. **Verifica sobre el mesh evaluado.** `len(obj.data.polygons)` no refleja ningún modificador.
   Usa `obj.evaluated_get(depsgraph).to_mesh()` y libera con `to_mesh_clear()`.
2. **`bmesh` obtenido con `from_edit_mesh` no se libera con `free()`.** Es propiedad de Blender
   (`bm.is_wrapped == True`). Libera solo los que creaste con `bmesh.new()`.
3. **Boolean antes de Bevel, Triangulate al final.** Cualquier otro orden produce artefactos o coste
   inútil. Ver `data/mesh-modifiers.yaml` → `stack_orders`.
4. **`solver` de Boolean cambia de identificador entre 4.5 (`FAST`) y 5.x (`FLOAT`).** Ramifica por
   `bpy.app.version` o el `TypeError` es garantizado.
5. **No escribas `auto_smooth_angle` ni llames a `calc_normals_split`.** Eliminados en 4.1.
6. **Escala no uniforme del objeto rompe Bevel, Solidify y Shrinkwrap.** Comprueba `obj.scale` antes
   de añadirlos y decide si aplicar la escala (destructivo, exige snapshot).
7. **Aplicar un modificador es destructivo.** `INV-06`: snapshot o duplicado del data-block antes.

## Recetas disponibles

| ID | Produce | Coste |
|---|---|---|
| `RCP-MOD-001` | Mesh construido desde listas con `from_pydata`, validado y con normales coherentes | low |
| `RCP-MOD-002` | Informe de salud topológica (non-manifold, doubles, degeneradas, invertidas, escala) | low |
| `RCP-MOD-003` | Stack de hard surface idempotente (Mirror → Boolean → Bevel → Weld) en orden verificado | medium |
| `RCP-MOD-004` | Boolean con validación previa de manifold y fallback de solver por versión | medium |
| `RCP-MOD-005` | Nitidez por ángulo sin `auto_smooth`, con las dos ramas (atributo vs modificador) | low |
| `RCP-MOD-006` | UV map creado, desenvuelto y auditado (escala de texel y solape de islas) | medium |
| `RCP-MOD-007` | Limpieza de mesh con `bmesh` (doubles, loose, degeneradas) con conteos antes/después | low |
| `RCP-MOD-008` | Retopología por voxel remesh con presupuesto declarado e inventario de capas perdidas | high |

Los ficheros están en `recipes/rcp-mod-<nnn>-<slug>.md`. Las reglas atómicas, en
`rules/bkb-mod-<nivel>-<nnn>-<slug>.md`: 5 de nivel L1, 7 de L2, 3 de L3 y 2 de L4.

## Datos consultables

| Fichero | Contenido |
|---|---|
| `data/mesh-modifiers.yaml` | Propiedades y enums literales de 14 modificadores de mesh, órdenes de stack y antipatrones |
| `data/bmesh-ops.yaml` | Firmas literales de `bmesh.ops` usadas, divergencias de enum frente a los modificadores, ciclo de vida |
| `data/mesh-data-model.yaml` | Dominios y tipos de atributo, atributos con nombre reservado, métodos de `Mesh`, rupturas de versión |
| `data/operators-context.yaml` | Operadores de modelado con modo requerido, firma y alternativa por API de datos |

## Verificación obligatoria de este dominio

De `governance/04-verificacion.md`: **V-GEO** y **V-MOD** en toda tarea de este pack. Además
**V-PERF** cuando intervenga Subdivision Surface, Multires, Remesh, Boolean o Array con `count` alto.

Mínimo por tarea:

- `counts(obj)` antes y después, con delta declarado en el PLAN.
- Ninguna cara con `area < 1e-8`.
- Ninguna arista con `len(e.link_faces) != 2` si la tarea exige variedad cerrada.
- El modificador existe, es del `type` esperado y está en el índice esperado del stack.

## Dependencias con otros packs

- **Antes:** `00-core` siempre (data-blocks, contexto, `temp_override`, transformaciones).
- **Después:** `30-shading-render` si el resultado se va a texturizar (las UVs de aquí son su entrada);
  `40-animation-rigging-physics` si el mesh se va a deformar (la topología de aquí decide si el
  skinning funciona).
- **En paralelo:** `20-geometry-nodes` cuando la solución procedural sea mejor que la topológica; el
  PLAN debe declarar cuál de los dos manda.
