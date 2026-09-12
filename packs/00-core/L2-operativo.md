# CORE · L2 — Operativo

Las tareas transversales que aparecen en casi toda sesión, con procedimiento por API de datos y su
verificación. Todo bloque es ejecutable tal cual. Las aserciones son la parte no negociable.

Convención de este pack: `PREFIX = "BKB_"` (`INV-10`).

---

## T1 · PROBE: censo de escena antes de tocar nada

Receta completa en `RCP-CORE-001`. Mínimo exigible:

```python
import bpy, json

def core_probe():
    scene = bpy.context.scene
    vl = bpy.context.view_layer
    return {
        "version": tuple(bpy.app.version),
        "version_string": bpy.app.version_string,
        "background": bpy.app.background,
        "filepath": bpy.data.filepath,
        "is_dirty": bpy.data.is_dirty,
        "mode": bpy.context.mode,
        "active": getattr(vl.objects.active, "name", None),
        "selected": [o.name for o in vl.objects if o.select_get(view_layer=vl)],
        "unit_system": scene.unit_settings.system,
        "scale_length": scene.unit_settings.scale_length,
        "census": {k: len(getattr(bpy.data, k)) for k in
                   ("objects", "meshes", "materials", "collections", "images",
                    "node_groups", "actions", "libraries")},
        "orphans": {k: [x.name for x in getattr(bpy.data, k) if x.users == 0]
                    for k in ("objects", "meshes", "materials", "node_groups", "actions")},
    }

before = core_probe()
print(json.dumps(before, indent=2, default=str))
```

