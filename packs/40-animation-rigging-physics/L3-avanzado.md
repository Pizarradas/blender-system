# L3 · Avanzado

Lo que hace falta cuando el camino de L2 produce el resultado equivocado: orden de evaluación,
ciclos, espacios y matrices, capas de NLA, drivers no triviales y determinismo temporal.
Verificado contra **5.2** (`docs.blender.org/api/current/`); diferencias con 4.5 marcadas en línea.

---

## 1. Orden de evaluación: quién pisa a quién

Para un `PoseBone` el resultado final es la composición, en este orden, de:

1. **F-Curves** de la Action asignada (a través del slot) → escriben en `location`,
   `rotation_quaternion` / `rotation_euler`, `scale`, es decir en `matrix_basis`.
2. **Capas de NLA**, en orden de track, cada una con su `blend_type` e `influence`.
3. **Constraints**, en el orden literal de `pose_bone.constraints` (`.move(from, to)` lo cambia).
4. **Drivers**, que no son un paso posterior sino aristas del grafo: se evalúan cuando su dependencia
   está lista, y pueden alimentar cualquiera de los anteriores.

Consecuencia práctica: **un constraint con `influence = 1.0` hace irrelevante el keyframe** de esa
misma transformación. Si animas un hueso y "no se mueve", mira sus constraints antes de mirar la
Action.

