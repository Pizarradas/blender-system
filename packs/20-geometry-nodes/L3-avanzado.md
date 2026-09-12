---
id: BKB-GEO-L3
title: Casos avanzados de Geometry Nodes: zonas, instancias, determinismo e interacciones
pack: GEO
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
---

# L3 · Avanzado

Aquí están los casos donde L2 no basta: zonas con estado, instanciación a escala, determinismo,
atributos anónimos, y la interacción del árbol con el resto del stack de modificadores y con los
materiales. Entra en este nivel cuando el resultado es correcto "a veces".

---

## 1. Zonas: repetición, simulación y por elemento

Una zona es un **par** de nodos. El nodo de entrada expone `paired_output` de solo lectura y el
método `pair_with_output(output_node)` que devuelve un booleano
([GeometryNodeRepeatInput](https://docs.blender.org/api/current/bpy.types.GeometryNodeRepeatInput.html),
[GeometryNodeSimulationInput](https://docs.blender.org/api/current/bpy.types.GeometryNodeSimulationInput.html)).
Asignar `paired_output` directamente falla.

| Zona | Entrada | Salida | Items |
|---|---|---|---|
| Repetición | `GeometryNodeRepeatInput` | `GeometryNodeRepeatOutput` | `repeat_items` |
| Simulación | `GeometryNodeSimulationInput` | `GeometryNodeSimulationOutput` | `state_items` |
| Por elemento | `GeometryNodeForeachGeometryElementInput` | `GeometryNodeForeachGeometryElementOutput` | — |

Ortografía literal del `bl_idname` de la última: `Foreach`, no `ForEach`.

```python
r_out = tree.nodes.new('GeometryNodeRepeatOutput')   # primero la salida
r_in = tree.nodes.new('GeometryNodeRepeatInput')
if not r_in.pair_with_output(r_out):
    raise RuntimeError("la zona no se pudo emparejar")
```

Reglas invariantes de las zonas:

1. Los items se declaran en el nodo de **salida**; el de entrada los refleja al emparejar.
2. **Ningún link puede salir del interior de la zona.** Todo dato que sobreviva a la zona tiene que
   ser un item.
3. El nodo de salida expone `active_index`, `active_item` e `inspection_index` (qué iteración
   inspecciona el spreadsheet).
4. Las zonas de `Viewer` y `Simulation` solo están disponibles en el contexto *Modifier*; no
   funcionan en node tools.

## 2. Estado entre frames en la Simulation Zone

La zona de simulación mantiene estado y **solo avanza cuando cambia el frame** de la animación
([Simulation Zone](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html)).
Consecuencias duras:

- Saltar directamente al frame 120 no da el estado del frame 120: da un paso desde el estado actual.
  Para obtener el estado correcto hay que recorrer los frames (`RCP-GEO-006`).
- El socket `Skip` del nodo de entrada permite saltarse un paso sin romper el estado; el socket
  `Delta Time` de la salida del nodo de entrada da el tiempo del paso.
- Los atributos **anónimos no se propagan** a través de la zona: si capturas un valor dentro y lo
  necesitas fuera, guárdalo en el estado de la simulación (como item) o escríbelo con
  `Store Named Attribute`.
- Cambiar cualquier parámetro del árbol invalida el estado calculado: la simulación se reinicia
  desde el primer frame.

En automatización (`L4`), la lectura de una simulación siempre es: `frame_set(start)` → bucle
`frame_set(f)` → lectura del evaluado → `to_mesh_clear()`.

## 3. Repeat Zone: coste real y alternativas

El coste de una Repeat Zone es `iteraciones × coste_del_cuerpo`, y la magnitud que hay que comparar
con los umbrales de `GOV-005` es ese producto, no el número de iteraciones. Una zona de 10
iteraciones que duplica la geometría en cada paso genera 1024 veces la geometría original.

Antes de usar una Repeat Zone, pregunta si el problema es realmente iterativo:

- Acumular transformaciones sobre la misma geometría: sí, es iterativo.
- Aplicar la misma operación a N elementos independientes: **no**, eso es un field o una zona por
  elemento (`Foreach Geometry Element`), que no multiplica la geometría.
- Buscar convergencia numérica: sí, pero acota las iteraciones y expón el límite al usuario.

## 4. Instancias a escala

Ya está en `BKB-GEO-L3-009` la norma: no realices salvo necesidad. Aquí el detalle que importa a
escala.

**Qué cambia al realizar** (más allá de la memoria):

- Se unen los atributos de todas las instancias. Si un nombre existe con tipos distintos, se elige
  el tipo de **mayor complejidad**; si la geometría base y la instancia comparten un atributo, gana
  la base. `id` se trata de forma especial para no duplicar identificadores.
- Con varias instancias de volumen, **solo el primer componente de volumen** llega a la salida.
- El socket `Realize All` ignora el valor de `Depth`; con instancias anidadas, `Depth` controla
  cuántos niveles se realizan.
- El rendimiento se degrada de forma acusada con muchas instancias de geometría compleja
  ([Realize Instances](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/realize_instances.html)).

**Instancias anidadas.** `Geometry to Instance` convierte una geometría en una sola instancia, útil
para instanciar conjuntos. Anidar es barato en memoria pero multiplica al realizar: una instancia de
una geometría que ya contiene 1000 instancias, colocada en 1000 puntos, son 10⁶ instancias
efectivas. Estima antes.

**Atributos en el dominio `INSTANCE`.** Puedes escribir atributos por instancia sin realizar, y
leerlos con `Named Attribute` en dominio `INSTANCE`. Es la vía correcta para variar color, escala o
índice por instancia. En 5.2 existe además `GeometryNodeInputInstanceReference`.

## 5. Determinismo

Tres fuentes de no-determinismo y su tratamiento:

1. **Semillas implícitas.** `Seed` es un socket, no una propiedad: `node.seed = 3` crea un atributo
   Python inerte. Fija `node.inputs["Seed"].default_value` o expón el socket al modifier.
2. **Cambios entre versiones.** Blender 5.0 cambió los valores que produce `Random Value`, así que
   la misma semilla da otro resultado que en 4.x
   ([notas de 5.0](https://developer.blender.org/docs/release_notes/5.0/geometry_nodes/)). Y 5.2
   cambió los **identificadores de socket** de `Random Value` y `Compare`
   ([notas de 5.2](https://developer.blender.org/docs/release_notes/5.2/python_api/)): un script que
   guardaba links por identificador se rompe al cruzar de versión. Registra la versión con la que se
   generó un resultado y no prometas reproducibilidad fuera de ella.
3. **Identidad de los elementos.** Si la topología cambia, los índices cambian. Para que una
   instancia o un valor aleatorio se mantengan estables entre frames, usa el atributo `id`
   (`Set ID` / `ID`), no `Index`.

`ID_OR_INDEX` como `default_input` de un socket de interface es exactamente ese compromiso: usa `id`
si existe, e `index` si no.

## 6. Atributos anónimos: dónde se pierden

Un atributo anónimo solo es válido sobre la geometría en la que se generó. Los tres puntos donde se
pierde:

1. **Al cruzar de geometría.** No se puede leer un anónimo sobre geometría no relacionada; hay que
   muestrear (`Sample Index`, `Sample Nearest`, `Sample Nearest Surface`) o, en 5.2,
   `Transfer Attributes`.
2. **Al pasar por una zona de simulación**, que no los propaga salvo que estén en el estado.
3. **Al realizar instancias**, donde entran en la fusión de atributos descrita en §4.

`Capture Attribute` (`GeometryNodeCaptureAttribute`, con `domain` y `capture_items`) congela el valor
de un field en un dominio concreto para poder usarlo después de que la geometría cambie. Es la
herramienta correcta cuando el field depende de la topología previa a una operación destructiva.
Nota de versión: en 5.2 el nodo tiene socket `Selection`; en 4.5 no.

## 7. Interacción con el stack de modificadores

El árbol es un modifier más: recibe la geometría del modifier anterior y entrega al siguiente.

- **El orden importa.** Un `SUBSURF` antes del `NODES` multiplica los puntos sobre los que distribuye
  el árbol; después, subdivide el resultado del árbol. No son equivalentes.
- **Instancias hacia el siguiente modifier.** Los modificadores clásicos operan sobre mallas: si el
  árbol entrega instancias, el modifier siguiente puede no ver nada. Si necesitas que un modifier
  posterior actúe sobre todo el resultado, ahí sí hay que realizar.
- **Vertex groups y UV maps** creados por el árbol existen solo en el evaluado. Un modifier posterior
  que espere un vertex group por nombre puede encontrarlo (porque lee el evaluado) mientras que un
  script que mire `obj.vertex_groups` no lo verá.
- **`show_viewport` / `show_render`** independientes permiten desactivar el árbol costoso en
  viewport manteniéndolo en render.
- Modificar el stack por Python: `obj.modifiers.move(from_index, to_index)` es la vía de datos;
  evita los operadores de reordenación, que dependen de contexto.

## 8. Materiales

`Set Material` (`GeometryNodeSetMaterial`: `Geometry`, `Material`, `Selection`) y
`Set Material Index` / `Material Index` (dominio `FACE`) son la vía desde el árbol.

- Asigna el material **antes** de instanciar, sobre la geometría fuente. Realizar solo para asignar
  material es coste inútil.
- `material_index` es un índice en la lista de slots del objeto **evaluado**. Si el árbol introduce
  un material que el objeto no tenía, aparece en los slots del evaluado; `obj.data.materials` puede
  seguir vacío y el resultado ser correcto.
- Combinar `Set Material` con `Selection` en dominio `FACE` permite varios materiales sin separar
  geometría.
- En el shader, los atributos escritos por el árbol se leen con el nodo `Attribute` del árbol de
  materiales; el nombre debe coincidir exactamente con el del `Store Named Attribute` (de ahí la
  importancia del prefijo `gn_`).

## 9. Switches y ramificación

| Nodo | Cuándo |
|---|---|
| `GeometryNodeSwitch` (`input_type`) | dos ramas, condición booleana; es un field |
| `GeometryNodeIndexSwitch` (`data_type`, `index_switch_items`) | N ramas por índice entero |
| `GeometryNodeMenuSwitch` (`data_type`, `enum_definition`) | N ramas con nombres legibles, expuestas al usuario |

`Menu Switch` es la forma correcta de dar al usuario un desplegable en el modifier; el valor se
escribe como la **cadena** del nombre del item, no como índice. Ambos evalúan solo la rama
seleccionada cuando el tipo es geometría, así que también sirven como optimización.

## 10. Precisión numérica y orden de evaluación

- Las comparaciones de posición en coma flotante necesitan tolerancia. `Merge by Distance` y
  `Compare` con `Epsilon` existen precisamente para eso; `==` sobre floats en un field es una
  trampa.
- `Sample Index` con `clamp = False` y un índice fuera de rango devuelve un valor indefinido, no un
  error. Activa `clamp` o valida el índice.
- Los campos se evalúan **por elemento y sin orden garantizado**: no construyas lógica que dependa de
  que el elemento 0 se procese antes que el 1. Para acumulación hay `Accumulate Field`.
- Una geometría vacía es un resultado válido: `Domain Size` devuelve 0 y los nodos siguientes no
  fallan. Verifica siempre `> 0` cuando esperas geometría.

## 11. Diferencias 4.5 ↔ 5.2 que afectan al diseño del árbol

| Tema | 4.5 LTS | 5.2 LTS |
|---|---|---|
| Parámetros del modifier | `mod["Socket_2"]` | `mod.properties.inputs[...]` |
| Identificadores de socket de `Compare` / `Random Value` | los antiguos | **cambiados** |
| Valores de `Random Value` | los de 4.x | distintos desde 5.0 |
| `Capture Attribute` | sin `Selection` | con `Selection` |
| Bundles y closures | clases `GeometryNodeClosure*` en el registro, anunciadas en 5.0 | `NodeClosureInput`, `NodeCombineBundle`, `NodeSeparateBundle`, `NodeEvaluateClosure`, `NodeJoinBundle`… |
| Nodos nuevos | — | `GeometryNodeTransferAttributes`, `GeometryNodeMergePoints`, `GeometryNodeRenameAttribute`, `GeometryNodeGetAttributeNames`, `GeometryNodeClusterByDistance`, `GeometryNodeMeshBevel`, `GeometryNodeXPBDSolver`, nodos de lista/grid/SDF |

Si el árbol debe abrirse en 4.5, restríngete a los `bl_idname` marcados `version_min: "4.5"` en
`data/nodes-catalog.yaml`. Un nodo de 5.2 abierto en 4.5 aparece como `NodeUndefined` y el árbol
deja de evaluar.

Aviso de interpretación sobre el registro de clases: que una clase esté registrada en una versión no
significa que el nodo esté disponible en el menú *Add* ni que su comportamiento sea estable. Varias
clases de closure/bundle y de grid figuran en el registro de 4.5 aunque las notas de versión las
anuncian en 5.0. Existencia y disponibilidad son cosas distintas: comprueba y verifica.

## 12. Depuración de un árbol que "no hace nada"

Orden de diagnóstico, del error más probable al menos:

1. `mod.node_group is None` — el modifier existe pero no tiene árbol.
2. `Group Output` no enlazado, o dos `NodeGroupOutput` con `is_active_output`.
3. Un link inválido (`l.is_valid == False`) porque se creó antes de fijar un `data_type`.
4. Un nodo `mute == True` olvidado.
5. Un socket de geometría sin conectar en mitad de la cadena.
6. Parámetros escritos por nombre visible en lugar de `identifier`: el socket está en su default.
7. Un nodo de malla operando sobre instancias o sobre curvas: no falla, no hace nada.
8. Una selección booleana evaluada en otro dominio del que se escribió.
9. `NodeUndefined` por abrir un fichero de una versión superior.

`mod.node_warnings` cubre los casos que la interfaz marcaría sobre el nodo; el resto se detecta con
la auditoría de `RCP-GEO-007`. En sesión interactiva, el nodo `Viewer` y el *Spreadsheet* son más
rápidos: conecta primero `Geometry` y luego el field, porque sin geometría el `Viewer` no puede
deducir el dominio y cae a *Face Corner* en mallas
([Viewer](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/output/viewer.html)).
