# L2 · Operativo

Las tareas del 80 % de los casos, con procedimiento y verificación. Todo el código asume
`import bpy` y que `L1-fundamentos.md` está leído. Verificado contra la API de **5.2**
(`docs.blender.org/api/current/`); las diferencias con 4.5 se marcan en línea.

---

## 0. Helper de compatibilidad (úsalo en todo el pack)

Estos tres helpers resuelven la rama 4.5/5.2 sin ramificar el resto del código. Son portables porque
`Action.layers`, `ActionLayers.new`, `ActionStrips.new` y `ActionKeyframeStrip.channelbag(slot, ensure=True)`
existen desde 4.4
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/),
[ActionKeyframeStrip](https://docs.blender.org/api/current/bpy.types.ActionKeyframeStrip.html)).

```python
def bkb_slot_for(anim_data, action, id_type, name):
    """Devuelve el slot asignado, creándolo/asignándolo si hace falta."""
    anim_data.action = action
    if anim_data.action_slot is None:
        suitable = list(anim_data.action_suitable_slots)
        anim_data.action_slot = suitable[0] if suitable else action.slots.new(id_type, name)
    return anim_data.action_slot


def bkb_channelbag(action, slot, *, ensure=True):
    """Channelbag del slot en la primera layer/strip. None si no existe y ensure=False."""
    layer = action.layers[0] if len(action.layers) else (action.layers.new("Layer") if ensure else None)
    if layer is None:
        return None
    strip = layer.strips[0] if len(layer.strips) else (layer.strips.new(type='KEYFRAME') if ensure else None)
    if strip is None:
        return None
    return strip.channelbag(slot, ensure=ensure)


def bkb_fcurve(action, slot, data_path, index=0, group_name=""):
    """Equivalente portable de channelbag.fcurves.ensure() (que es 5.0+)."""
    cb = bkb_channelbag(action, slot)
    fc = cb.fcurves.find(data_path, index=index)
    if fc is not None:
        return fc
    try:                                    # 5.0+: group_name
        return cb.fcurves.new(data_path, index=index, group_name=group_name)
    except TypeError:                       # 4.5: action_group
        return cb.fcurves.new(data_path, index=index, action_group=group_name)
```

`channelbag.fcurves.ensure(...)` y `anim_utils.action_ensure_channelbag_for_slot(...)` son
alternativas más cortas **pero solo desde 5.0**
([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)). Si `version_min`
de tu tarea es 5.0, úsalas.

---

## 1. Animar una propiedad de un objeto

### Camino recomendado: `keyframe_insert`

Crea Action, layer, strip, channelbag, slot **y** la asignación del slot
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)).

```python
obj = bpy.data.objects.get("BKB_Cube")
if obj is None:
    raise LookupError("expected object BKB_Cube")

for frame, z in ((1, 0.0), (24, 3.0), (48, 0.0)):
    obj.location.z = z
    obj.keyframe_insert("location", index=2, frame=frame, group="Object Transform")
```

Reglas:

- `frame=` **explícito**. El default `None` usa `scene.frame_current`
  ([bpy_struct](https://docs.blender.org/api/current/bpy.types.bpy_struct.html)).
- `index=` explícito. `-1` (default) keyea **todos** los componentes; casi nunca es lo que quieres.
- El valor se lee de la propiedad, así que hay que escribirla antes de cada inserción.

### Camino de construcción directa (sin tocar el objeto)

Cuando quieres curvas exactas sin depender del estado actual del objeto:

```python
action = bpy.data.actions.get("BKB_Action") or bpy.data.actions.new("BKB_Action")
ad = obj.animation_data or obj.animation_data_create()
slot = bkb_slot_for(ad, action, 'OBJECT', obj.name)

fc = bkb_fcurve(action, slot, "location", index=2, group_name="Object Transform")
for frame, value in ((1, 0.0), (24, 3.0), (48, 0.0)):
    fc.keyframe_points.insert(frame, value, options={'FAST'}).interpolation = 'BEZIER'
for fn in (fc.keyframe_points.sort, fc.keyframe_points.deduplicate,
           fc.keyframe_points.handles_recalc, fc.update):
    fn()
```

`options={'FAST'}` evita recalcular la curva en cada inserción; **obliga** a llamar después a
`sort()` y `handles_recalc()`. `options` admite además `REPLACE` (no añadir claves nuevas) y `NEEDED`
([FCurveKeyframePoints](https://docs.blender.org/api/current/bpy.types.FCurveKeyframePoints.html)).

### VERIFY

```python
ad = obj.animation_data
assert ad is not None and ad.action is not None, "no animation_data/action"
assert ad.action_slot is not None, "action assigned without slot -> object will not animate"

cb = bkb_channelbag(ad.action, ad.action_slot, ensure=False)
assert cb is not None, "no channelbag for assigned slot"
fc = cb.fcurves.find("location", index=2)
assert fc is not None, "missing F-Curve location[2]"
frames = sorted(round(kp.co[0], 4) for kp in fc.keyframe_points)
assert frames == [1.0, 24.0, 48.0], frames
assert bpy.context.scene.frame_start <= 1 and bpy.context.scene.frame_end >= 48
```

---

## 2. Leer y editar una Action existente

Nunca asumas que la Action tiene un solo slot: `action.slots` puede tener varios y el legacy
`action.fcurves` de 4.5 solo veía el primero. Recorre siempre la jerarquía completa.

```python
def bkb_iter_fcurves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    yield cb.slot, fc
```

Para el channelbag del slot realmente asignado a un ID, en 5.x hay atajo:
`bpy_extras.anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)`
([anim_utils](https://docs.blender.org/api/current/bpy_extras.anim_utils.html)).

Interpolación y extrapolación: `kp.interpolation` por clave (`fc.update()` después) y
`fc.extrapolation` ∈ `{CONSTANT, LINEAR}` para fuera del rango de claves
([FCurve](https://docs.blender.org/api/current/bpy.types.FCurve.html)).

---

## 3. Crear un armature con jerarquía

`edit_bones` solo es utilizable en Edit Mode; el operador de cambio de modo necesita contexto, así que
va con `temp_override` (`INV-02`).

```python
arm_data = bpy.data.armatures.new("BKB_Arm")
arm_obj = bpy.data.objects.new("BKB_Arm", arm_data)
bpy.context.scene.collection.objects.link(arm_obj)

with bpy.context.temp_override(object=arm_obj, active_object=arm_obj,
                               selected_objects=[arm_obj]):
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones
    lower = eb.new("Lower")
    lower.head, lower.tail, lower.roll = (0, 0, 0), (0, 0, 1), 0.0
    upper = eb.new("Upper")
    upper.head, upper.tail = lower.tail, (0, 0, 2)
    upper.parent = lower
    upper.use_connect = True                    # head sigue al tail del padre
    for b in (lower, upper):
        b.use_deform = True
        # 4.0+: un bone nuevo no entra en ninguna bone collection por sí solo
        if arm_data.collections.active is not None:
            arm_data.collections.active.assign(b)

    bpy.ops.object.mode_set(mode='OBJECT')
```

Notas verificadas: `edit_bones.new(name)` devuelve un `EditBone`
([ArmatureEditBones](https://docs.blender.org/api/current/bpy.types.ArmatureEditBones.html));
desde 4.0 un bone nuevo no entra en ninguna colección solo
([4.0 Python API](https://developer.blender.org/docs/release_notes/4.0/python_api/));
`use_connect` solo tiene efecto si hay `parent`; y `roll` se puede fijar por vector con
`EditBone.align_roll(vector)` o por matriz con `Bone.MatrixFromAxisRoll` /
`Bone.AxisRollFromMatrix` ([EditBone](https://docs.blender.org/api/current/bpy.types.EditBone.html),
[Bone](https://docs.blender.org/api/current/bpy.types.Bone.html)).

### Bone collections

```python
coll = arm_data.collections.get("BKB_Deform") or arm_data.collections.new("BKB_Deform")
coll.assign(arm_data.bones["Lower"])       # acepta Bone, PoseBone o EditBone
coll.is_visible = True
```

`BoneCollections.new(name, *, parent=None)`, `.remove(bone_collection)`,
`.move(from_index, to_index)`, `.active`, `.active_name`, `.active_index`, `.is_solo_active`; y
`BoneCollection.assign(bone)` / `.unassign(bone)` devuelven `bool`
([BoneCollections](https://docs.blender.org/api/current/bpy.types.BoneCollections.html),
[BoneCollection](https://docs.blender.org/api/current/bpy.types.BoneCollection.html)).
**No existen `Armature.layers` ni bone groups**: eliminados en 4.0
([4.0 Python API](https://developer.blender.org/docs/release_notes/4.0/python_api/)).

### VERIFY

```python
assert arm_obj.type == 'ARMATURE'
bones = arm_data.bones
assert {"Lower", "Upper"} <= set(bones.keys())
assert bones["Upper"].parent is bones["Lower"]
assert all(b.use_deform for b in bones)
assert arm_data.is_editmode is False
```

---

## 4. Skinning: armature + vertex groups + pesos

### Por API de datos (preferido)

```python
mod = mesh_obj.modifiers.get("BKB_Armature") or mesh_obj.modifiers.new("BKB_Armature", 'ARMATURE')
mod.object, mod.use_vertex_groups, mod.use_bone_envelopes = arm_obj, True, False

for bone in (b for b in arm_data.bones if b.use_deform):
    mesh_obj.vertex_groups.get(bone.name) or mesh_obj.vertex_groups.new(name=bone.name)

vg = mesh_obj.vertex_groups["Lower"]
vg.add([v.index for v in mesh_obj.data.vertices if v.co.z < 1.0], 1.0, 'REPLACE')
```

`VertexGroup.add(index, weight, type)` con `type ∈ {REPLACE, ADD, SUBTRACT}`
([VertexGroup](https://docs.blender.org/api/current/bpy.types.VertexGroup.html)).
El emparejamiento bone↔group es **por nombre literal**.

### Pesos automáticos

Dos rutas, las dos operadores con requisito de contexto:

| Operador | Requisito | Nota |
|---|---|---|
| `bpy.ops.object.parent_set(type='ARMATURE_AUTO')` | Object Mode, mesh seleccionado, armature activo | crea el modifier, los grupos y los pesos ([bpy.ops.object](https://docs.blender.org/api/current/bpy.ops.object.html)) |
| `bpy.ops.paint.weight_from_bones(type='AUTOMATIC'\|'ENVELOPES')` | Weight Paint Mode | usa solo bones con *Deform* activo ([bpy.ops.paint](https://docs.blender.org/api/current/bpy.ops.paint.html)) |

`parent_set` acepta `type ∈ {OBJECT, ARMATURE, ARMATURE_NAME, ARMATURE_AUTO, ARMATURE_ENVELOPE, BONE, BONE_RELATIVE, CURVE, FOLLOW, PATH_CONST, LATTICE, VERTEX, VERTEX_TRI}`
y `xmirror` para simetría en X; `bpy.ops.object.vertex_group_normalize_all(group_select_mode=..., lock_active=True)`
normaliza a suma 1.0 por vértice
([bpy.ops.object](https://docs.blender.org/api/current/bpy.ops.object.html)). `ARMATURE_AUTO`
sobrescribe los grupos existentes: destructivo respecto a pesos previos (`INV-06`).

### VERIFY — todo vértice deformable tiene peso

```python
deform_ids = {mesh_obj.vertex_groups[b.name].index
              for b in arm_data.bones if b.use_deform and b.name in mesh_obj.vertex_groups}
unweighted = [v.index for v in mesh_obj.data.vertices
              if sum(g.weight for g in v.groups if g.group in deform_ids) <= 0.0]
assert not unweighted, f"{len(unweighted)} vertices with zero deform weight: {unweighted[:10]}"
assert mod.object is arm_obj and mod.use_vertex_groups
```

Un vértice sin peso no se queda quieto: se queda en espacio de objeto mientras el resto se deforma.
Es el síntoma clásico de "la malla se estira hacia el origen".

---

## 5. Constraints

Siempre por API de datos: `object.constraints.new(type)` o `pose_bone.constraints.new(type)`
([ObjectConstraints](https://docs.blender.org/api/current/bpy.types.ObjectConstraints.html),
[PoseBoneConstraints](https://docs.blender.org/api/current/bpy.types.PoseBoneConstraints.html)).

```python
pb = arm_obj.pose.bones["Upper"]
con = next((c for c in pb.constraints if c.name == "BKB_CopyRot"), None)
if con is None:
    con = pb.constraints.new('COPY_ROTATION')
    con.name = "BKB_CopyRot"
con.target = ctrl_obj
con.owner_space = 'LOCAL'          # el default WORLD casi nunca sirve en un rig
con.target_space = 'LOCAL'
con.influence = 1.0
```

- `owner_space` ∈ `{WORLD, CUSTOM, POSE, LOCAL_WITH_PARENT, LOCAL}`; `target_space` añade
  `LOCAL_OWNER_ORIENT` ([Constraint](https://docs.blender.org/api/current/bpy.types.Constraint.html)).
  Con `CUSTOM` hay que rellenar `space_object` y opcionalmente `space_subtarget`.
- Cuando el target es un armature, el hueso va en `con.subtarget` (string), no en `target`.
- `constraints.move(from_index, to_index)` reordena; el orden **es** el orden de evaluación (L3).

### VERIFY

```python
assert con.is_valid, (con.name, con.type)          # settings válidos y evaluable
assert con.error_location < 1e-3 or con.type not in {'IK'}
assert con.owner_space == 'LOCAL' and con.target_space == 'LOCAL'
```

`Constraint.is_valid` es de solo lectura y significa "tiene ajustes válidos y puede evaluarse"
([Constraint](https://docs.blender.org/api/current/bpy.types.Constraint.html)): es la aserción más
barata contra un target sin rellenar.

---

## 6. IK

```python
ik = pb_tip.constraints.new('IK')      # bpy.types.KinematicConstraint
ik.target = ik_target_obj
ik.chain_count = 2                     # 0 = toda la cadena hasta la raíz: casi nunca lo deseado
ik.pole_target, ik.pole_angle = pole_obj, 0.0
ik.use_tail, ik.use_stretch = True, False
ik.iterations, ik.weight = 500, 1.0
```

Propiedades verificadas de `KinematicConstraint`: `chain_count`, `iterations`, `pole_target`,
`pole_subtarget`, `pole_angle`, `use_tail`, `use_stretch`, `use_location`, `use_rotation`, `weight`,
`orient_weight`, `distance`, `limit_mode`, `reference_axis`, `ik_type`, `lock_location_*`,
`lock_rotation_*`
([KinematicConstraint](https://docs.blender.org/api/current/bpy.types.KinematicConstraint.html)).

Los límites por hueso están en el `PoseBone`, no en el constraint: `ik_stiffness_x/y/z`,
`use_ik_limit_x/y/z`, `ik_min_*`, `ik_max_*`, `lock_ik_*`, `ik_stretch`, y el read-only
`is_in_ik_chain` ([PoseBone](https://docs.blender.org/api/current/bpy.types.PoseBone.html)).

### VERIFY

```python
chain = [pb_tip]
while len(chain) < ik.chain_count and chain[-1].parent:
    chain.append(chain[-1].parent)
assert len(chain) == ik.chain_count, "IK chain shorter than chain_count"
assert all(b.is_in_ik_chain for b in chain)
assert ik.target is not None and ik.target is not arm_obj, "IK target inside the same rig -> cycle"
```

Si `ik.target` es un hueso del **mismo** armature sin un hueso raíz desconectado de la cadena, tienes
una dependencia cíclica. El diagnóstico está en L3.

---

## 7. Drivers

Regla: **driver tipado antes que expresión**. `TRANSFORMS`, `LOC_DIFF` y `ROTATION_DIFF` cubren la
mayoría de los casos y no dependen de *Auto Run Python Scripts*
([manual](https://docs.blender.org/manual/en/latest/editors/preferences/save_load.html)).

```python
fcs = obj.driver_add('modifiers["BKB_Bevel"].width')   # lista si index=-1
fc = fcs[0] if isinstance(fcs, list) else fcs
drv = fc.driver
drv.type = 'AVERAGE'                    # AVERAGE | SUM | SCRIPTED | MIN | MAX

var = drv.variables.new()
var.name, var.type = "ctrl_z", 'TRANSFORMS'
tgt = var.targets[0]
tgt.id = ctrl_obj
tgt.transform_type, tgt.transform_space = 'LOC_Z', 'LOCAL_SPACE'
```

- `driver_add(path, index=-1)` y `driver_remove(path, index=-1)` están en `bpy_struct`; con
  `index=-1` devuelven **lista**
  ([bpy_struct](https://docs.blender.org/api/current/bpy.types.bpy_struct.html)).
  `ChannelDriverVariables.new()` no toma argumentos
  ([ChannelDriverVariables](https://docs.blender.org/api/current/bpy.types.ChannelDriverVariables.html)).
- `DriverTarget`: `id`, `id_type`, `data_path`, `bone_target`, `transform_type`, `transform_space`,
  `rotation_mode`, `context_property`, `fallback_value`, `use_fallback_value`, `is_fallback_used`
  ([DriverTarget](https://docs.blender.org/api/current/bpy.types.DriverTarget.html)). Para
  `SINGLE_PROP` rellena `tgt.id` **y** `tgt.data_path`.
- Si necesitas `SCRIPTED`, comprueba `drv.is_simple_expression`: `True` = se evalúa sin el intérprete
  Python completo ([Driver](https://docs.blender.org/api/current/bpy.types.Driver.html),
  [manual](https://docs.blender.org/manual/en/latest/animation/drivers/introduction.html)). `False` =
  no funcionará en un fichero abierto sin *Auto Run*: decláralo en el REPORT y **no habilites la
  preferencia** (`GOV-005` §5).

### VERIFY

```python
assert fc.driver is not None and fc.driver.is_valid, "driver marked invalid"
assert len(fc.driver.variables) == 1
assert fc.driver.variables[0].targets[0].id is ctrl_obj
if fc.driver.type == 'SCRIPTED':
    assert fc.driver.is_simple_expression, "scripted driver needs Auto Run Python Scripts"
```

`Driver.is_valid` significa "el driver no pudo evaluarse en el pasado, así que debe saltarse"
([Driver](https://docs.blender.org/api/current/bpy.types.Driver.html)): un `False` ahí es un fallo,
no un aviso.

---

## 8. Rigid body

Dos condiciones independientes: que el objeto tenga `rigid_body` **y** que esté en la colección del
mundo. La segunda es la que se olvida
([manual](https://docs.blender.org/manual/en/latest/physics/rigid_body/world.html)).

```python
scene = bpy.context.scene
if scene.rigidbody_world is None:
    with bpy.context.temp_override(scene=scene):
        bpy.ops.rigidbody.world_add()
rbw = scene.rigidbody_world
if rbw.collection is None:
    rbw.collection = bpy.data.collections.new("BKB_RigidBodyWorld")

for obj, kind in ((cube, 'ACTIVE'), (floor, 'PASSIVE')):
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        bpy.ops.rigidbody.object_add(type=kind)
    if obj.name not in rbw.collection.objects:
        rbw.collection.objects.link(obj)
    obj.rigid_body.collision_shape = 'CONVEX_HULL'   # MESH es caro y menos estable
```

- `obj.rigid_body` es read-only: solo se crea con `bpy.ops.rigidbody.object_add(type=...)` /
  `objects_add(type=...)`, que requieren objeto activo
  ([bpy.ops.rigidbody](https://docs.blender.org/api/current/bpy.ops.rigidbody.html),
  [Object](https://docs.blender.org/api/current/bpy.types.Object.html)). Excepción legítima a
  `INV-02`: operador + `temp_override`.
- `RigidBodyObject`: `type`, `mass`, `friction`, `restitution`, `collision_shape`,
  `collision_margin`, `use_margin`, `collision_collections`, `kinematic`, `linear_damping`,
  `angular_damping`, `use_deactivation`, `use_start_deactivated`, `mesh_source`, `use_deform`
  ([RigidBodyObject](https://docs.blender.org/api/current/bpy.types.RigidBodyObject.html)).
  `RigidBodyWorld`: `collection`, `constraints`, `enabled`, `point_cache`, `solver_iterations`,
  `substeps_per_frame`, `time_scale`, `use_split_impulse`, `effector_weights`, `convex_sweep_test()`
  ([RigidBodyWorld](https://docs.blender.org/api/current/bpy.types.RigidBodyWorld.html)).

### VERIFY

```python
rbw = bpy.context.scene.rigidbody_world
assert rbw is not None and rbw.collection is not None
assert cube.rigid_body is not None and cube.rigid_body.type == 'ACTIVE'
assert cube.name in rbw.collection.objects, "rigid body outside the world collection -> no simulation"
assert rbw.point_cache.frame_start <= bpy.context.scene.frame_start
```

---

## 9. Cloth, soft body y colisiones

Al contrario que rigid body, cloth y soft body **sí** se crean por API de datos (modificador):

```python
cloth = mesh_obj.modifiers.get("BKB_Cloth") or mesh_obj.modifiers.new("BKB_Cloth", 'CLOTH')
cloth.settings.quality, cloth.settings.mass = 5, 0.3
cloth.settings.vertex_group_mass = "BKB_Pin"          # pinning por vertex group
cloth.collision_settings.use_self_collision = True
```

Campos relevantes de `ClothSettings`: `quality`, `mass`, `air_damping`, `bending_model`,
`tension_stiffness`, `compression_stiffness`, `shear_stiffness`, `bending_stiffness`,
`vertex_group_mass`, `vertex_group_bending`, `vertex_group_shrink`, `use_pressure`,
`uniform_pressure_force`, `use_internal_springs`, `use_sewing_springs`, `effector_weights`,
`time_scale` ([ClothSettings](https://docs.blender.org/api/current/bpy.types.ClothSettings.html)).
Soft body: `SoftBodySettings` (`use_goal`, `goal_default`, `vertex_group_goal`, `mass`, `pull`,
`push`, `bend`, `use_self_collision`, `collision_collection`, `step_min`, `step_max`,
`error_threshold`)
([SoftBodySettings](https://docs.blender.org/api/current/bpy.types.SoftBodySettings.html)).

El colisionador es el **otro** objeto, con modificador `'COLLISION'` y ajustes en
`CollisionSettings` (`thickness_outer`, `thickness_inner`, `damping`, `cloth_friction`,
`use_particle_kill`, `use_culling`, `use_normal`, `absorption`, `permeability`, `stickiness`)
([CollisionSettings](https://docs.blender.org/api/current/bpy.types.CollisionSettings.html)).
Sin colisionador la tela atraviesa el suelo y no hay error.

Criterio de elección: **particles solo para lo que Geometry Nodes no cubre**. Para scatter,
distribución y efectos deterministas, Geometry Nodes (pack `20-geometry-nodes`).

---

## 10. Evaluar y leer una simulación

```python
scene = bpy.context.scene
for f in range(scene.frame_start, 61):
    scene.frame_set(f)                # obligatorio: estado acumulado

mw = cube.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
```

`Scene.frame_set(frame, *, subframe=0.0)` es la única de las dos vías documentada como
"actualizando todos los objetos y view layers de inmediato"
([Scene](https://docs.blender.org/api/current/bpy.types.Scene.html)); escribir `frame_current` no lo
garantiza. La simulación solo se calcula entre *Start* y *End* del *Cache*
([manual](https://docs.blender.org/manual/en/latest/physics/baking.html)). Coste: `GOV-005` avisa a
100 frames de simulación y bloquea a 500; declara el rango antes.

---

## 11. Hornear

| Objetivo | Herramienta | Requisito |
|---|---|---|
| Rigid body → keyframes | `bpy.ops.rigidbody.bake_to_keyframes(frame_start, frame_end, step)` | Object Mode, objetos rigid body seleccionados ([bpy.ops.rigidbody](https://docs.blender.org/api/current/bpy.ops.rigidbody.html)) |
| Transformaciones/pose → Action | `bpy.ops.nla.bake(...)` o `bpy_extras.anim_utils.bake_action(...)` | ver L4 |
| Point cache de cualquier física | `bpy.ops.ptcache.bake(bake=True)`, `bake_all`, `free_bake`, `free_bake_all`, `bake_from_cache` | Object Mode ([bpy.ops.ptcache](https://docs.blender.org/api/current/bpy.ops.ptcache.html)) |

```python
with bpy.context.temp_override(object=cube, active_object=cube, selected_objects=[cube]):
    bpy.ops.rigidbody.bake_to_keyframes(frame_start=1, frame_end=60, step=1)
```

Después del bake el objeto tiene una Action con keys de `location`/`rotation_*` **y sigue teniendo**
`rigid_body`: decide explícitamente si lo desactivas (`obj.rigid_body.kinematic = True` o
`bpy.ops.rigidbody.object_remove`) o la simulación volverá a pisar la animación. Es destructivo
respecto a la animación previa → snapshot antes (`INV-06`).

Hornear "asegura que el resultado de la simulación siga siendo exactamente el mismo cada vez" y
protege la cache hasta *Delete Bake*
([manual](https://docs.blender.org/manual/en/latest/physics/baking.html)): de ahí que un bake sea
obligatorio antes de renderizar una simulación (`BKB-ANM-L4-013`).

### VERIFY del bake

```python
ad = cube.animation_data
assert ad and ad.action and ad.action_slot
cb = bkb_channelbag(ad.action, ad.action_slot, ensure=False)
fc = cb.fcurves.find("location", index=2)
assert fc is not None
got = sorted(round(kp.co[0]) for kp in fc.keyframe_points)
assert got == list(range(1, 61)), f"expected 60 keys, got {len(got)}"
```

---

## 12. NLA en su versión mínima

```python
ad = obj.animation_data or obj.animation_data_create()
track = ad.nla_tracks.new()                       # new(*, prev=None)
strip = track.strips.new("BKB_Walk", 1, action)   # new(name, start, action)
strip.blend_type, strip.influence, strip.extrapolation = 'REPLACE', 1.0, 'HOLD'
```

`NlaTracks.new(*, prev=None)`, `NlaStrips.new(name, start, action)`
([NlaTracks](https://docs.blender.org/api/current/bpy.types.NlaTracks.html),
[NlaStrips](https://docs.blender.org/api/current/bpy.types.NlaStrips.html)).

`NlaStrip` tiene su propio slot: `action_slot`, `action_slot_handle`, `action_suitable_slots`,
`last_slot_identifier`, además de `blend_in`, `blend_out`, `use_auto_blend`, `influence`,
`use_animated_influence`, `strip_time`, `use_animated_time`, `repeat`, `scale`, `use_sync_length`
([NlaStrip](https://docs.blender.org/api/current/bpy.types.NlaStrip.html)). Al asignar la Action a un
strip Blender **sí** autoasigna el primer slot compatible
([4.4 Python API](https://developer.blender.org/docs/release_notes/4.4/python_api/)); verifica igual.

Usa **una sola Action** si el resultado es una única línea de tiempo que nadie va a recombinar. Usa
NLA para mezclar ciclos independientes, capas aditivas o reutilizar una Action con distinta
influencia. `influence` solo se respeta según `use_animated_influence` (ver L3).

### VERIFY

```python
assert strip.action is action
assert strip.action_slot is not None
assert abs(strip.frame_start - 1) < 1e-4
assert ad.use_nla is True
```