Las tres matrices de `PoseBone` no son intercambiables
([PoseBone](https://docs.blender.org/api/current/bpy.types.PoseBone.html)):

| Propiedad | Significado | Uso típico |
|---|---|---|
| `matrix_basis` | canal de animación, antes de constraints y del padre | escribir pose desde script |
| `matrix_channel` | transformación de animación con la herencia del padre aplicada | diagnóstico |
| `matrix` | resultado final en espacio de objeto (armature space) | leer la pose real |

Escribir en `pose_bone.matrix` es legítimo pero Blender lo convierte al canal internamente; si hay
constraints activos el valor que leas después **no** será el que escribiste. Para poses
deterministas escribe en `location` / `rotation_*` / `scale` o en `matrix_basis`, y verifica leyendo
`matrix` tras un `frame_set`.

---

## 2. Dependencias cíclicas

Un ciclo no lanza excepción en Python: Blender rompe el grafo por donde puede y el resultado es
inestable entre evaluaciones (rompe `INV-08`). Los tres patrones frecuentes:

1. **IK hacia dentro**: el `target` del constraint IK es un hueso del mismo armature que pertenece a
   la cadena (o desciende de ella). Solución: hueso de control desparentado de la cadena, o objeto
   externo.
2. **Constraint mutuo**: A copia rotación de B y B copia posición de A.
3. **Driver reflexivo**: el driver de una propiedad lee, directa o transitivamente, una propiedad que
   depende de ella.

Detección estática, sin depender de la consola de Blender:

```python
def bkb_constraint_edges(arm_obj):
    """(owner, target) por cada constraint de pose que apunte al mismo armature."""
    for pb in arm_obj.pose.bones:
        for con in pb.constraints:
            tgt = getattr(con, "target", None)
            sub = getattr(con, "subtarget", "")
            if tgt is arm_obj and sub:
                yield pb.name, sub

def bkb_has_cycle(edges):
    graph, WHITE, GREY, BLACK = {}, 0, 1, 2
    for a, b in edges:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, [])
    color = dict.fromkeys(graph, WHITE)

    def visit(n):
        color[n] = GREY
        for m in graph[n]:
            if color[m] == GREY or (color[m] == WHITE and visit(m)):
                return True
        color[n] = BLACK
        return False

    return any(color[n] == WHITE and visit(n) for n in graph)

assert not bkb_has_cycle(list(bkb_constraint_edges(arm_obj))), "constraint cycle in pose"
```

Para IK, además de no formar ciclo hay que comprobar que el target no cae dentro de la cadena:

```python
ik = pb_tip.constraints["BKB_IK"]
chain, node = [], pb_tip
while node is not None and len(chain) < (ik.chain_count or len(arm_obj.pose.bones)):
    chain.append(node.name)
    node = node.parent
assert ik.subtarget not in chain, f"IK target {ik.subtarget} inside its own chain"
```

Señales indirectas de que algo va mal: `Constraint.is_valid == False` y `Driver.is_valid == False`
(el segundo documentado como "el driver no pudo evaluarse en el pasado, así que debe saltarse")
([Constraint](https://docs.blender.org/api/current/bpy.types.Constraint.html),
[Driver](https://docs.blender.org/api/current/bpy.types.Driver.html)).

---

## 3. Espacios de constraint: cuándo cada uno

`owner_space` ∈ `{WORLD, CUSTOM, POSE, LOCAL_WITH_PARENT, LOCAL}`; `target_space` añade
`LOCAL_OWNER_ORIENT`
([Constraint](https://docs.blender.org/api/current/bpy.types.Constraint.html)).

- `WORLD` (default): coordenadas de escena. Correcto entre objetos independientes; casi siempre
  **incorrecto** entre huesos, porque introduce la transformación del objeto armature.
- `POSE`: espacio del armature, con el rest pose como referencia. La elección habitual para copiar
  transformaciones entre huesos del mismo rig.
- `LOCAL`: relativo al rest pose del propio hueso, sin herencia. Necesario para *copy rotation*
  aditivos y para controles que solo aportan delta.
- `LOCAL_WITH_PARENT`: local pero incluyendo la transformación del padre.
- `CUSTOM`: requiere `space_object` y opcionalmente `space_subtarget`; sin rellenarlos el constraint
  queda inválido.
- `LOCAL_OWNER_ORIENT` (solo target): toma la posición del target pero la orientación del owner.

Regla operativa: **nunca dejes el default implícito en un rig**. Escribe `owner_space` y
`target_space` en cada constraint que crees, aunque el valor coincida con el default; el REPORT tiene
que poder auditar la decisión.

---

## 4. NLA: capas, influencia y tweak mode

Cada track aporta su Action con `blend_type` ∈ `{REPLACE, COMBINE, ADD, SUBTRACT, MULTIPLY}` y una
`influence` en [0, 1]; `extrapolation` ∈ `{NOTHING, HOLD, HOLD_FORWARD}` decide qué pasa fuera del
strip ([NlaStrip](https://docs.blender.org/api/current/bpy.types.NlaStrip.html)).

Puntos que rompen scripts:

- `influence` solo se lee del valor estático si `use_animated_influence` es `False`. Si lo activas,
  la influencia pasa a venir de una F-Curve en `strip.fcurves` y el valor que asignaste se ignora.
  Lo mismo con `strip_time` y `use_animated_time`.
- `use_auto_blend` sobrescribe `blend_in` / `blend_out` calculándolos del solapamiento.
- `frame_start` / `frame_end` tienen tres variantes: las crudas (`*_raw`), las de UI (`*_ui`, que
  aplican restricciones de solapamiento) y las normales. Para escribir, usa `*_ui` si quieres el
  comportamiento del editor y `*_raw` si necesitas control exacto.
- `use_sync_length` reajusta la longitud del strip a la de la Action al entrar y salir de tweak mode.
- Cada strip tiene **su propio slot**: `action_slot`, `action_slot_handle`,
  `action_suitable_slots`, `last_slot_identifier`. Asignar la Action a un strip **sí** autoasigna el
  primer slot compatible, al contrario que `AnimData.action`
  ([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)).

Tweak mode edita la Action de un strip como si fuera la Action activa. Es un estado global del
`AnimData` (`use_tweak_mode`) y de la escena (`Scene.is_nla_tweakmode`), y hay que salir de él antes
de tocar cualquier otra cosa (`INV-12`):

```python
try:
    with bpy.context.temp_override(object=obj):
        bpy.ops.nla.tweakmode_enter()
    # ... editar action.layers[0].strips[0].channelbag(slot) ...
finally:
    with bpy.context.temp_override(object=obj):
        bpy.ops.nla.tweakmode_exit()
assert obj.animation_data.use_tweak_mode is False
```

Dentro de tweak mode los frames de la Action y los de la escena no coinciden; la conversión es
`AnimData.nla_tweak_strip_time_to_scene(frame, *, invert=False)`
([AnimData](https://docs.blender.org/api/current/bpy.types.AnimData.html)). Si insertas keyframes en
tweak mode sin convertir, quedan desplazados por `strip.frame_start`.

`bpy.ops.nla.action_pushdown()` mueve la Action activa a un strip nuevo y desasigna
`AnimData.action`; `bpy.ops.nla.action_unlink()` solo desasigna
([bpy.ops.nla](https://docs.blender.org/api/current/bpy.ops.nla.html)). Tras un pushdown,
`ad.action is None` es lo esperado, no un fallo.

---

## 5. Slots compartidos y reutilización de Actions

Un slot pertenece a la Action, no al ID. Varios IDs pueden usar **el mismo** slot (compartiendo así
las mismas curvas) o slots distintos de la misma Action (curvas independientes en un solo datablock).
`ActionSlot.users()` devuelve los IDs que lo usan y `ActionSlot.duplicate()` crea una copia
([ActionSlot](https://docs.blender.org/api/current/bpy.types.ActionSlot.html)).

`slot.target_id_type` limita a qué tipo de ID puede asignarse (`OBJECT`, `ARMATURE`, `MATERIAL`,
`MESH`, `SCENE`, `KEY`, `NODETREE`, `WORLD`, ..., `UNSPECIFIED`) y `slot.identifier` es el nombre con
un prefijo de dos caracteres del tipo (`"OBSuzanne"`). `AnimData.last_slot_identifier` es lo que usa
Blender para reasignar automáticamente al volver a poner la misma Action
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)).

Errores derivados:

```python
# MAL: asume que el primer slot sirve para este ID
ad.action_slot = action.slots[0]

# BIEN: filtra por idoneidad, y si no hay ninguno crea uno del tipo correcto
suitable = list(ad.action_suitable_slots)
ad.action_slot = suitable[0] if suitable else action.slots.new('OBJECT', obj.name)
```

Reutilizar una Action de rig en un objeto suelto falla silenciosamente si el único slot es
`ARMATURE`: `action_suitable_slots` sale vacío y el slot queda en `None`, es decir sin animación.
Verificar `ad.action_slot is not None` es la única comprobación que detecta esto (`V-ANIM`).

---

## 6. Bones: matrices, roll y custom shapes

`Bone.matrix_local` es la matriz de rest en espacio de objeto; `EditBone.matrix` la equivalente en
Edit Mode. Para construir orientaciones sin pelearse con ángulos hay utilidades estáticas:
los classmethod `Bone.MatrixFromAxisRoll(axis, roll)` y `Bone.AxisRollFromMatrix(matrix, *, axis=(0,0,0))`
([Bone](https://docs.blender.org/api/current/bpy.types.Bone.html)), y en Edit Mode
`EditBone.align_roll(vector)` y `EditBone.align_orientation(other)`
([EditBone](https://docs.blender.org/api/current/bpy.types.EditBone.html)).

Conversión de espacios para leer una pose:
`Bone.convert_local_to_pose(matrix, matrix_local, *, parent_matrix=..., parent_matrix_local=..., invert=False)`
([Bone](https://docs.blender.org/api/current/bpy.types.Bone.html)). Es preferible a reimplementar la
composición a mano: la herencia depende de `use_inherit_rotation`, `inherit_scale` y
`use_local_location`, que cambian el resultado.

Custom shapes viven en el `PoseBone`, no en el `Bone`: `custom_shape`,
`custom_shape_transform` (hueso cuyo espacio se usa para dibujar), `custom_shape_translation`,
`custom_shape_rotation_euler`, `custom_shape_scale_xyz`, `use_custom_shape_bone_size`
([PoseBone](https://docs.blender.org/api/current/bpy.types.PoseBone.html)). Son puramente visuales:
no afectan a la deformación ni al bake, así que no deben aparecer en ninguna verificación de
resultado.

Bendy bones (`bbone_*`) segmentan el hueso; para leer la deformación real hay
`PoseBone.bbone_segment_index(...)`, `bbone_segment_matrix(index, *, rest=False)` y
`compute_bbone_handles(...)`. `use_deform` sigue siendo lo que decide si el hueso deforma: un hueso
de control debe tener `use_deform = False` para no aparecer en los vertex groups automáticos
([PoseBone](https://docs.blender.org/api/current/bpy.types.PoseBone.html),
[bpy.ops.paint](https://docs.blender.org/api/current/bpy.ops.paint.html)).

---

## 7. Drivers avanzados

### Elegir el tipo de variable

| `DriverVariable.type` | Cuándo | Campos del target |
|---|---|---|
| `SINGLE_PROP` | leer cualquier propiedad RNA | `id`, `id_type`, `data_path` |
| `TRANSFORMS` | posición/rotación/escala de un objeto o hueso | `id`, `bone_target`, `transform_type`, `transform_space`, `rotation_mode` |
| `ROTATION_DIFF` | ángulo entre dos huesos/objetos | dos targets |
| `LOC_DIFF` | distancia entre dos targets | dos targets |
| `CONTEXT_PROP` | propiedad de escena o view layer sin referenciar el ID | `context_property` |

Fuente: [DriverVariable](https://docs.blender.org/api/current/bpy.types.DriverVariable.html),
[DriverTarget](https://docs.blender.org/api/current/bpy.types.DriverTarget.html).

`fallback_value` + `use_fallback_value` evitan que un `data_path` roto invalide el driver entero;
`is_fallback_used` permite detectar en verificación que el path no resolvió.

### Expresiones: coste y seguridad

`Driver.type = 'SCRIPTED'` con `expression`. Las expresiones "simples" (aritmética y funciones
built-in) se evalúan sin el intérprete Python completo; el resto sí lo usa, con el coste y el riesgo
correspondientes ([manual](https://docs.blender.org/manual/en/latest/animation/drivers/introduction.html)).
`Driver.is_simple_expression` dice de qué lado está el driver
([Driver](https://docs.blender.org/api/current/bpy.types.Driver.html)).

Además, los scripts Python — **incluidas las expresiones de driver** — no se ejecutan por defecto al
abrir un fichero: *Auto Run Python Scripts* está desactivado por seguridad y tiene una lista de
*Excluded Paths* ([manual](https://docs.blender.org/manual/en/latest/editors/preferences/save_load.html)).
Por eso: driver tipado > expresión simple > expresión con funciones propias. Y nunca actives la
preferencia desde un script (`GOV-005` §5): declara la dependencia en el REPORT.

### `driver_namespace`

`bpy.app.driver_namespace` es un dict editable in-place que expone nombres a las expresiones. Se
**resetea al cargar un fichero**, así que poblarlo con `--python` antes de abrir el `.blend` no
funciona; la vía fiable es un handler `load_post`
([bpy.app](https://docs.blender.org/api/current/bpy.app.html)).

```python
import bpy
from bpy.app.handlers import persistent

@persistent
def bkb_register_driver_funcs(_file):
    bpy.app.driver_namespace["bkb_ease"] = lambda t: t * t * (3.0 - 2.0 * t)

bpy.app.handlers.load_post.append(bkb_register_driver_funcs)
bkb_register_driver_funcs(None)   # también para el fichero ya abierto
```

Un rig que dependa de esto no es autocontenido: si el pipeline no carga el add-on, todos los drivers
`SCRIPTED` quedan inválidos. Trátalo como deuda y documéntalo.

---

## 8. Determinismo temporal

Tres fuentes de no determinismo, en orden de frecuencia:

1. **Salto de frame en simulaciones.** El estado es acumulado: `frame_set(120)` desde el frame 1 no
   da el mismo resultado que recorrer 1..120. Solo el bake garantiza el mismo resultado cada vez
   ([manual](https://docs.blender.org/manual/en/latest/physics/baking.html)).
2. **Cache Step > 1.** El manual es explícito: hornear con *Cache Step* mayor que 1 "produce un
   resultado distinto" del original, porque se interpola entre frames guardados.
3. **Cache en memoria.** Si el `.blend` no está guardado, la cache no puede ir a disco y puede
   perderse; con *Disk Cache* los ficheros van a `blendcache_[filename]` con nombre
   `name_frame_index.bphys`. Con varios sistemas de física en un mismo objeto hay que dar **Cache
   Name** o los ficheros se pisan
   ([manual](https://docs.blender.org/manual/en/latest/physics/baking.html)).

`PointCache` expone `frame_start`, `frame_end`, `frame_step`, `is_baked`, `is_baking`,
`is_outdated`, `is_frame_skip`, `use_disk_cache`, `use_external`, `use_library_path`, `filepath`,
`index`, `info`, `name`, `point_caches`
([PointCache](https://docs.blender.org/api/current/bpy.types.PointCache.html)). `is_outdated` es la
comprobación barata de "esta cache ya no corresponde a la escena".

```python
pc = bpy.context.scene.rigidbody_world.point_cache
assert pc.is_baked and not pc.is_outdated, (pc.is_baked, pc.is_outdated)
assert pc.frame_step == 1, "cache step > 1 changes the simulation result"
```

### Subframes y motion blur

`Scene.frame_set(frame, *, subframe=0.0)` permite evaluar entre frames; `Scene.frame_float` y
`frame_subframe` son de lectura, y `show_subframe` afecta a la UI
([Scene](https://docs.blender.org/api/current/bpy.types.Scene.html)). El motion blur de render
muestrea subframes: una animación con interpolación `CONSTANT` o con keys solo en enteros puede dar
blur incorrecto o nulo. Si el resultado se va a renderizar con motion blur, la animación tiene que
ser continua en el intervalo, no solo correcta en los enteros.

`Scene.simulation_frame_start` / `simulation_frame_end` delimitan el rango de simulación
independientemente de `frame_start` / `frame_end`
([Scene](https://docs.blender.org/api/current/bpy.types.Scene.html)): si no coinciden con el rango de
render, hay frames renderizados sin simulación evaluada.

---

## 9. Diagnóstico con el depsgraph

Para saber qué valor tiene realmente algo después de animación, constraints, drivers y modificadores,
no leas el datablock original: pide la copia evaluada.

```python
scene = bpy.context.scene
scene.frame_set(scene.frame_start)
dg = bpy.context.evaluated_depsgraph_get()
eval_obj = arm_obj.evaluated_get(dg)
pose_matrix = eval_obj.pose.bones["Upper"].matrix.copy()
```

Comparar `arm_obj.pose.bones["Upper"].matrix` con la versión evaluada revela si un constraint o un
driver está sobrescribiendo el canal. Este patrón es la base de las verificaciones de L4: keyframe a
keyframe, `frame_set` + lectura evaluada + comparación con el valor esperado.
