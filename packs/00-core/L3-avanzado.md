# CORE · L3 — Avanzado

Casos con trampa: orden de evaluación, invalidación de referencias, datos compartidos, librerías y
precisión. Entra aquí cuando L2 no explica por qué lo que leíste no coincide con lo que escribiste.

---

## 1. El modelo de evaluación diferida, con precisión

Blender **aplaza** el recálculo: "to avoid expensive recalculations every time a property is modified,
Blender defers the evaluation until the results are needed"
([gotchas: internal data](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html)).
Lo que contribuye a una transformación final incluye F-Curves de animación, drivers con expresiones
Python, constraints y el padre con sus propias F-Curves y constraints.

Tres formas de forzar evaluación, y **no** son intercambiables:

| Llamada | Qué hace | Cuándo |
|---|---|---|
| `bpy.context.view_layer.update()` | Actualiza los datos marcados como pendientes en el **view layer activo** ([API ViewLayer](https://docs.blender.org/api/current/bpy.types.ViewLayer.html)) | Tras escribir transformaciones, parenting o valores animados, antes de **leer** `matrix_world`, `dimensions` o datos derivados |
| `bpy.context.evaluated_depsgraph_get()` | Devuelve el depsgraph de escena+view layer activos, actualizándolo si hay ediciones; **invalida** todas las referencias a datos evaluados anteriores ([API Context](https://docs.blender.org/api/current/bpy.types.Context.html)) | Antes de pedir cualquier objeto evaluado |
| `depsgraph.update()` | Reevalúa data-blocks modificados en **ese** depsgraph; también invalida referencias evaluadas ([API Depsgraph](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)) | Dentro de un bucle en el que ya tienes un depsgraph y has vuelto a mutar |

Patrón correcto en bucle:

```python
import bpy

for frame in range(start, end + 1):
    bpy.context.scene.frame_set(frame)          # frame_set ya dispara evaluación de animación
    dg = bpy.context.evaluated_depsgraph_get()  # re-obtener SIEMPRE
    oe = obj.evaluated_get(dg)                  # re-obtener SIEMPRE
    sample(oe.matrix_world.translation)
```

Antipatrón: sacar `dg` y `oe` fuera del bucle. `ID.evaluated_get()` "no garantiza que el depsgraph
esté completamente evaluado: devuelve el resultado de la última evaluación"
([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)), así que fuera del bucle leerás el
frame anterior sin ningún error visible. Es un fallo silencioso, el peor tipo.

### Objetos que no están en el depsgraph

Un objeto en una `LayerCollection` con `exclude = True` no forma parte de ese view layer, luego no
tiene contrapartida evaluada. Antes de `evaluated_get`, si la visibilidad es dudosa:

```python
assert obj.name in bpy.context.view_layer.objects, "object excluded from this view layer"
```

El depsgraph además tiene **modo**: `VIEWPORT` o `RENDER`
([API Depsgraph](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)). El depsgraph que
devuelve `evaluated_depsgraph_get()` es de viewport, y los modificadores con distinta configuración de
`show_viewport`/`show_render` producen geometría distinta. Si el criterio de aceptación es de render,
declara que estás midiendo el estado de viewport.

---

## 2. Referencias Python que se vuelven veneno

Los objetos Python que envuelven datos internos "tienen una vida limitada: se crean a demanda y se
borran en cuanto Python deja de usarlos", y Blender puede liberar sus datos internos e intentar
invalidar el envoltorio, algo que "no siempre es posible, lo que puede llevar a accesos de memoria
inválidos"
([gotchas: internal data](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html)).

Reglas duras derivadas:

1. **Nada de guardar referencias a datos evaluados** entre pasos. Los evaluados son temporales por
   definición.
2. **Nada de guardar referencias a través de undo/redo, carga de fichero o `libraries.load`.** El
   síntoma es `ReferenceError` al tocar el objeto, o un crash si no hubo invalidación.
3. **`depsgraph.object_instances` solo se itera**: la API advierte "only use this as an iterator, never
   as a sequence, and do not keep any references to its items"
   ([API Depsgraph](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)). Copia lo que
   necesites (matriz, nombre del original) dentro del bucle.
4. Que los IDs reutilicen su instancia Python es "un detalle de implementación interno" y no se debe
   depender de ello. Para persistir identidad usa `session_uid` y re-resuelve:

```python
def resolve(uid, coll=None):
    coll = coll if coll is not None else bpy.data.objects
    for id_ in coll:
        if id_.session_uid == uid:
            return id_
    raise LookupError(f"session_uid {uid} no longer present")
```

Defensa cuando no controlas el origen de la referencia:

```python
try:
    _ = obj.name
except ReferenceError:
    obj = resolve(uid)
```

---

## 3. `to_mesh()` con todos los data layers

```python
dg = bpy.context.evaluated_depsgraph_get()
oe = obj.evaluated_get(dg)
me = oe.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
try:
    me.calc_loop_triangles()
    tris = len(me.loop_triangles)
finally:
    oe.to_mesh_clear()
```

Dos detalles verificados en [API Object](https://docs.blender.org/api/current/bpy.types.Object.html):

- Por defecto Blender solo calcula "el subconjunto de data layers necesario para viewport y render".
  Si necesitas UV maps o vertex groups en el resultado, `preserve_all_data_layers=True` — y entonces
  el argumento `depsgraph` es **obligatorio**.
- La malla devuelta es temporal, propiedad del objeto, y **no puede usarse desde objetos de la base de
  datos principal**. Asignarla a `other_obj.data` es un error: hay que copiarla
  (`bpy.data.meshes.new_from_object(...)` para persistir, ver pack `MOD`).

`to_mesh_clear()` en `finally`, siempre: sin él la malla temporal sigue viva y el conteo de memoria
crece por cada iteración.

---

## 4. Handlers de depsgraph: cómo no colgar Blender

`bpy.app.handlers.depsgraph_update_pre` y `depsgraph_update_post` reciben dos argumentos, el
data-block de escena y el depsgraph que se está actualizando
([API handlers](https://docs.blender.org/api/current/bpy.app.handlers.html)).

Riesgos reales:

- **Recursión.** Si mutas datos dentro de `depsgraph_update_post`, provocas otra actualización que
  vuelve a llamar al handler. Protege con un flag reentrante y no mutes si puedes evitarlo.
- **Estado global.** Un handler registrado por un script se queda registrado tras la tarea. Un agente
  que registra handlers y no los retira deja la escena contaminada; retirarlos es parte del cierre
  (`INV-11`, `INV-12`).
- `frame_change_pre` **no** tiene depsgraph disponible en la práctica, porque los datos y relaciones
  pueden haber cambiado y el depsgraph todavía no se actualizó
  ([API handlers](https://docs.blender.org/api/current/bpy.app.handlers.html)); para leer datos
  evaluados por frame usa `frame_change_post`.

```python
import bpy

_busy = False

def on_update(scene, depsgraph):
    global _busy
    if _busy:
        return
    _busy = True
    try:
        pass   # solo lectura; escribe solo si es imprescindible
    finally:
        _busy = False

def register():
    if on_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(on_update)

def unregister():
    if on_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(on_update)
```

Prefiere no usar handlers: para una tarea de agente casi siempre basta un bucle explícito con
`view_layer.update()`.

---

## 5. Aplicar transformaciones: las cuatro trampas

Aplicar transformación "transfiere las coordenadas de transformación del objeto a los datos del
objeto" y, si el objeto tiene descendientes, "las transformaciones también se aplican a sus hijos"
([manual: Apply](https://docs.blender.org/manual/en/latest/scene_layout/object/editing/apply.html)).

1. **Datos multiusuario.** Si `obj.data.users > 1`, aplicar afecta a todos los objetos que comparten
   esa data. El operador tiene `isolate_users=False` por defecto
   ([API bpy.ops.object](https://docs.blender.org/api/current/bpy.ops.object.html)): ponlo a `True` o
   duplica la data antes (`obj.data = obj.data.copy()`).
2. **Hijos.** Con parenting, aplicar en el padre cambia el marco de referencia; el manual avisa de que
   aplicar "puede afectar al comportamiento de modificadores, constraints y parenting". Recalcula
   `matrix_parent_inverse` de cada hijo o recoloca los hijos por `matrix_world` guardada.
3. **Escala negativa.** Invierte la orientación de las normales; el operador ofrece
   `corrective_flip_normals=True` por eso mismo. Por API de datos tendrás que corregirlas tú.
4. **Deltas.** Los canales delta son independientes: "Transforms to Deltas" convierte principales en
   deltas y los deltas existentes se **suman** a los nuevos valores
   ([manual: Apply](https://docs.blender.org/manual/en/latest/scene_layout/object/editing/apply.html)).
   Comprueba que están en identidad antes de aplicar, o los estarás dejando fuera de la cuenta.

Equivalente por API de datos, sin operador (solo mesh; ver `RCP-CORE-003` para el procedimiento
completo con hijos):

```python
from mathutils import Matrix

M = obj.matrix_basis.copy()
children = [(c, c.matrix_world.copy()) for c in obj.children]
if obj.data.users > 1:
    obj.data = obj.data.copy()
obj.data.transform(M)                        # Mesh.transform(matrix, shape_keys=False)
obj.matrix_basis = Matrix.Identity(4)
for c, w in children:
    c.matrix_parent_inverse = obj.matrix_world.inverted()
    c.matrix_world = w
bpy.context.view_layer.update()
obj.data.update()
```

`Mesh.transform(matrix, *, shape_keys=False)` y `Mesh.update(*, calc_edges=False,
calc_edges_loose=False)` son firmas reales
([API Mesh](https://docs.blender.org/api/current/bpy.types.Mesh.html)). Si el objeto tiene shape keys,
pasa `shape_keys=True` o las dejarás desalineadas.

---

## 6. Descomposición de matrices y sus límites

```python
loc, rot, scale = obj.matrix_world.decompose()   # rot es Quaternion
```

- `decompose()` no puede representar **shear**. Un padre con escala no uniforme y un hijo rotado
  produce una `matrix_world` con cizalladura: `decompose()` la descarta silenciosamente y
  recomponer da un resultado distinto del original. Si necesitas exactitud, transporta la matriz
  completa, no los tres componentes.
- Escribir `obj.matrix_world = M` funciona incluso con padre: Blender resuelve el `matrix_basis`
  necesario. Pero si `M` contiene shear, el resultado no será reproducible.
- Para convertir entre espacios con bones usa `obj.convert_space(pose_bone=..., matrix=...,
  from_space=..., to_space=...)` con `WORLD|POSE|LOCAL_WITH_PARENT|LOCAL`
  ([API Object](https://docs.blender.org/api/current/bpy.types.Object.html)); `matrix_local` **no**
  sirve para bone parenting porque es relativa al objeto Armature, no al bone.

---

## 7. Precisión numérica

- Las coordenadas se almacenan en float de 32 bits: a 10 km del origen la resolución es del orden de
  milímetros, y las operaciones booleanas o de fusión de vértices empiezan a fallar. Modela cerca del
  origen y coloca con `matrix_world`, o usa `scale_length`, cuyo propósito documentado es
  precisamente "avoid numerical precision problems" en escalas micro o astronómicas
  ([API UnitSettings](https://docs.blender.org/api/current/bpy.types.UnitSettings.html)).
- Nunca compares matrices o vectores con `==`. Usa tolerancia:

```python
def mat_close(a, b, eps=1e-6):
    return all(abs(x - y) <= eps for ra, rb in zip(a, b) for x, y in zip(ra, rb))
```

- `mathutils.Matrix.inverted()` lanza `ValueError` en matrices singulares (escala 0 en un eje). Antes
  de invertir la matriz de un padre, comprueba `abs(M.determinant()) > 1e-12`; si no, usa
  `inverted_safe()`.
- Tolerancias relativas al tamaño: un `eps` absoluto de `1e-6` es demasiado fino para una escena de
  kilómetros y demasiado grosero para una de milímetros. Escálalo con `scale_length` y con el bbox.

---

## 8. Datos enlazados, overrides y `make_local`

Un ID enlazado tiene `library != None` y **es de solo lectura**. `is_library_indirect` indica que
llegó arrastrado por otra dependencia, no por enlace directo
([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)).

Tres caminos, y el orden importa:

| Objetivo | API | Consecuencia |
|---|---|---|
| Editar manteniendo sincronía con la librería | `id.override_create(remap_local_usages=True)` o `id.override_hierarchy_create(scene, view_layer, reference=None, do_fully_editable=False)` | Las propiedades no modificadas siguen actualizándose con la librería ([manual: Library Overrides](https://docs.blender.org/manual/en/latest/files/linked_libraries/library_overrides.html)) |
| Romper el vínculo y quedarse una copia local | `id.make_local(clear_liboverride=False, clear_asset_data=True)` | Se pierde la actualización desde la librería; puede devolver un ID **nuevo** ("may be a copy of the original") |
| Sustituir un ID por otro en todo el fichero | `id.user_remap(new_id)` | Cambia todas las referencias de golpe |

Detalles que muerden:

- El override funciona bien si la raíz de la jerarquía es una **colección** y todas las colecciones
  necesarias son hijas de la colección enlazada e instanciada; con jerarquías poco claras "algunos
  datos podrían no sobrescribirse adecuadamente"
  ([manual](https://docs.blender.org/manual/en/latest/files/linked_libraries/library_overrides.html)).
- Sobre animación, un override puede reemplazar la `Action` completa por una local, pero editar
  F-Curves de una `Action` enlazada está muy limitado: se puede silenciar una F-Curve, no editar sus
  keyframes ni añadir nuevas.
- **Colisiones de nombres**: al enlazar puede haber dos IDs con el mismo nombre, y "ni Blender lo
  gestiona correctamente en algunos casos"
  ([gotchas](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html)).
  Con librerías presentes, resuelve siempre con el par `(nombre, ruta)` (L2 · T2).
- `make_local` sobre datos del usuario cambia su pipeline: entra en clase destructiva (`GOV-005`).

**Verificación:** `assert obj.library is None` para lo que debe ser local, y
`assert obj.override_library is not None` para lo que debe ser override.

---

## 9. Multiusuario: quién es dueño de qué

```python
def sharing_report(obj):
    return {
        "data_users": obj.data.users if obj.data else 0,
        "shared_with": [o.name for o in bpy.data.objects
                        if o is not obj and o.data is obj.data],
        "materials_shared": {m.name: m.users for m in (obj.data.materials if obj.data else []) if m},
    }
```

- Modificadores, constraints, parenting, transformaciones y custom properties viven en el `Object`:
  editarlos no afecta a otros objetos.
- Geometría, UV maps, vertex groups (definidos en `Object` pero indexados sobre la malla), materiales
  del slot de datos: compartidos si `obj.data.users > 1`.
- `bpy.data.user_map(subset=[...])` responde con exactitud quién referencia a quién
  ([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)); úsalo antes de
  borrar cualquier cosa que no hayas creado tú.

---

## 10. Fake users, huérfanos y el ciclo de vida real

- `use_fake_user = True` mantiene vivo un ID sin usuarios reales. Es la forma de conservar una `Action`
  o un `NodeTree` que aún no está asignado, y también la forma de que un purge "no funcione".
- `ID.user_clear()` pone los usuarios a cero: no borra, deja huérfano. En una tarea de agente casi
  nunca es lo que quieres.
- `bpy.data.orphans_purge(do_recursive=False)` hace **una** pasada: al borrar un `Object` huérfano, su
  `Mesh` puede quedar huérfano después de la pasada y sobrevivir. `do_recursive=True` garantiza que no
  queda ninguno, y por eso mismo es más peligroso
  ([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)).
- El purge devuelve el número de IDs borrados: úsalo como aserción y regístralo en el REPORT.

---

## 11. Cuando el `.blend` viene de otra versión

- `bpy.app.version_file` es la versión de fichero que se escribirá, distinta del micro de
  `bpy.app.version`, y es "el valor que debe usarse para gestionar cambios de compatibilidad entre
  versiones de Blender" ([API bpy.app](https://docs.blender.org/api/current/bpy.app.html)).
- Ficheros de 4.5 o anteriores abiertos en 5.x **duplican** sus custom `IDProperties` en las
  propiedades de sistema, lo que puede provocar "usos de IDs inesperados que nunca se limpian" y
  problemas de rendimiento
  ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)). Si ves
  usuarios que no explicas en un fichero migrado, esta es la causa candidata; no la "arregles"
  borrando claves sin confirmación, porque rompe la compatibilidad hacia atrás del fichero.
- Guardar con 5.x hace el fichero ilegible para versiones anteriores a 4.5 (`GOV-002` §4). Antes de
  guardar sobre el fichero del usuario, pregunta.