`bpy.data.is_dirty` indica si hay cambios sin guardar
([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)); `bpy.app.background`
te dice si tienes interfaz ([API bpy.app](https://docs.blender.org/api/current/bpy.app.html)). Si
`filepath == ""` no hay red de seguridad: avísalo antes de cualquier operación destructiva
(`GOV-005` §4).

**Verificación:** el `dict` se guarda y se compara al final. Sin `before` no hay VERIFY posible.

---

## T2 · Localizar un objeto sin asumir nada

```python
LOCAL_ONLY = object()

def require_object(name, expected_type="MESH", library=LOCAL_ONLY):
    """library: LOCAL_ONLY -> solo data local; None -> igual que LOCAL_ONLY;
    una ruta de .blend -> esa librería; ANY -> pasa cualquier coincidencia."""
    if library is LOCAL_ONLY:
        obj = bpy.data.objects.get((name, None))
    elif library == "ANY":
        obj = bpy.data.objects.get(name)
    else:
        obj = bpy.data.objects.get((name, library))
    if obj is None:
        raise LookupError(f"no object named {name!r}")
    if obj.type != expected_type:
        raise TypeError(f"{name!r} is {obj.type}, expected {expected_type}")
    return obj
```

La búsqueda por par `(nombre, ruta de librería)` es API real: `bpy.data.objects["my_obj", None]`
devuelve solo data local y `bpy.data.objects["my_obj", "//my_lib.blend"]` la de esa librería
([gotchas](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html)).
Úsalo siempre que el fichero tenga `bpy.data.libraries`: sin el par, un nombre ambiguo devuelve lo
que Blender decida.

**Verificación:** `assert obj.type == expected_type and obj.session_uid == captured_uid`.

---

## T3 · Crear un objeto y hacerlo existir de verdad

```python
PREFIX = "BKB_"

def ensure_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)          # aún no está en ninguna escena
    parent = parent or bpy.context.scene.collection
    if col.name not in {c.name for c in parent.children}:
        parent.children.link(col)
    return col

def ensure_mesh_object(name, collection):
    obj = bpy.data.objects.get(name)
    if obj is None:
        me = bpy.data.meshes.new(name + "_MESH")
        obj = bpy.data.objects.new(name, me)          # existe en bpy.data, NO en la escena
    if collection.objects.get(obj.name) is None:
        collection.objects.link(obj)                  # ahora sí está en la escena
    return obj

col = ensure_collection(PREFIX + "Work")
obj = ensure_mesh_object(PREFIX + "Plate", col)
```

`bpy.data.objects.new(name, object_data)` acepta `None` como data para crear un Empty
([API BlendDataObjects](https://docs.blender.org/api/current/bpy.types.BlendDataObjects.html));
`Collection.objects.link()` es lo que le da pertenencia a la escena
([API CollectionObjects](https://docs.blender.org/api/current/bpy.types.CollectionObjects.html)).

**Verificación:**

```python
assert obj.name in bpy.context.scene.objects, "object not reachable from the scene"
assert col in obj.users_collection
assert obj.users >= 1 and obj.data is None or obj.data.users >= 1
```

Patrón `get() or new()` = idempotencia (`INV-09`). Reejecutar no duplica.

---

## T4 · Nombrar sin colisionar

El nombre pedido no es el nombre concedido. Dos formas correctas:

```python
obj = bpy.data.objects.new(PREFIX + "Plate", me)
real_name = obj.name          # puede ser "BKB_Plate.001"
uid = obj.session_uid         # estable ante renombrados
```

O renombrado con política explícita de colisión:

```python
result = obj.rename(PREFIX + "Plate", mode='NEVER')
# result ∈ {UNCHANGED, UNCHANGED_COLLISION, RENAMED_NO_COLLISION,
#           RENAMED_COLLISION_ADJUSTED, RENAMED_COLLISION_FORCED}
```

`ID.rename(name, mode=...)` con `mode` ∈ `NEVER|ALWAYS|SAME_ROOT` existe en 4.5 y en 5.x
([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)). `NEVER` nunca renombra al ID que
ya ocupaba el nombre: es el único valor seguro sobre datos del usuario (`INV-06`, principio de mínima
intervención).

**Verificación:** `assert result != 'UNCHANGED_COLLISION'` y `assert obj.session_uid == uid`.

---

## T5 · Borrar sin dejar huérfanos

```python
DATA_COLLECTION = {"MESH": "meshes", "CURVE": "curves", "SURFACE": "curves",
                   "FONT": "curves", "ARMATURE": "armatures", "LATTICE": "lattices",
                   "CAMERA": "cameras", "LIGHT": "lights", "EMPTY": None}

def delete_object(obj, delete_data=True):
    data, otype = obj.data, obj.type
    bpy.data.objects.remove(obj, do_unlink=True)
    attr = DATA_COLLECTION.get(otype)
    if delete_data and data is not None and attr is not None and data.users == 0:
        getattr(bpy.data, attr).remove(data)
```

Más robusto y sin mapear tipos a mano: borra el objeto y luego purga **solo** lo que quedó a cero de
tu namespace (ver `RCP-CORE-005`). `bpy.data.objects.remove(object, do_unlink=True, do_id_user=True,
do_ui_user=True)` es la firma real
([API BlendDataObjects](https://docs.blender.org/api/current/bpy.types.BlendDataObjects.html)).

Nunca uses `bpy.data.orphans_purge()` ni `bpy.ops.outliner.orphans_purge()` como parte de una tarea
normal: borran también los huérfanos del usuario. `bpy.data.batch_remove()` es más rápido pero la
propia API advierte que es "less safe/versatile (it can break Blender)"
([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)).

**Verificación:** compara `orphans()` con el censo del PROBE; el conjunto nuevo debe ser subconjunto
del anterior (`INV-11`).

---

## T6 · Mover objetos entre colecciones

```python
def move_to_collection(obj, target):
    for c in list(obj.users_collection):      # copia: la lista cambia al desenlazar
        c.objects.unlink(obj)
    target.objects.link(obj)
```

Desenlazar de todas y enlazar a una es lo que hace "Move to Collection"; enlazar sin desenlazar es
"Link to Collection" y deja el objeto en dos sitios. `obj.users_collection` cuesta
`O(len(collections) + len(scenes))`, así que en bucles grandes cachéalo
([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)).

**Verificación:**

```python
assert set(obj.users_collection) == {target}
assert obj.name in bpy.context.scene.objects   # target sigue colgando de la escena
```

Trampa: si `target` no está enlazada a ninguna escena, el objeto desaparece de la escena aunque
`users_collection` sea correcto. Comprueba siempre la segunda aserción.

---

## T7 · Selección, activo y modo — y devolverlos como estaban

```python
from contextlib import contextmanager

@contextmanager
def preserved_context():
    vl = bpy.context.view_layer
    prev_mode = bpy.context.mode
    prev_active = vl.objects.active
    prev_sel = [o for o in vl.objects if o.select_get(view_layer=vl)]
    try:
        yield
    finally:
        for o in vl.objects:
            o.select_set(False, view_layer=vl)
        for o in prev_sel:
            if o.name in bpy.data.objects:
                o.select_set(True, view_layer=vl)
        vl.objects.active = prev_active
        if prev_mode.startswith("EDIT") and bpy.ops.object.mode_set.poll():
            bpy.ops.object.mode_set(mode='EDIT')
```

`select_set(state, view_layer=None)` y `select_get` son per-view-layer
([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)); el activo se escribe en
`view_layer.objects.active`
([API LayerObjects](https://docs.blender.org/api/current/bpy.types.LayerObjects.html)). `context.mode`
es de solo lectura: se cambia con el operador `bpy.ops.object.mode_set(mode=..., toggle=False)`
([API bpy.ops.object](https://docs.blender.org/api/current/bpy.ops.object.html)).

**Verificación (`INV-12`):** `assert bpy.context.mode == before["mode"]` y
`assert getattr(vl.objects.active, "name", None) == before["active"]`.

---

## T8 · Ejecutar un operador cuando es inevitable

```python
def run_on(obj, fn):
    vl = bpy.context.view_layer
    with bpy.context.temp_override(object=obj, active_object=obj,
                                   selected_objects=[obj],
                                   selected_editable_objects=[obj],
                                   view_layer=vl, scene=bpy.context.scene):
        return fn()

if not bpy.ops.object.transform_apply.poll():
    raise RuntimeError("transform_apply not callable in this context")
run_on(obj, lambda: bpy.ops.object.transform_apply(location=False, rotation=True, scale=True))
```

Los overrides se pasan como keywords cuyos nombres coinciden con los miembros de `bpy.context`, y la
documentación recomienda partir de una copia del contexto real (`context.copy()`) cuando el operador
necesita muchos miembros ([bpy.ops](https://docs.blender.org/api/current/bpy.ops.html)). El segundo
argumento posicional de un operador es `undo`; el primero, `execution_context` (`EXEC_DEFAULT` por
defecto, que solo llama a `execute()`).

Los operadores devuelven un `set` (`{'FINISHED'}`, `{'CANCELLED'}`…), no el resultado de la operación;
y si hay reports de tipo `{'ERROR'}` lanzan `RuntimeError` **aunque devuelvan** `{'FINISHED'}`
([bpy.ops](https://docs.blender.org/api/current/bpy.ops.html)). Comprueba el `set` y además el efecto.

**Verificación:** `assert res == {'FINISHED'}` **y** una aserción sobre datos (p. ej.
`assert tuple(round(v, 6) for v in obj.scale) == (1.0, 1.0, 1.0)`).

Consulta `data/core-operators-context.yaml` antes de llamar a cualquier operador: la tabla dice qué
miembros de contexto exige y si existe alternativa por API de datos.

---

## T9 · Colocar un objeto: cuándo `location` y cuándo `matrix_world`

| Situación | Escribe |
|---|---|
| Objeto sin padre, sin constraints | `obj.location`, `obj.rotation_*`, `obj.scale` |
| Objeto con padre o constraints, y quieres una posición **de mundo** | `obj.matrix_world = M` |
| Quieres una posición relativa al padre | `obj.matrix_basis = M` (o `matrix_local` si solo hay object parenting) |

```python
from mathutils import Matrix, Euler

obj.rotation_mode = 'XYZ'                          # fija el canal ANTES de escribir
obj.rotation_euler = Euler((0.0, 0.0, 1.5708), 'XYZ')
obj.location = (2.0, 0.0, 0.0)
bpy.context.view_layer.update()                    # obligatorio antes de leer

M = obj.matrix_world.copy()
```

Escribir `rotation_euler` cuando `rotation_mode == 'QUATERNION'` no tiene efecto: "values from other
rotation modes are not used" ([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)).
Valores válidos de `rotation_mode`:
[object rotation mode items](https://docs.blender.org/api/current/bpy_types_enum_items/object_rotation_mode_items.html).

Y comprueba los deltas antes de dar por buena una posición: `delta_location`, `delta_rotation_euler` y
`delta_scale` se suman al canal principal y están dentro de `matrix_basis`.

**Verificación:**

```python
bpy.context.view_layer.update()
assert (obj.matrix_world.translation - Vector((2.0, 0.0, 0.0))).length < 1e-6
assert tuple(obj.delta_location) == (0.0, 0.0, 0.0)
```

---

## T10 · Parentar sin que el hijo salte

```python
def parent_keep_transform(child, parent):
    world = child.matrix_world.copy()
    child.parent = parent
    child.parent_type = 'OBJECT'
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = world
    bpy.context.view_layer.update()
```

`matrix_parent_inverse` es exactamente "la inversa de la matriz del padre en el momento del
parentado" ([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)): reproducirla a
mano es lo que hace el operador `bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)`, pero
sin depender de selección ni de contexto. `parent_type` admite
`OBJECT|ARMATURE|LATTICE|VERTEX|VERTEX_3|BONE`.

**Verificación:**

```python
bpy.context.view_layer.update()
assert child.parent is parent
assert max(abs(a - b) for r1, r2 in zip(child.matrix_world, world) for a, b in zip(r1, r2)) < 1e-6
```

---

## T11 · Leer dimensiones y bounding box correctamente

```python
from mathutils import Vector

def world_bbox(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    corners = [oe.matrix_world @ Vector(c) for c in oe.bound_box]
    lo = Vector((min(c[i] for c in corners) for i in range(3)))
    hi = Vector((max(c[i] for c in corners) for i in range(3)))
    return lo, hi, hi - lo
```

`obj.dimensions` sirve para una lectura rápida pero la API advierte que asignarlo (o a sus miembros)
varias veces seguidas no funciona porque necesita datos evaluados al día
([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)). Para cualquier criterio de
aceptación métrico, usa el objeto evaluado.

**Verificación:** `assert all(d >= 0 for d in size)` y comparación contra el rango del criterio de
aceptación, en las unidades declaradas en el PROBE (`INV-07`).

---

## T12 · Duplicar: copia enlazada vs copia profunda

```python
linked = obj.copy()                 # nuevo Object, MISMO obj.data (multiusuario)
col.objects.link(linked)

deep = obj.copy()
deep.data = obj.data.copy()         # data propia
col.objects.link(deep)
```

`ID.copy()` crea la copia dentro de `bpy.data` y garantiza que sus referencias apunten a data-blocks
del mismo fichero ([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)). Los modificadores
y las custom properties viajan en la copia del `Object`; la geometría solo se separa si copias
`obj.data`.

**Verificación:**

```python
assert linked.data is obj.data and obj.data.users >= 2
assert deep.data is not obj.data and deep.data.users == 1
```

Antes de editar geometría de un objeto cualquiera: `assert obj.data.users == 1` o declara
explícitamente que quieres afectar a todos sus usuarios.

---

## T13 · Unidades: declara, convierte, no reconfigures

```python
u = bpy.context.scene.unit_settings
def to_meters(blender_units):
    return blender_units * u.scale_length      # scale_length ∈ [1e-9, inf)
def to_blender(meters):
    return meters / u.scale_length
```

`system` ∈ `NONE|METRIC|IMPERIAL`, y `scale_length` es la escala entre unidades de Blender y
dimensiones, prevista para escalas microscópicas o astronómicas
([API UnitSettings](https://docs.blender.org/api/current/bpy.types.UnitSettings.html)). Cambiarla
reinterpreta todo el proyecto: prohibido sin petición explícita (`INV-07`).

**Verificación:** `assert u.scale_length == before["scale_length"]` al terminar, y toda medida del
REPORT lleva unidad.

---

## T14 · Introspección antes de usar una API dudosa

```python
def has_prop(struct, ident):
    return ident in struct.bl_rna.properties

def enum_values(struct, ident):
    return [i.identifier for i in struct.bl_rna.properties[ident].enum_items]

def op_exists(path):                  # "object.transform_apply"
    mod, name = path.split(".", 1)
    return hasattr(getattr(bpy.ops, mod, object()), name)
```

Antes de escribir cualquier propiedad que no esté verificada en este repo, comprueba
`has_prop`/`enum_values` y registra el resultado en el REPORT (`GOV-000` §2). Antes de llamar a un
operador, `op_exists(...)` **y** `poll()`: existir no implica ser llamable ahora
([bpy.ops](https://docs.blender.org/api/current/bpy.ops.html)).

**Verificación:** la propia introspección es la aserción:
`assert 'BEVEL' in enum_values(mod, "type")` en vez de confiar en la memoria.

---

## T15 · Cierre de tarea

```python
after = core_probe()
new_orphans = {k: sorted(set(after["orphans"][k]) - set(before["orphans"][k]))
               for k in after["orphans"]}
assert not any(new_orphans.values()), f"new orphans: {new_orphans}"
assert after["mode"] == before["mode"]
assert after["scale_length"] == before["scale_length"]
print({k: after["census"][k] - before["census"][k] for k in after["census"]})
```

Ese delta de censo es el cuerpo del REPORT (`GOV-001`). Sin él no puedes afirmar qué cambiaste.
