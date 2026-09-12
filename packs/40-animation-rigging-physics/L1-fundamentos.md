# L1 · Fundamentos de animación, rigging y física

Verificado contra la documentación de **5.2** (`docs.blender.org/api/current/`) y las notas de
versión de 4.4 y 5.0. `verified_on: 2026-09-12`.

---

## 1. Dónde vive la animación

La animación **no** está en el objeto: está en el data-block, en `ID.animation_data`, de tipo
`AnimData`. Cualquier ID animable la tiene (`Object`, `Mesh`, `Material`, `Scene`, `Armature`,
`ParticleSettings`, `NodeTree`, `Key`…), y se crea con `ID.animation_data_create()`
([AnimData](https://docs.blender.org/api/current/bpy.types.AnimData.html)).

Propiedades de `AnimData` que un agente usa de verdad:

| Propiedad | Para qué |
|---|---|
| `action` | La `Action` activa. **Asignarla no basta** (§3). |
| `action_slot` | El `ActionSlot` que dice *qué parte* de la Action anima a este ID. |
| `action_slot_handle` | Entero equivalente a `action_slot`; útil para comparar sin punteros. |
| `action_suitable_slots` | Slots de la Action compatibles con el propietario de este `AnimData`. |
| `last_slot_identifier` | Identificador del último slot usado; decide la autoasignación al asignar una Action. |
| `action_blend_type`, `action_extrapolation`, `action_influence` | Cómo se mezcla la Action activa sobre el NLA. |
| `nla_tracks` | Los `NlaTrack`. |
| `use_nla`, `use_tweak_mode`, `use_pin` | Estado del sistema NLA. |
| `drivers` | Los drivers de este ID (F-Curves con `.driver`). |

La lista completa está en la página de
[`AnimData`](https://docs.blender.org/api/current/bpy.types.AnimData.html); esas son las que
importan.

---

## 2. Anatomía de una Action en 5.x (slotted actions)

Desde 4.4 toda `Action` es **layered**. La jerarquía real es:

```
Action
├── slots        : ActionSlots[ActionSlot]      ← "a qué data-block sirve cada sub-conjunto"
└── layers       : ActionLayers[ActionLayer]
    └── strips   : ActionStrips[ActionKeyframeStrip]
        └── channelbag(slot) : ActionChannelbag
            ├── fcurves : ActionChannelbagFCurves[FCurve]
            └── groups  : ActionChannelbagGroups[ActionGroup]
```

En 4.4/4.5 y en 5.2 el modelo de datos admite varias capas y strips, pero Blender solo crea **una
capa y un keyframe strip infinito y no movible**
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)).

Identificadores verificados:

- `Action.slots`, `Action.layers`, `Action.pose_markers`, `Action.frame_range`,
  `Action.curve_frame_range`, `Action.use_frame_range`, `Action.use_cyclic`,
  `Action.is_empty`, `Action.is_action_layered`, `Action.is_action_legacy`,
  `Action.fcurve_ensure_for_datablock(datablock, data_path, *, index=0, group_name='')`,
  `Action.deselect_keys()`, `Action.flip_with_pose()`
  ([Action](https://docs.blender.org/api/current/bpy.types.Action.html)).
- `Action.slots.new(id_type, name)`, `.remove(action_slot)`, `.active`
  ([ActionSlots](https://docs.blender.org/api/current/bpy.types.ActionSlots.html)).
- `ActionSlot`: `identifier`, `name_display`, `handle`, `target_id_type`, `active`, `select`,
  `show_expanded`, `users()`, `duplicate()`
  ([ActionSlot](https://docs.blender.org/api/current/bpy.types.ActionSlot.html)).
- `ActionKeyframeStrip.channelbag(slot, *, ensure=False)`, `.channelbags`,
  `.key_insert(slot, data_path, array_index, value, time)`
  ([ActionKeyframeStrip](https://docs.blender.org/api/current/bpy.types.ActionKeyframeStrip.html)).
- `ActionChannelbag`: `fcurves`, `groups`, `slot`, `slot_handle`
  ([ActionChannelbag](https://docs.blender.org/api/current/bpy.types.ActionChannelbag.html)).
- `ActionChannelbagFCurves`: `new(data_path, *, index=0, group_name='')`, `ensure(...)`,
  `find(data_path, *, index=0)`, `new_from_fcurve(source, *, data_path='')`, `remove(fcurve)`,
  `clear()`
  ([ActionChannelbagFCurves](https://docs.blender.org/api/current/bpy.types.ActionChannelbagFCurves.html)).
- `ActionLayer`: `name`, `strips`, `influence`, `mix_mode` en
  `{REPLACE, OFFSET, ADD, SUBTRACT, MULTIPLY}`
  ([ActionLayer](https://docs.blender.org/api/current/bpy.types.ActionLayer.html)).
- `ActionStrip.type` solo admite `'KEYFRAME'`
  ([ActionStrip](https://docs.blender.org/api/current/bpy.types.ActionStrip.html)).

### El `identifier` del slot

`ActionSlot.identifier` es el nombre visible **prefijado por dos caracteres del tipo de ID**: un slot
de `id_type='OBJECT'` llamado `Suzanne` tiene `identifier == "OBSuzanne"`
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)). Ese es el string
que se guarda en `AnimData.last_slot_identifier` y el que reconecta Action y data-block al cargar el
fichero. **No lo construyas a mano**: lee `slot.identifier`.

---

## 3. El error nº 1 del dominio: Action sin slot

```python
ad = obj.animation_data_create()
ad.action = action          # puede NO animar nada
```

Asignar una Action **puede no asignar el slot**. Blender intenta autoasignar usando
`last_slot_identifier` y, si no encaja, se queda sin slot y el data-block no se anima
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/),
[compatibility](https://developer.blender.org/docs/release_notes/compatibility/)). La asignación
explícita es obligatoria:

```python
ad.action = action
if ad.action_slot is None:
    ad.action_slot = ad.action_suitable_slots[0]   # o action.slots.new('OBJECT', obj.name)
```

Excepción documentada: al asignar una Action a un `NlaStrip` o a un `Action` constraint, Blender
**siempre** autoasigna el primer slot con `target_id_type` compatible
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)).

---

## 4. Las dos ramas de la API (4.5 vs 5.2)

| Necesidad | 4.5 LTS | 5.0+ / 5.2 LTS |
|---|---|---|
| F-Curves de una Action | `action.fcurves` (legacy, opera sobre el **primer slot**) o channelbag | **solo** channelbag: `action.fcurves` **eliminado** |
| Grupos | `action.groups` (legacy) o channelbag | `channelbag.groups` |
| Tipo de ID de la Action | `action.id_root` (legacy) | `slot.target_id_type` |
| Crear F-Curve con grupo | `fcurves.new(dp, index=i, action_group="G")` | `channelbag.fcurves.new(dp, index=i, group_name="G")` |
| Asegurar F-Curve | `find()` + `new()` | `channelbag.fcurves.ensure(dp, index=i, group_name="G")` |
| Asegurar channelbag | `strip.channelbag(slot, ensure=True)` | igual, o `anim_utils.action_ensure_channelbag_for_slot(action, slot)` |

La eliminación del API legacy (`action.fcurves`, `action.groups`, `action.id_root`) y el renombrado
`action_group` → `group_name` están en las
[notas de 5.0](https://developer.blender.org/docs/release_notes/5.0/python_api/). La página actual de
[`Action`](https://docs.blender.org/api/current/bpy.types.Action.html) ya no lista `fcurves`,
`groups` ni `id_root`: confirma la eliminación en 5.2.

**Camino portable 4.4→5.2** (el que debes usar por defecto): `Action.layers` / `strips` /
`strip.channelbag(slot, ensure=True)`, porque existe en las dos ramas. Los helpers de
`bpy_extras.anim_utils` que añadió 5.0 (`action_ensure_channelbag_for_slot`) no están garantizados en
4.5.

---

## 5. F-Curve, keyframes, `data_path`

Una `FCurve` es *una* propiedad escalar en el tiempo:

- `data_path` — ruta RNA relativa al ID animado: `"location"`, `"rotation_euler"`,
  `'pose.bones["Bone"].rotation_quaternion'`, `'modifiers["Bevel"].width'`.
- `array_index` — componente del vector. `location` tiene 0/1/2; una propiedad escalar usa `-1` en la
  API de inserción y `0` en la F-Curve.
- `keyframe_points` — colección de `Keyframe`; `insert(frame, value, *, options=set(), keyframe_type='KEYFRAME')`
  ([FCurveKeyframePoints](https://docs.blender.org/api/current/bpy.types.FCurveKeyframePoints.html)).
- `extrapolation`, `modifiers`, `group`, `mute`, `lock`, `driver`, y los métodos `evaluate(frame)`,
  `range()`, `update()`, `bake()`, `convert_to_samples()`, `convert_to_keyframes()`
  ([FCurve](https://docs.blender.org/api/current/bpy.types.FCurve.html)).

Un `Keyframe` expone `co` (par frame/valor), `co_ui`, `handle_left`, `handle_right`,
`handle_left_type`, `handle_right_type`, `interpolation`, `easing`, `amplitude`, `back`, `period`,
`type` ([Keyframe](https://docs.blender.org/api/current/bpy.types.Keyframe.html)).

Inserción de alto nivel, disponible en cualquier `bpy_struct`:

```python
keyframe_insert(data_path, *, index=-1, frame=None, group='',
                options=set(), keytype='KEYFRAME')
```

`frame=None` usa `bpy.context.scene.frame_current`; `options` admite `INSERTKEY_NEEDED`,
`INSERTKEY_VISUAL`, `INSERTKEY_REPLACE`, `INSERTKEY_AVAILABLE`, `INSERTKEY_CYCLE_AWARE`
([bpy_struct](https://docs.blender.org/api/current/bpy.types.bpy_struct.html)). Pasa `frame`
siempre: depender de `frame_current` es depender del estado de la interfaz.

`keyframe_insert` crea, si hace falta, la `Action`, la layer, el strip, el channelbag, **el slot y su
asignación** ([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)).
Es, por tanto, el camino más seguro para empezar a animar; el channelbag solo hace falta cuando
quieres construir curvas sin evaluar el estado actual del objeto.

---

## 6. Las tres vistas de un hueso

| Tipo | Dónde vive | Cuándo es accesible | Qué representa |
|---|---|---|---|
| `EditBone` | `armature.edit_bones` | **solo** en Edit Mode del armature | reposo editable: `head`, `tail`, `roll`, `parent`, `use_connect`, `use_deform`, `matrix`, `collections` |
| `Bone` | `armature.bones` | siempre | reposo evaluado: `matrix_local`, `head_local`, `tail_local`, `children`, `collections`, `use_deform` |
| `PoseBone` | `object.pose.bones` | siempre (objeto de tipo `ARMATURE`) | transformación animada: `location`, `rotation_quaternion`, `scale`, `matrix`, `matrix_basis`, `matrix_channel`, `constraints`, `custom_shape` |

Verificado en [Armature](https://docs.blender.org/api/current/bpy.types.Armature.html),
[EditBone](https://docs.blender.org/api/current/bpy.types.EditBone.html),
[Bone](https://docs.blender.org/api/current/bpy.types.Bone.html),
[PoseBone](https://docs.blender.org/api/current/bpy.types.PoseBone.html).

Consecuencias operativas:

- `armature.edit_bones` **está vacío o inaccesible fuera de Edit Mode**. Crear la jerarquía obliga a
  entrar en Edit Mode con `temp_override` (`INV-02`).
- El `data_path` que se anima es siempre el del `PoseBone`:
  `'pose.bones["Upper"].rotation_quaternion'`, y vive en el `AnimData` del **Object**, no del
  `Armature`.
- `Bone.collections` / `EditBone.collections` reemplazan a los antiguos *bone layers* y *bone groups*,
  eliminados en 4.0 junto con todas sus propiedades y métodos
  ([4.0 Python API](https://developer.blender.org/docs/release_notes/4.0/python_api/),
  [manual](https://docs.blender.org/manual/en/latest/animation/armatures/bones/bone_collections.html)).
- Desde 4.0 `edit_bones.new()` **no** añade el hueso a ninguna colección; hay que asignarlo a mano
  (`arm.collections.active.assign(bone)` si existe)
  ([4.0 Python API](https://developer.blender.org/docs/release_notes/4.0/python_api/)).

---

## 7. Skinning en una frase por pieza

- El deform lo hace un `ArmatureModifier` sobre el objeto deformado, con `object` = armature y
  `use_vertex_groups` / `use_bone_envelopes` decidiendo el método
  ([ArmatureModifier](https://docs.blender.org/api/current/bpy.types.ArmatureModifier.html)).
- Los pesos viven en `object.vertex_groups`; se escriben con
  `group.add(index, weight, type)` donde `type ∈ {REPLACE, ADD, SUBTRACT}`
  ([VertexGroup](https://docs.blender.org/api/current/bpy.types.VertexGroup.html)).
- El nombre del vertex group **tiene que coincidir literalmente** con el nombre del `Bone`, y el bone
  tiene que tener `use_deform = True`.
- Solo los bones con *Deform* activo reciben pesos automáticos
  ([`bpy.ops.paint.weight_from_bones`](https://docs.blender.org/api/current/bpy.ops.paint.html)).

---

## 8. Constraints y drivers son evaluación, no datos

- Un `Constraint` no modifica `location`/`rotation_euler`: modifica el resultado evaluado. Leer
  `obj.location` después de un constraint devuelve el valor sin constraint. Lo evaluado se lee en
  `obj.evaluated_get(depsgraph).matrix_world` o en `pose_bone.matrix`.
- Todo constraint tiene `influence`, `mute`, `enabled`, `is_valid`, `error_location`,
  `error_rotation`, `owner_space`, `target_space`, `space_object`, `space_subtarget`
  ([Constraint](https://docs.blender.org/api/current/bpy.types.Constraint.html)).
- `owner_space` ∈ `{WORLD, CUSTOM, POSE, LOCAL_WITH_PARENT, LOCAL}`;
  `target_space` añade `LOCAL_OWNER_ORIENT`. Los defaults son `WORLD`: casi nunca es lo que quieres
  en un rig.
- Un `Driver` tiene `type` ∈ `{AVERAGE, SUM, SCRIPTED, MIN, MAX}`, `expression`,
  `is_simple_expression`, `is_valid`, `use_self`, `variables`
  ([Driver](https://docs.blender.org/api/current/bpy.types.Driver.html)).
- Cada `DriverVariable` tiene `type` ∈ `{SINGLE_PROP, TRANSFORMS, ROTATION_DIFF, LOC_DIFF, CONTEXT_PROP}`
  y `targets` ([DriverVariable](https://docs.blender.org/api/current/bpy.types.DriverVariable.html)).
- **Los drivers con expresión Python no se ejecutan por defecto**: dependen de la preferencia *Auto
  Run Python Scripts*, desactivada por seguridad
  ([manual](https://docs.blender.org/manual/en/latest/editors/preferences/save_load.html)). Las
  expresiones "simples" se evalúan sin el intérprete completo; las demás requieren Python, son más
  lentas y son un riesgo de seguridad
  ([manual](https://docs.blender.org/manual/en/latest/animation/drivers/introduction.html)).

---

## 9. Una simulación no es una función del frame

Rigid body, cloth, soft body y particles son **estado acumulado**. El resultado de un frame depende
del anterior. El manual lo dice de dos formas relevantes:

- La simulación solo se calcula para frames positivos entre *Start* y *End* del panel *Cache*,
  se hornee o no ([manual](https://docs.blender.org/manual/en/latest/physics/baking.html)).
- Hornear "asegura que el resultado de la simulación siga siendo exactamente el mismo cada vez"
  ([manual](https://docs.blender.org/manual/en/latest/physics/baking.html)).

De ahí la regla operativa: **para leer una simulación en el frame N hay que haber pasado por
`frame_start … N` en orden**, un `scene.frame_set(f)` por frame. Un salto directo devuelve datos
plausibles y equivocados, sin excepción ni aviso (`BKB-ANM-L3-011`).

Y la condición de existencia del rigid body: los objetos y constraints **solo cuentan si están en la
colección indicada en el campo *Collection* del panel *Rigid Body World***
([manual](https://docs.blender.org/manual/en/latest/physics/rigid_body/world.html)), es decir
`scene.rigidbody_world.collection`. `obj.rigid_body` no es `None` y aun así el objeto puede no
simular.

---

## 10. Tiempo

| Cosa | Dónde | Nota |
|---|---|---|
| fps | `scene.render.fps`, `scene.render.fps_base` | fps efectivo = `fps / fps_base`; 29.97 se expresa con `fps_base != 1.0` |
| frame actual | `scene.frame_current` | escribirlo **no** garantiza la reevaluación completa |
| salto de frame con evaluación | `scene.frame_set(frame, *, subframe=0.0)` | "Set scene frame updating all objects and view layers immediately" ([Scene](https://docs.blender.org/api/current/bpy.types.Scene.html)) |
| subframe | `scene.frame_subframe`, `scene.frame_float`, `scene.show_subframe` | motion blur y física fina |
| rango | `scene.frame_start`, `scene.frame_end`, `scene.frame_step` | si la animación se sale del rango, no se renderiza |
| rango de simulación de nodos | `scene.simulation_frame_start`, `scene.simulation_frame_end` | distinto del rango de escena |
| cache de simulación en playback | `object.use_simulation_cache` | |

**`frame_current = N` frente a `frame_set(N)`**: usa `frame_set` siempre que vayas a *leer* algo
evaluado después. Es la única de las dos que documenta actualizar objetos y view layers de inmediato.

---

## 11. Los cinco errores que lo rompen todo

1. Asignar `action` sin `action_slot` → la Action existe, tiene curvas, y el objeto no se mueve.
2. Usar `action.fcurves` → `AttributeError` en 5.x; en 4.5 funciona pero solo sobre el primer slot,
   así que produce datos silenciosamente incompletos en Actions multi-slot.
3. Insertar keyframes sin `frame=` → todos caen en `frame_current`, normalmente el 1.
4. Leer una simulación tras saltar de frame → valores incorrectos sin error.
5. Crear bones sin entrar en Edit Mode, o animar `Bone` en lugar de `pose.bones[...]` → jerarquía
   vacía o F-Curves que no afectan a nada.
