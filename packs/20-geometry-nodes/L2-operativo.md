---
id: BKB-GEO-L2
title: Operativa habitual de Geometry Nodes por Python
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
---

# L2 · Operativo

El 80 % de las tareas del dominio: construir un árbol, enlazarlo, exponer parámetros, escribir
atributos, instanciar y verificar. Cada bloque termina en una comprobación sobre datos de la escena.
Si buscas el procedimiento completo con reversión, está en `recipes/`.

---

## 1. Andamiaje de un árbol

Un árbol nuevo está **vacío**: sin `Group Input`, sin `Group Output` y sin sockets. El operador de la
interfaz crea ese andamiaje, pero depende de contexto y del objeto activo, así que en scripts se
construye por datos (`INV-02`, `BKB-GEO-L1-002`).

```python
import bpy

def ensure_group(name):
    tree = bpy.data.node_groups.get(name)
    if tree is None:
        tree = bpy.data.node_groups.new(name, type='GeometryNodeTree')
    elif tree.bl_idname != 'GeometryNodeTree':
        raise TypeError(f"{name!r} es {tree.bl_idname}")
    return tree

def ensure_node(tree, idname, location=(0, 0), label=None):
    if not (hasattr(bpy.types, idname) or bpy.types.bl_rna_get_subclass_py(idname)):
        raise ValueError(f"{idname!r} no existe en Blender {bpy.app.version_string}")
    node = next((n for n in tree.nodes if n.bl_idname == idname and
                 (label is None or n.label == label)), None)
    if node is None:
        node = tree.nodes.new(idname)
        node.location = location
        if label:
            node.label = label
    return node

tree = ensure_group("GN_Demo")
n_in = ensure_node(tree, 'NodeGroupInput', (-500, 0))
n_out = ensure_node(tree, 'NodeGroupOutput', (500, 0))
n_out.is_active_output = True
```

La función `ensure_node` es idempotente por `bl_idname` + `label`. En árboles con varios nodos del
mismo tipo, usa el `label` como identidad estable: `node.name` puede cambiar a `...001` y no es
fiable como clave.

**Verificación.** Exactamente un `NodeGroupInput`, un `NodeGroupOutput` y un único
`is_active_output`:

```python
outs = [n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput']
assert sum(1 for n in outs if n.is_active_output) == 1
```

## 2. Sockets del grupo

```python
def ensure_socket(tree, name, in_out, socket_type, **props):
    for item in tree.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == in_out and item.name == name:
            sock = item
            break
    else:
        sock = tree.interface.new_socket(name, in_out=in_out, socket_type=socket_type)
    for k, v in props.items():
        setattr(sock, k, v)
    return sock

ensure_socket(tree, "Geometry", 'INPUT', 'NodeSocketGeometry')
ensure_socket(tree, "Geometry", 'OUTPUT', 'NodeSocketGeometry')
density = ensure_socket(tree, "Density", 'INPUT', 'NodeSocketFloat',
                        default_value=10.0, min_value=0.0, max_value=1000.0)
```

