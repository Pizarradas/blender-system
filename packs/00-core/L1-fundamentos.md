# CORE · L1 — Fundamentos

Modelo de datos real de Blender y las cinco confusiones que rompen todo lo demás. Todo lo afirmado
aquí está verificado contra la documentación de la API de la versión objetivo (5.2 LTS) y contrastado
con 4.5 LTS.

---

## 1. Un `.blend` es una base de datos de data-blocks

Todo lo persistente en Blender es un **data-block**: una instancia de un tipo que hereda de
`bpy.types.ID` ([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)). `Object`, `Mesh`,
`Material`, `Collection`, `Scene`, `Action`, `Image`, `NodeTree`, `Library` son tipos ID. No lo son
`Modifier`, `Constraint`, `FCurve`, `Node`, `MeshVertex`: esos son datos *dentro* de un ID y no
existen por separado.

Consecuencias operativas:

- **Se accede por colección tipada**: `bpy.data.objects`, `bpy.data.meshes`, `bpy.data.materials`…
  Cada colección tiene su propio espacio de nombres, por eso puede existir un `Object` llamado `Cube`
  y un `Mesh` llamado `Cube` a la vez.
- **`ID.name` es único dentro de tipo y librería**, no globalmente
  ([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)).
- **`ID.session_uid`** es un identificador estable durante la sesión que **no cambia al renombrar ni
  al reasignar memoria interna**, y es la forma correcta de correlacionar un data-block a lo largo de
  un script largo ([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)).
- `ID.name_full` incluye la librería de origen si el ID es enlazado.

### Jerarquía Object ↔ ObjectData

Blender separa la **instancia en la escena** (`Object`: transformación, modificadores, materiales
asignados por objeto, parentesco) del **contenido** (`Mesh`, `Curve`, `Armature`, `Camera`, `Light`…),
al que se llega por `object.data`. Dos objetos pueden compartir el mismo `Mesh`: eso es *datos
multiusuario*, y hace que editar la malla afecte a ambos. Compruébalo con `object.data.users > 1`
antes de tocar geometría.

---

## 2. Usuarios, huérfanos y fake users

`ID.users` cuenta cuántas referencias tiene un data-block
([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)). Un data-block con `users == 0`
es **huérfano**: al guardar y recargar el fichero desaparece. `use_fake_user = True` añade un usuario
artificial para que sobreviva sin estar referenciado.

