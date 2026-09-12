---
id: BKB-GEO-L1
title: Fundamentos de Geometry Nodes para agentes
pack: GEO
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
---

# L1 · Fundamentos de Geometry Nodes

Objetivo de este nivel: que no te equivoques de categoría. Aquí está el modelo de datos, el
vocabulario y los cinco errores que invalidan un árbol entero. Los procedimientos están en
`L2-operativo.md`.

Versión de referencia: **Blender 5.2 LTS** (es la que sirve
[docs.blender.org/api/current](https://docs.blender.org/api/current/)), con **4.5 LTS** como suelo de
compatibilidad. Cuando las dos ramas difieren, esta página lo dice.

---

## 1. Qué es un árbol de Geometry Nodes

Un `GeometryNodeTree` es un **data-block** de `bpy.data.node_groups`, independiente de cualquier
objeto. Por sí solo no hace nada: para que afecte a un objeto hay que asignarlo a un modifier de
tipo `NODES`
([Geometry Nodes modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/geometry_nodes.html)).
De ahí salen tres consecuencias prácticas:

1. Un árbol sin modifier que lo referencie tiene `users == 0` y desaparece al guardar y reabrir.
2. El mismo árbol puede estar asignado a muchos objetos: editarlo afecta a todos.
3. El resultado del árbol vive solo en la **geometría evaluada** del objeto. El `obj.data` original
   no cambia nunca. Verificar sobre `obj.data` es el antipatrón más común del dominio.

```python
import bpy
tree = bpy.data.node_groups.new("GN_Demo", type='GeometryNodeTree')   # crea el árbol vacío
mod = bpy.data.objects["Suelo"].modifiers.new("GeometryNodes", 'NODES')
mod.node_group = tree                                                 # sin esto no pasa nada
```

Los cuatro tipos válidos de `bpy.data.node_groups.new` son `GeometryNodeTree`, `CompositorNodeTree`,
`ShaderNodeTree` y `TextureNodeTree`
([BlendDataNodeTrees](https://docs.blender.org/api/current/bpy.types.BlendDataNodeTrees.html)); el
tipo de modifier es `NODES`
([object_modifier_type_items](https://docs.blender.org/api/current/bpy_types_enum_items/object_modifier_type_items.html)).

## 2. Geometry es un conjunto de componentes

Lo que viaja por un socket de geometría no es "una malla": es un contenedor que puede llevar varios
componentes a la vez, y cada nodo actúa solo sobre los que entiende. Los tipos de componente son
`MESH`, `POINTCLOUD`, `CURVE`, `INSTANCES`, `GREASEPENCIL` y `VOLUME`
([geometry_component_type_items](https://docs.blender.org/api/current/bpy_types_enum_items/geometry_component_type_items.html)).

Implicaciones que se olvidan:

- `Join Geometry` no fusiona nada: apila componentes. Unir dos mallas deja una geometría con un
  componente de malla que contiene ambas; unir malla y curva deja **dos** componentes.
- Un nodo de malla (`Extrude Mesh`, `Subdivide Mesh`) ignora silenciosamente los componentes de
  curva o de instancias. No falla: no hace nada visible.
- Las instancias son un componente propio. Mientras la geometría sea instancias, los nodos de malla
  no la ven; por eso `Set Position` tras `Instance on Points` no mueve los vértices de las
  instancias, sino los puntos que las sostienen.
- Para separar o inspeccionar componentes: `Separate Components`, `Domain Size`
  (`GeometryNodeAttributeDomainSize`, con propiedad `component`) y, en 5.x,
  `GeometryNodeGetGeometryComponent`.

## 3. Dominios

Dentro de un componente, los datos se almacenan por **dominio**: `POINT`, `EDGE`, `FACE`, `CORNER`,
`CURVE`, `INSTANCE`, `LAYER`
([attribute_domain_items](https://docs.blender.org/api/current/bpy_types_enum_items/attribute_domain_items.html)).
Varios nodos usan una variante sin esquinas (`attribute_domain_without_corner_items`), por ejemplo
`Separate Geometry` y `Delete Geometry`.

Detalles literales que importan:

- El identificador es `CORNER`, aunque la interfaz lo llame *Face Corner*.
- El dominio de spline se identifica como `CURVE`; el de capas de Grease Pencil, `LAYER`.
- `INSTANCE` es un dominio: una instancia puede llevar atributos propios sin realizarla.

## 4. Fields frente a valores únicos

Un **field** no es un valor: es una función que se evalúa una vez por elemento del dominio de
destino. `Position` no devuelve una coordenada, devuelve "la posición de cada punto". Un valor único
(un float escrito a mano, un `Value`, un parámetro del modifier) es el mismo para todos los
elementos ([Fields](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/fields.html)).

Quién decide el dominio de evaluación es el **socket que consume** el field, no el nodo que lo
produce. Eso explica los dos comportamientos que más desconciertan:

- Si conectas un field de puntos a un socket que evalúa en caras, Blender **adapta** el valor. En
  datos numéricos promedia; en booleanos aplica una regla lógica (de punto a cara exige que todos
  los puntos cumplan; de cara a punto basta con que alguno lo haga). Una selección booleana
  "reutilizada" en otro dominio selecciona un conjunto distinto sin avisar.
- Entre componentes distintos no hay adaptación implícita. Para cruzar de una geometría a otra hay
  que muestrear: `Sample Index`, `Sample Nearest`, `Sample Nearest Surface`, `Raycast` o, en 5.2,
  `Transfer Attributes`.

Regla operativa: **declara el dominio**. Fija el `domain` del nodo consumidor, o congela el field
con `Capture Attribute` en su dominio de origen antes de cambiar de contexto.

## 5. Atributos

Un atributo es un dato almacenado por elemento de un dominio. Hay tres familias:

1. **Integrados** (`position`, `radius`, `id`, `material_index`, `sharp_edge`, `sharp_face`,
   `resolution`, `cyclic`, `handle_left`, `handle_right`). Tienen nodo dedicado de lectura y, casi
   siempre, de escritura; úsalo en vez de `Store Named Attribute`
   ([attributes reference](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attributes_reference.html)).
2. **Named attributes**: los que tú creas con `Store Named Attribute` y lees con `Named Attribute`
   (que además expone un socket `Exists`, útil para ramificar).
3. **Anónimos**: los que genera el sistema para pasar datos entre nodos (salidas de
   `Capture Attribute`, items de zonas). Solo son válidos sobre la geometría en la que nacieron y
   las zonas de simulación **no** los propagan a menos que los guardes en el estado.

El enum de tipos es `attribute_type_items`: `FLOAT`, `INT`, `BOOLEAN`, `FLOAT_VECTOR`,
`FLOAT_COLOR`, `QUATERNION`, `FLOAT4X4`, `STRING`, `INT8`, `INT16_2D`, `INT32_2D`, `FLOAT2`,
`FLOAT4`, `BYTE_COLOR`. No existen `VECTOR`, `COLOR` ni `BOOL` en este enum —pertenecen al enum de
sockets, que es otro— y los atributos de cadena **no están soportados** en Geometry Nodes.

Colisiones de nombres, que son una fuente constante de daño silencioso:

- Un vertex group y un atributo del mismo nombre son la misma entidad: escribir el atributo modifica
  el grupo. Si además le cambias el tipo a algo distinto de `Float`, deja de funcionar como vertex
  group.
- Dos datos distintos con el mismo nombre (un vertex group y un UV map, por ejemplo) hacen que solo
  uno quede accesible.
- Hay nombres reservados por otros subsistemas: `rest_position`, `crease_edge`, `crease_vert`,
  `custom_normal`, `velocity`, `sculpt_mask`, `sculpt_face_set`, `uv_seam`,
  `surface_uv_coordinate`, `bevel_weight_vert`, `bevel_weight_edge`, `freestyle_edge`,
  `freestyle_face`.

Convención de este pack: prefijo `gn_` para todo atributo propio (`BKB-GEO-L2-007`). El catálogo
completo está en `data/builtin-attributes.yaml`.

## 6. Instancias frente a geometría real

`Instance on Points` produce referencias, no copias: mil instancias de un árbol ocupan la memoria de
un árbol. `Realize Instances` las convierte en geometría real y la memoria pasa a ser
instancias × complejidad
([Realize Instances](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/realize_instances.html)).

Lo que **no** necesita realizar: transformar instancias (`Rotate`/`Scale`/`Translate Instances`),
asignar material (hazlo sobre la geometría antes de instanciar), contar elementos (`Domain Size`),
renderizar. Lo que sí lo necesita: booleanos de malla, `Merge by Distance`, extrusión y en general
cualquier operación topológica sobre el resultado combinado.

Umbrales de `GOV-005` traducidos a este dominio (ver `data/cost-thresholds.yaml`): aviso a 100 000
instancias y bloqueo a 1 000 000; aviso a 1 M de vértices evaluados y bloqueo a 10 M.

## 7. El árbol desde Python

Tres colecciones y una interfaz:

| Qué | Dónde | Nota |
|---|---|---|
| Nodos | `tree.nodes.new(type=<bl_idname>)` | el argumento es el `bl_idname`, no `node.type` ([Nodes](https://docs.blender.org/api/current/bpy.types.Nodes.html)) |
| Links | `tree.links.new(salida, entrada)` | primero el socket de salida ([NodeLinks](https://docs.blender.org/api/current/bpy.types.NodeLinks.html)) |
| Sockets del grupo | `tree.interface.new_socket(...)` | sustituye a `tree.inputs`/`outputs`, eliminados en 4.0 |
| Parámetros del usuario | `modifier` por `identifier` | ver §8 |

Sobre los `bl_idname`: son el punto donde más se inventa. No siguen un patrón único —los nodos de
matemáticas son `ShaderNode*`, los de campo `FunctionNode*`, y hay excepciones como
`GeometryNodeTransform` (no `...TransformGeometry`) o `GeometryNodeRemoveAttribute` (para el nodo
llamado *Remove Named Attribute*)—. Consulta `data/nodes-catalog.yaml`, que incluye el registro
completo de 4.5 y 5.2, los renombrados y una lista de nombres inventados frecuentes. La regla es
`BKB-GEO-L1-001`: comprobar la existencia antes de crear.

Sobre los sockets: `node.inputs` es una colección **indexada** y el nombre no es único.
`ShaderNodeMath` tiene tres sockets `Value`, así que `node.inputs["Value"]` devuelve el primero y
cualquier enlace al segundo operando se pierde. En esos nodos, índice. En el resto, nombre con fallo
explícito si no existe.

## 8. Interface y parámetros del modifier

Desde 4.0 los sockets del grupo se declaran en `tree.interface`
([notas de 4.0](https://developer.blender.org/docs/release_notes/4.0/python_api/)):

```python
sock = tree.interface.new_socket("Density", in_out='INPUT', socket_type='NodeSocketFloat')
sock.default_value, sock.min_value, sock.max_value = 10.0, 0.0, 1000.0
identifier = sock.identifier      # 'Socket_2' — clave real, de solo lectura
```

`socket_type` admite **solo tipos base**: `NodeSocketFloat` sí, `NodeSocketFloatFactor` no (el
subtipo se fija luego con `sock.subtype`). `default_value`, `min_value` y `max_value` existen solo en
los subtipos numéricos de `NodeTreeInterfaceSocket`.

El modifier guarda los valores indexados por ese `identifier` opaco, no por el nombre visible. Y el
API de escritura **cambió en 5.2**
([notas de 5.2](https://developer.blender.org/docs/release_notes/5.2/python_api/)):

| Hasta 5.1 | Desde 5.2 |
|---|---|
| `mod["Socket_2"] = 5.0` | `mod.properties.inputs["Socket_2"].value = 5.0` |
| `mod["Socket_2_use_attribute"] = True` | `mod.properties.inputs["Socket_2"].type = "ATTRIBUTE"` |
| `mod["Socket_2_attribute_name"] = "x"` | `mod.properties.inputs["Socket_2"].attribute_name = "x"` |

Ramifica con `bpy.app.version >= (5, 2, 0)` y `hasattr(mod, "properties")` (`BKB-GEO-L2-006`). Que el
estilo antiguo siga funcionando en 5.2 como alias **no está verificado**: no dependas de ello.

## 9. Los cinco errores que lo rompen todo

1. **`bl_idname` inventado.** `nodes.new` lanza excepción y deja el árbol a medio montar. Verifica
   contra el registro antes de crear (`BKB-GEO-L1-001`).
2. **`links.new` con los argumentos invertidos.** El link se descarta o queda al revés y el síntoma
   aparece después, como un `Group Output` vacío (`BKB-GEO-L2-004`).
3. **Escribir parámetros por nombre visible.** `mod["Density"] = 5` crea una custom property inerte:
   el socket se queda en su default y no hay error (`BKB-GEO-L2-006`).
4. **Verificar sobre `obj.data`.** El efecto del árbol vive en el objeto evaluado
   (`obj.evaluated_get(depsgraph)`); el dato original nunca cambia.
5. **Ignorar el dominio de un field.** Una selección booleana reutilizada en otro dominio cambia de
   significado silenciosamente (`BKB-GEO-L2-008`).

## 10. Vocabulario mínimo

| Español | Identificador literal | Observación |
|---|---|---|
| árbol de nodos de geometría | `GeometryNodeTree` | data-block en `bpy.data.node_groups` |
| grupo de nodos anidado | `GeometryNodeGroup` | nodo que referencia otro árbol |
| entrada/salida del grupo | `NodeGroupInput` / `NodeGroupOutput` | sin prefijo `GeometryNode` |
| interfaz del grupo | `tree.interface` | sustituye a `inputs`/`outputs` desde 4.0 |
| campo | *field* | función evaluada por elemento |
| dominio | `POINT`/`EDGE`/`FACE`/`CORNER`/`CURVE`/`INSTANCE`/`LAYER` | `CORNER`, no `FACE_CORNER` |
| atributo con nombre | *named attribute* | `Store Named Attribute` / `Named Attribute` |
| atributo anónimo | *anonymous attribute* | no cruza a geometría no relacionada |
| realizar instancias | `Realize Instances` | costoso; solo cuando haga falta |
| zona | *zone* | par de nodos emparejados con `pair_with_output` |
| hornear | *bake* | `mod.bakes`, `NodesModifierBake` |
| modificador de nodos | `NODES` | `obj.modifiers.new(name, 'NODES')` |

Nunca traduzcas estos identificadores al escribir código ni al citar un nodo: el nombre literal es
parte del dato.

## 11. Qué leer después

- Construir árboles, exponer parámetros, escribir atributos: `L2-operativo.md`.
- Zonas, determinismo, instancias a escala, interacción con el stack y materiales: `L3-avanzado.md`.
- Headless, bake, pipeline, rendimiento: `L4-produccion.md`.
- Un síntoma concreto sin causa clara: `pitfalls.md`.