La firma es `new_socket(name, description="", in_out='INPUT', socket_type='DEFAULT', parent=None)`
([NodeTreeInterface](https://docs.blender.org/api/current/bpy.types.NodeTreeInterface.html)). Otros
miembros útiles: `new_panel(name, description="", default_closed=False)` para agrupar parámetros,
`remove(item, move_content_to_parent=True)`, `move(item, to_position)`, `clear()` y `items_tree`.

Propiedades del socket que conviene fijar de forma explícita
([NodeTreeInterfaceSocket](https://docs.blender.org/api/current/bpy.types.NodeTreeInterfaceSocket.html)):

| Propiedad | Para qué |
|---|---|
| `default_value`, `min_value`, `max_value`, `subtype` | solo en subtipos numéricos |
| `hide_in_modifier` | ocultar un socket técnico al usuario |
| `hide_value` | obligatorio si usas `default_input` distinto de `VALUE` |
| `default_input` | `VALUE`, `INDEX`, `ID_OR_INDEX`, `NORMAL`, `POSITION`, `INSTANCE_TRANSFORM`, `HANDLE_LEFT`, `HANDLE_RIGHT`, `SCENE_FRAME`, `UNIFORM_IMAGE_COORDINATES`, `SELF_OBJECT` |
| `default_attribute_name`, `attribute_domain` | valor por defecto tomado de un atributo |
| `structure_type` | por defecto `AUTO` |
| `is_inspect_output` | marcar una salida como la que inspecciona el spreadsheet |

`force_non_field` está **deprecada**: no la uses en código nuevo.

## 3. Enlazar

```python
def sock(node, name, side="inputs", occurrence=0):
    coll = node.inputs if side == "inputs" else node.outputs
    matches = [s for s in coll if s.name == name]
    if len(matches) <= occurrence:
        raise KeyError(f"{node.bl_idname}: falta {side[:-1]} {name!r}#{occurrence}; "
                       f"hay {[s.name for s in coll]}")
    return matches[occurrence]

tree.links.new(sock(n_in, "Geometry", "outputs"), sock(store, "Geometry"))
```

Tres reglas:

1. **Salida primero.** La firma documentada es
   `NodeLinks.new(input, output, verify_limits=True, handle_dynamic_sockets=False)`
   ([NodeLinks](https://docs.blender.org/api/current/bpy.types.NodeLinks.html)), pero el orden de uso
   real es `(socket_de_salida, socket_de_entrada)`.
2. **Homónimos por índice.** `ShaderNodeMath`, `ShaderNodeVectorMath` y `ShaderNodeMix` repiten
   nombres de socket; el segundo operando es `inputs[1]`.
3. **Multi-input: mismo socket, varios links.** `Join Geometry` acepta N links contra
   `inputs["Geometry"]`; no existe `Geometry_001`.

**Verificación.**

```python
assert all(l.is_valid for l in tree.links)
assert all(l.from_socket.is_output and not l.to_socket.is_output for l in tree.links)
assert n_out.inputs[0].is_linked
```

## 4. Propiedades de nodo antes de enlazar

Muchos nodos cambian sus sockets según una propiedad enum. Si enlazas antes de fijarla, el link se
descarta. Orden correcto: crear → configurar propiedades → enlazar.

| Nodo (`bl_idname`) | Propiedad | Valores verificados |
|---|---|---|
| `GeometryNodeStoreNamedAttribute` | `data_type`, `domain` | `attribute_type_items`, `attribute_domain_items` |
| `GeometryNodeInputNamedAttribute` | `data_type` | `attribute_type_items` |
| `GeometryNodeSampleIndex` | `data_type`, `domain`, `clamp` | + `clamp` booleano |
| `GeometryNodeSampleNearest` | `domain` | |
| `GeometryNodeRaycast` | `data_type`, `mapping` | `INTERPOLATED`, `NEAREST` |
| `GeometryNodeMeshToPoints` | `mode` | `VERTICES`, `EDGES`, `FACES`, `CORNERS` |
| `GeometryNodeDistributePointsOnFaces` | `distribute_method`, `use_legacy_normal` | `RANDOM`, `POISSON` |
| `GeometryNodeSeparateGeometry` | `domain` | `attribute_domain_without_corner_items` |
| `GeometryNodeCaptureAttribute` | `domain` + `capture_items` | sockets dinámicos |
| `GeometryNodeSwitch` | `input_type` | `node_socket_data_type_items` |
| `GeometryNodeIndexSwitch` | `data_type` + `index_switch_items` | sockets dinámicos |
| `GeometryNodeMenuSwitch` | `data_type` + `enum_definition`/`enum_items` | el valor se escribe como cadena |
| `GeometryNodeAttributeDomainSize` | `component` | `geometry_component_type_items` |

Los enums completos están en `data/enums-and-sockets.yaml`. Si un valor no aparece ahí,
introspecciona en lugar de adivinar:

```python
legal = {i.identifier for i in node.bl_rna.properties["domain"].enum_items}
assert node.domain in legal, (node.domain, sorted(legal))
```

## 5. Nodos con sockets dinámicos

`Capture Attribute`, `Index Switch`, `Menu Switch`, `Bake`, `Repeat Output` y `Simulation Output` no
tienen sockets fijos: dependen de una colección de items (`capture_items`, `index_switch_items`,
`enum_items`, `bake_items`, `repeat_items`, `state_items`). Consecuencias:

- No asumas cuántos items trae un nodo recién creado: lee `len(node.<items>)`.
- Los items de una zona se definen en el nodo de **salida**; el de entrada los refleja al emparejar.
- En `Menu Switch`, el valor expuesto al modifier se escribe como la **cadena** del nombre del item,
  no como índice.

## 6. Asignar el árbol a un modifier

```python
def ensure_nodes_modifier(obj, tree, name="GeometryNodes"):
    mod = next((m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree), None)
    if mod is None:
        mod = obj.modifiers.get(name)
        if mod is not None and mod.type != 'NODES':
            raise TypeError(f"{name!r} ya existe y es {mod.type}")
        mod = mod or obj.modifiers.new(name, 'NODES')
        mod.node_group = tree
    return mod
```

El modifier nace sin `node_group`; hasta asignarlo el objeto evalúa sin cambios. La comprobación
previa evita el clásico `GeometryNodes.001` en la segunda ejecución (`BKB-GEO-L2-005`).

Miembros útiles de `NodesModifier`
([API](https://docs.blender.org/api/current/bpy.types.NodesModifier.html)): `node_group`,
`properties`, `bakes`, `bake_target`, `bake_directory`, `node_warnings`, `panels`,
`show_group_selector`, `is_input_visible(identifier)`, `is_input_used(identifier)`.

## 7. Escribir parámetros del modifier

```python
NEW_API = bpy.app.version >= (5, 2, 0)

def ids_of(tree, in_out='INPUT'):
    return {i.name: i.identifier for i in tree.interface.items_tree
            if i.item_type == 'SOCKET' and i.in_out == in_out}

def set_value(mod, identifier, value):
    if NEW_API and hasattr(mod, "properties"):
        mod.properties.inputs[identifier].value = value
    else:
        mod[identifier] = value

def set_attribute(mod, identifier, attribute_name):
    if NEW_API and hasattr(mod, "properties"):
        p = mod.properties.inputs[identifier]
        p.type, p.attribute_name = "ATTRIBUTE", attribute_name
    else:
        mod[f"{identifier}_use_attribute"] = True
        mod[f"{identifier}_attribute_name"] = attribute_name
```

La clave es el `identifier` del socket de interface (`Socket_2`), nunca el nombre visible; y el API
cambió en 5.2 ([notas de 5.2](https://developer.blender.org/docs/release_notes/5.2/python_api/)).
Para salidas expuestas como atributo: `mod.properties.outputs[identifier].attribute_name = "..."`.

**Verificación.** Lee de vuelta por `identifier` y comprueba la consecuencia, no solo el valor:

```python
assert mod.is_input_visible(ids["Density"]) and mod.is_input_used(ids["Density"])
```

## 8. Escribir un named attribute

```python
store = ensure_node(tree, 'GeometryNodeStoreNamedAttribute', (100, 0))
store.data_type = 'FLOAT_VECTOR'        # 1. tipo
store.domain = 'POINT'                  # 2. dominio
store.inputs["Name"].default_value = "gn_offset"   # 3. nombre con prefijo propio
tree.links.new(sock(normal, "Normal", "outputs"), sock(store, "Value"))   # 4. link
```

`Store Named Attribute` tiene sockets `Geometry`, `Selection`, `Value`, `Name` y salida `Geometry`.
Cambiar `data_type` después de enlazar `Value` descarta el link y el atributo queda a ceros. El
nombre debe evitar built-ins, nombres reservados, vertex groups y UV maps existentes
(`BKB-GEO-L2-007`).

Para leer: `GeometryNodeInputNamedAttribute`, con sockets `Name` → `Attribute`, `Exists`. Usa
`Exists` para ramificar en lugar de suponer que el atributo está ahí. Para borrar:
`GeometryNodeRemoveAttribute` (sí, ese es el `bl_idname` del nodo *Remove Named Attribute*).

**Verificación** sobre el objeto evaluado:

```python
dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)
a = ev.data.attributes.get("gn_offset")
assert a and (a.data_type, a.domain) == ('FLOAT_VECTOR', 'POINT')
```

## 9. Selecciones

Casi todos los nodos de escritura tienen socket `Selection` booleano. Preferir `Selection` a
`Separate Geometry` cuando solo quieres limitar un efecto: no modifica la topología y no invalida
atributos.

- `Set Position`: `Geometry`, `Selection`, `Position`, `Offset`.
- `Instance on Points`: `Points`, `Selection`, `Instance`, `Pick Instances`, `Instance Index`,
  `Rotation`, `Scale`.
- `Separate Geometry`: entradas `Geometry`, `Selection`; salidas `Selection` e `Inverted` (no
  `Geometry`).
- `Delete Geometry`: `Geometry`, `Selection` → `Geometry`, con propiedades `domain` y `mode`.

Recuerda que el dominio de evaluación lo fija el socket consumidor: una selección booleana escrita
para puntos cambia de significado en un socket de caras (`BKB-GEO-L2-008`).

## 10. Distribuir e instanciar

```python
dist = ensure_node(tree, 'GeometryNodeDistributePointsOnFaces', (-300, 0))
dist.distribute_method = 'RANDOM'                 # 'POISSON' para separación mínima
dist.inputs["Seed"].default_value = 20260912      # Seed es SOCKET, no propiedad
dist.inputs["Density"].default_value = 8.0

iop = ensure_node(tree, 'GeometryNodeInstanceOnPoints', (0, 0))
tree.links.new(dist.outputs["Points"], iop.inputs["Points"])
tree.links.new(dist.outputs["Rotation"], iop.inputs["Rotation"])   # orienta a la normal
```

Sockets verificados de `Distribute Points on Faces`: entradas `Mesh`, `Selection`, `Distance Min`,
`Density Max`, `Density`, `Seed`; salidas `Points`, `Normal`, `Rotation`
([manual](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/point/distribute_points_on_faces.html)).
`Distance Min` solo actúa con `POISSON`. Para la orientación usa la salida `Rotation`, no `Normal`.

Para instanciar geometría de otro objeto: `GeometryNodeObjectInfo` con `As Instance = True`; en
`False` copia la malla y pierdes la ventaja de la instanciación.

**Verificación de coste antes de ejecutar** (`GOV-005`):

```python
area = sum(p.area for p in obj.data.polygons)
estimated = int(area * 8.0)
assert estimated < 1_000_000, f"{estimated} instancias: umbral de bloqueo"
```

## 11. Materiales desde el árbol

`Set Material` (`GeometryNodeSetMaterial`, sockets `Geometry`, `Material`, `Selection`) asigna un
material a la geometría que pasa por él; `Set Material Index` y `Material Index` trabajan con el
índice dentro de los slots del objeto, en dominio `FACE`.

Dos cosas que fallan a menudo:

- Asigna el material **antes** de instanciar, sobre la geometría fuente; realizar solo para poder
  asignar material es coste inútil (`BKB-GEO-L3-009`).
- El material que el árbol introduce aparece en los slots del objeto **evaluado**. Si verificas
  `obj.data.materials` puede estar vacío y el resultado ser correcto: comprueba sobre el evaluado
  (V-MAT).

## 12. Primitivas y conversiones

| Nodo | `bl_idname` | Sockets verificados |
|---|---|---|
| Grid | `GeometryNodeMeshGrid` | `Size X`, `Size Y`, `Vertices X`, `Vertices Y` → `Mesh`, `UV Map` |
| Cube | `GeometryNodeMeshCube` | `Size`, `Vertices X/Y/Z` → `Mesh`, `UV Map` |
| Ico Sphere | `GeometryNodeMeshIcoSphere` | `Radius`, `Subdivisions` → `Mesh`, `UV Map` |
| Mesh to Points | `GeometryNodeMeshToPoints` | `Mesh`, `Selection`, `Position`, `Radius` → `Points` |
| Points to Vertices | `GeometryNodePointsToVertices` | `Geometry`, `Selection` → `Geometry` |
| Curve to Mesh | `GeometryNodeCurveToMesh` | `Curve`, `Profile Curve`, `Scale`, `Fill Caps` → `Mesh` |
| Resample Curve | `GeometryNodeResampleCurve` | `Curve`, `Selection`, `Count`, `Length` → `Curve` |
| Transform Geometry | `GeometryNodeTransform` | `Geometry`, `Translation`, `Rotation`, `Scale`, `Transform` |

Ojo con los prefijos: las primitivas de malla son `GeometryNodeMesh*` (`GeometryNodeMeshGrid`, no
`GeometryNodeGrid`), y transformar es `GeometryNodeTransform`.

## 13. Muestrear entre geometrías

Cuando el dato tiene que cruzar de una geometría a otra:

| Nodo | Sockets verificados | Uso |
|---|---|---|
| `GeometryNodeSampleIndex` | `Geometry`, `Value`, `Index` → `Value` | leer el valor de un elemento concreto |
| `GeometryNodeSampleNearest` | `Geometry`, `Sample Position` → `Index` | encontrar el índice más cercano |
| `GeometryNodeRaycast` | `Target Geometry`, `Attribute`, `Source Position`, `Ray Direction`, `Ray Length` → `Is Hit`, `Hit Position`, `Hit Normal`, `Hit Distance`, `Attribute` | proyectar sobre una superficie |

Patrón habitual: `Sample Nearest` produce el índice y `Sample Index` lee el valor en ese índice; van
en pareja. En 5.2 existe `GeometryNodeTransferAttributes`, que no está en 4.5: si el árbol debe
abrirse en 4.5, quédate con la pareja `Sample Nearest` + `Sample Index`.

## 14. Verificación estándar del dominio

Toda operación de este pack termina con estas comprobaciones (`V-NODE`, `V-MOD`, `V-GEO`):

```python
import bpy

obj = bpy.data.objects["Suelo"]
mod = next(m for m in obj.modifiers if m.type == 'NODES')
obj.update_tag()
bpy.context.view_layer.update()          # los avisos se pueblan al evaluar

assert mod.node_group is not None
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
assert all(l.is_valid for l in mod.node_group.links)

dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)
me = ev.to_mesh()
try:
    result = {"verts": len(me.vertices), "faces": len(me.polygons)}
finally:
    ev.to_mesh_clear()                   # obligatorio: libera la malla temporal
assert result["verts"] > 0, result
```

Tres antipatrones a evitar: verificar sobre `obj.data`, verificar el valor que acabas de escribir en
lugar de su consecuencia, y olvidar `to_mesh_clear()` en un bucle (fuga de memoria por frame).

## 15. Recetas relacionadas

| ID | Produce |
|---|---|
| `RCP-GEO-001` | node group pass-through con modifier idempotente |
| `RCP-GEO-002` | scatter determinista con instancias |
| `RCP-GEO-003` | parámetros expuestos y escritos con rama 4.5 / 5.2 |
| `RCP-GEO-004` | named attribute escrito y verificado en el evaluado |
| `RCP-GEO-007` | diagnóstico de un árbol existente |