| Necesitas | Usa |
|---|---|
| Saber quién referencia a qué | `bpy.data.user_map()` → `dict[ID, set[ID]]` ([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)) |
| Saber si un ID concreto usa a otro | `id.user_of_id(other)` |
| Sustituir todas las referencias a un ID | `id.user_remap(new_id)` |
| Borrar un ID concreto | `bpy.data.objects.remove(obj, do_unlink=True)` ([API BlendDataObjects](https://docs.blender.org/api/current/bpy.types.BlendDataObjects.html)) |
| Borrar todos los huérfanos | `bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=False)` ([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)) |

`orphans_purge()` es **destructivo y global**: no distingue tus huérfanos de los del usuario. Nunca
se ejecuta sin snapshot ni sin confirmación (`INV-06`, `GOV-005`). Para limpiar solo lo tuyo, itera tu
namespace y usa `remove()` (ver `RCP-CORE-005`).

Un ID no se "borra" cuando lo desenlazas de una colección: solo pierde un usuario. Desenlazar sin
borrar es la fuente número uno de huérfanos.

---

## 3. `bpy.data` vs `bpy.context`

- **`bpy.data`** es la base de datos. Existe siempre, también en `--background`, y no depende de
  ninguna ventana.
- **`bpy.context`** es una vista de solo lectura cuyos miembros **dependen del área de la interfaz
  desde la que se accede**: "los valores del contexto son de solo lectura, pueden modificarse
  mediante la API de datos o ejecutando operadores"
  ([Context Access](https://docs.blender.org/api/current/bpy.context.html)).

Miembros de contexto que se confunden constantemente:

| Miembro | Qué es realmente |
|---|---|
| `context.object` / `context.active_object` | El objeto activo del view layer, que **puede no estar seleccionado** |
| `context.selected_objects` | Selección **del view layer activo**; la selección es per-view-layer (`Object.select_get(view_layer=...)`) |
| `context.view_layer.objects.active` | Dónde se **escribe** el activo ([API LayerObjects](https://docs.blender.org/api/current/bpy.types.LayerObjects.html)) |
| `context.mode` | Modo de interacción actual; enum de solo lectura ([API Context](https://docs.blender.org/api/current/bpy.types.Context.html)) |
| `context.scene`, `context.view_layer` | Escena y view layer activos de la ventana |

En headless (`bpy.app.background == True`) no hay área ni región, así que buena parte del contexto es
`None`. De ahí `INV-02`: escribe contra la API de datos y reserva `bpy.ops` para lo inevitable, con
`temp_override` explícito ([bpy.ops](https://docs.blender.org/api/current/bpy.ops.html)).

Cuando un operador es inevitable, el error típico es:

```
RuntimeError: Operator bpy.ops.action.clean.poll() failed, context is incorrect
```

que significa que el operador comprobó tipo de área, selección u objeto activo y no le cuadró
([Using Operators](https://docs.blender.org/api/current/info_gotchas_operators.html)).

---

## 4. Escena, view layers y colecciones

- Cada `Scene` tiene una **master collection**: `scene.collection`. Un objeto pertenece a la escena
  si está enlazado a `scene.collection` o a alguna de sus descendientes.
- `Collection.objects.link(object)` / `.unlink(object)` es la API real de pertenencia
  ([API CollectionObjects](https://docs.blender.org/api/current/bpy.types.CollectionObjects.html)).
  `bpy.data.collections.new(name)` crea la colección, pero **crearla no la mete en ninguna escena**:
  hay que enlazarla como hija (`parent.children.link(col)`).
- `Collection.objects` son los objetos directos; `Collection.all_objects` incluye los de las
  colecciones hijas; `Collection.children_recursive` recorre todo el subárbol y cuesta `O(n)`
  ([API Collection](https://docs.blender.org/api/current/bpy.types.Collection.html)).
- Un objeto puede estar en **varias** colecciones a la vez: `object.users_collection` devuelve todas
  ([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)).

### Dos capas de visibilidad, no una

| Capa | Dónde vive | Alcance |
|---|---|---|
| Datos | `Collection.hide_viewport`, `Collection.hide_render`, `Object.hide_viewport`, `Object.hide_render` | Global al fichero ([API Collection](https://docs.blender.org/api/current/bpy.types.Collection.html)) |
| View layer | `LayerCollection.exclude`, `.hide_viewport`, `.holdout`, `.indirect_only`; `Object.hide_set()` | Solo ese view layer ([API LayerCollection](https://docs.blender.org/api/current/bpy.types.LayerCollection.html)) |

`view_layer.layer_collection` es la raíz del árbol de `LayerCollection` y su `.collection` apunta a la
master collection de la escena
([API ViewLayer](https://docs.blender.org/api/current/bpy.types.ViewLayer.html)). Para responder "¿se
ve esto?" no basta un flag: usa `object.visible_get()` o `layer_collection.visible_get()`, que ya
tienen en cuenta la jerarquía ([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)).

Ojo: un objeto en una `LayerCollection` con `exclude = True` **no se evalúa** en ese view layer, así
que no aparece en el depsgraph y su geometría evaluada no existe.

---

## 5. Transformaciones: qué matriz es cuál

Verificado en [API Object](https://docs.blender.org/api/current/bpy.types.Object.html):

| Propiedad | Definición literal de la API |
|---|---|
| `matrix_basis` | Acceso matricial a location, rotation y scale **incluyendo deltas**, antes de constraints y parenting |
| `matrix_local` | Matriz relativa al padre; **solo considera parenting de objeto** (con bone parenting es relativa al objeto Armature, no al bone) |
| `matrix_parent_inverse` | Inversa de la matriz del padre **en el momento del parentado** |
| `matrix_world` | Transformación en espacio de mundo (lo que se ve) |

Composición mental: `matrix_world ≈ parent.matrix_world @ matrix_parent_inverse @ matrix_basis`, y
después los constraints. Los constraints no modifican `matrix_basis`: modifican el resultado
evaluado. Por eso `matrix_world` de un objeto con constraints solo es fiable **leída del objeto
evaluado**.

Otros puntos que importan:

- `rotation_mode` decide qué canal se usa: `QUATERNION`, `XYZ`, `XZY`, `YXZ`, `YZX`, `ZXY`, `ZYX`,
  `AXIS_ANGLE`
  ([enum items](https://docs.blender.org/api/current/bpy_types_enum_items/object_rotation_mode_items.html)).
  Escribir `rotation_euler` con `rotation_mode = 'QUATERNION'` no hace nada: "values from other
  rotation modes are not used".
- `delta_location`, `delta_rotation_euler`, `delta_scale` son un segundo canal que se **suma** al
  principal y está incluido en `matrix_basis`. Un objeto "en el sitio equivocado con location
  correcta" suele tener deltas.
- `dimensions` es el bounding box absoluto y la propia API advierte que asignarlo varias veces
  seguidas no funciona porque necesita datos evaluados al día.
- Unidades: `scene.unit_settings.system` ∈ `NONE|METRIC|IMPERIAL` y `scale_length` es la escala entre
  unidades de Blender y dimensiones reales, pensada para escalas microscópicas o astronómicas
  ([API UnitSettings](https://docs.blender.org/api/current/bpy.types.UnitSettings.html)). Léelos;
  no los cambies (`INV-07`).

---

## 6. Depsgraph: original vs evaluado

`bpy.data` contiene los datos **originales**. El resultado con animación, drivers, constraints y
modificadores aplicados vive en el **dependency graph**:

```python
dg = bpy.context.evaluated_depsgraph_get()
obj_eval = obj.evaluated_get(dg)      # disponible en todos los tipos ID
me = obj_eval.to_mesh()               # malla temporal, propiedad del objeto
...
obj_eval.to_mesh_clear()              # liberar siempre
```

La documentación del depsgraph es explícita: el objeto evaluado tiene aplicados animación, drivers,
constraints y modifiers, y para mallas `object_eval.data` ya es la malla con modificadores
([API Depsgraph](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)). `to_mesh()` produce
un `Mesh` temporal que **no puede usarse desde objetos de la base de datos principal**
([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)).

Dos avisos que la propia API repite y que causan crashes:

1. `evaluated_depsgraph_get()` y `Depsgraph.update()` **invalidan todas las referencias a datos
   evaluados** obtenidas antes.
2. `ID.evaluated_get(depsgraph)` "no garantiza que el depsgraph esté completamente evaluado: devuelve
   el resultado de la última evaluación".

Y el correlato de escritura: Blender **aplaza** la evaluación para no recalcular en cada asignación,
de modo que tras `obj.location = (1, 2, 3)` hay que llamar a `bpy.context.view_layer.update()` para
que dependientes (hijos, modificadores, drivers) queden recalculados y legibles
([Internal Data & Their Python Objects](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html)).

---

## 7. Los cinco errores que lo rompen todo

1. **Crear un objeto y no enlazarlo a ninguna colección.** `bpy.data.objects.new()` lo mete en
   `bpy.data`, no en la escena. No se ve, no se renderiza y queda huérfano al guardar.
2. **Referenciar por nombre.** "Un error común es asumir que los datos nuevos reciben el nombre
   pedido": si el nombre está usado, excede la longitud máxima o está vacío, Blender lo cambia
   ([gotchas](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html)).
   Guarda la referencia devuelta; si necesitas nombres, mantén tu propio `dict`.
3. **Leer `matrix_world` o `dimensions` justo después de escribir la transformación**, sin
   `view_layer.update()`.
4. **Leer conteos de vértices del mesh original** cuando el efecto está en los modificadores, o no
   llamar a `to_mesh_clear()` y dejar mallas temporales colgando.
5. **Llamar a `bpy.ops` confiando en el contexto ambiente**, que en headless o desde un servidor MCP
   no existe. Prohibido por `INV-02`.

---

## 8. Introspección: nunca inventes un nombre

```python
import bpy

bpy.app.version                                    # (5, 2, 1)
bpy.app.version_string, bpy.app.background         # str, bool
hasattr(bpy.ops.object, "transform_apply")         # ¿existe el operador?
bpy.ops.object.mode_set.poll()                     # ¿se puede llamar AHORA?
[p.identifier for p in obj.bl_rna.properties if not p.is_readonly]
[i.identifier for i in obj.bl_rna.properties["rotation_mode"].enum_items]
obj.is_property_readonly("matrix_world")
```

`bpy.app.version`, `version_string` y `background` están garantizados
([API bpy.app](https://docs.blender.org/api/current/bpy.app.html)); `bl_rna` y
`is_property_readonly` vienen de `bpy_struct`
([API bpy_struct](https://docs.blender.org/api/current/bpy.types.bpy_struct.html)). Ante cualquier
propiedad que no puedas verificar en documentación **ni** por introspección, aplica
`governance/00-principios.md` §4: declárala desconocida y pregunta.

---

## 9. Custom properties vs `bpy.props` (lee esto antes de guardar estado)

- **Custom properties**: `obj["mi_clave"] = 1`. Soportadas por `ID`, `Bone` y `PoseBone`; se acceden
  con `keys()`, `items()`, `get()`, `pop()`
  ([API bpy_struct](https://docs.blender.org/api/current/bpy.types.bpy_struct.html)).
- **`bpy.props`**: propiedades declaradas por add-ons y por Blender (`scene.cycles`, `scene.eevee`…).

En **Blender 5.0 se separaron los dos almacenamientos**: las propiedades definidas con `bpy.props` ya
no se pueden leer con sintaxis de diccionario, y `bpy.context.scene['cycles']` dejó de funcionar
([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)). Para reset se
usa `obj.property_unset('cycles')` y para leer el almacenamiento de sistema
`obj.bl_system_properties_get()`. Detalle completo y rama 4.5 en `L4-produccion.md` y en
`BKB-CORE-L4-014`.

Regla práctica de este pack: el estado que el agente necesite persistir va en **custom properties con
prefijo `BKB_`** sobre el ID afectado, nunca en propiedades de sistema.
