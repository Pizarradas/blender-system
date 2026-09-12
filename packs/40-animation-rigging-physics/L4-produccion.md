# L4 · Producción

Cómo entregar animación, rigs y simulaciones de forma repetible: headless, con presupuesto declarado,
horneado determinista y verificación cerrada. Verificado contra **5.2**; diferencias con 4.5 en línea.

---

## 1. Presupuesto antes de ejecutar

`GOV-005` fija umbrales que este pack aplica literalmente:

| Magnitud | Aviso | Bloqueo |
|---|---|---|
| Frames a renderizar | 50 | 500 |
| Frames de simulación a hornear | 100 | 500 |

Calcula y declara el coste **antes** de la primera mutación:

```python
scene = bpy.context.scene
frames = scene.frame_end - scene.frame_start + 1
sim = 0
if scene.rigidbody_world is not None:
    pc = scene.rigidbody_world.point_cache
    sim = pc.frame_end - pc.frame_start + 1
print(f"PLAN: render_frames={frames} sim_frames={sim} fps={scene.render.fps}")
if sim > 500 or frames > 500:
    raise RuntimeError("over GOV-005 hard limit: ask the user before proceeding")
```

Un bake de 500 frames de rigid body con 200 objetos no es una operación "rápida" en ningún equipo: el
número de frames es solo una de las dos dimensiones, la otra es el número de cuerpos y los
`substeps_per_frame` del mundo
([RigidBodyWorld](https://docs.blender.org/api/current/bpy.types.RigidBodyWorld.html)).

---

## 2. Rango de escena y fps

Regla dura de `V-ANIM`: si hay keyframes fuera de `[frame_start, frame_end]`, no se van a renderizar y
el entregable está mal. Compruébalo siempre al final, no al principio:

```python
def bkb_key_range(action):
    lo, hi = None, None
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    for kp in fc.keyframe_points:
                        f = kp.co[0]
                        lo = f if lo is None else min(lo, f)
                        hi = f if hi is None else max(hi, f)
    return lo, hi

lo, hi = bkb_key_range(obj.animation_data.action)
scene = bpy.context.scene
assert lo is not None, "action has no keyframes"
assert scene.frame_start <= lo and hi <= scene.frame_end, (lo, hi, scene.frame_start, scene.frame_end)
```

`Action.frame_range` y `Action.curve_frame_range` dan lo mismo con menos código, pero
`curve_frame_range` ignora `use_frame_range` / `frame_start` / `frame_end` manuales de la Action
([Action](https://docs.blender.org/api/current/bpy.types.Action.html)). Si la Action tiene rango
manual activado, el rango efectivo es `frame_range`, no el de las curvas: verifica los dos y
explícalo en el REPORT.

fps: `scene.render.fps` y `scene.render.fps_base`. Cambiar fps **no** reescala keyframes; la animación
pasa a durar otra cosa en segundos. Si el requisito del usuario está en segundos, convierte
explícitamente y déjalo escrito:

```python
fps = scene.render.fps / scene.render.fps_base
frame_for = lambda seconds: round(scene.frame_start + seconds * fps)
```

---

## 3. Bake canónico de transformaciones y pose

Dos herramientas, con criterios distintos:

| Herramienta | Requiere contexto | Cuándo |
|---|---|---|
| `bpy_extras.anim_utils.bake_action(obj, *, action, frames, bake_options)` | no | preferida en headless: recibe la lista exacta de frames |
| `bpy.ops.nla.bake(...)` | sí (objeto activo/seleccionado) | cuando ya se opera desde la UI o hace falta su comportamiento exacto |

```python
from bpy_extras import anim_utils

scene = bpy.context.scene
frames = list(range(scene.frame_start, scene.frame_end + 1))
opts = anim_utils.BakeOptions(
    True,   # only_selected
    True,   # do_pose
    True,   # do_object
    False,  # do_visual_keying
    False,  # do_constraint_clear
    False,  # do_parents_clear
    True,   # do_clean
    True,   # do_location
    True,   # do_rotation
    True,   # do_scale
    False,  # do_bbone
    False,  # do_custom_props
)
baked = anim_utils.bake_action(arm_obj, action=None, frames=frames, bake_options=opts)
```

`BakeOptions` es una estructura de doce booleanos **posicionales** en ese orden
(`only_selected, do_pose, do_object, do_visual_keying, do_constraint_clear, do_parents_clear,
do_clean, do_location, do_rotation, do_scale, do_bbone, do_custom_props`)
([anim_utils](https://docs.blender.org/api/current/bpy_extras.anim_utils.html)). Pasarlos en otro
orden compila pero hornea otra cosa: escríbelos con comentario, como arriba.

Con `action=None` se crea una Action nueva; pasar una Action existente **añade** claves sobre ella.
Para varios objetos en una sola pasada: `bake_action_objects(object_action_pairs, *, frames, bake_options)`.
Las variantes `*_iter` devuelven generadores para hornear por lotes sin construir toda la lista
([anim_utils](https://docs.blender.org/api/current/bpy_extras.anim_utils.html)).

Alternativa por operador, con firma completa verificada
([bpy.ops.nla](https://docs.blender.org/api/current/bpy.ops.nla.html)):

```python
with bpy.context.temp_override(object=arm_obj, active_object=arm_obj,
                               selected_objects=[arm_obj]):
    bpy.ops.nla.bake(frame_start=1, frame_end=250, step=1, only_selected=True,
                     visual_keying=False, clear_constraints=False, clear_parents=False,
                     use_current_action=False, clean_curves=False,
                     bake_types={'POSE'},
                     channel_types={'LOCATION', 'ROTATION', 'SCALE', 'BBONE', 'PROPS'})
```

`do_visual_keying` / `visual_keying` es lo que hornea el resultado **con** constraints aplicados; sin
él, hornear una pose gobernada por constraints y luego borrarlos cambia el resultado. Si el objetivo
es "congelar" un rig, va `do_visual_keying=True` **y** `do_constraint_clear=True`, en ese orden
conceptual.

---

## 4. Bake de simulación

Secuencia determinista completa para rigid body:

```python
scene = bpy.context.scene
rbw = scene.rigidbody_world
pc = rbw.point_cache
pc.frame_start, pc.frame_end, pc.frame_step = scene.frame_start, scene.frame_end, 1

with bpy.context.temp_override(scene=scene, point_cache=pc):
    if pc.is_baked:
        bpy.ops.ptcache.free_bake()
    bpy.ops.ptcache.bake(bake=True)

assert pc.is_baked and not pc.is_outdated
```

`bpy.ops.ptcache.bake(*, bake=False)` — ojo al default `False` — junto con `bake_all(*, bake=True)`,
`bake_from_cache()`, `free_bake()`, `free_bake_all()`, `add()` y `remove()`
([bpy.ops.ptcache](https://docs.blender.org/api/current/bpy.ops.ptcache.html)). Estos operadores
actúan sobre el point cache del contexto; el override concreto que necesitan no está documentado en la
referencia de operadores, así que si `bake()` no encuentra contexto la alternativa robusta en headless
es `bpy.ops.ptcache.bake_all(bake=True)`, que opera sobre toda la escena y no depende de qué panel de
física esté activo. Trata el `point_cache=pc` del `temp_override` como conveniencia, no como contrato.

Condiciones no negociables, todas del manual
([baking](https://docs.blender.org/manual/en/latest/physics/baking.html),
[rigid body world](https://docs.blender.org/manual/en/latest/physics/rigid_body/world.html)):

- **Object Mode** para hornear.
- `frame_step` a 1: un *Cache Step* mayor produce un resultado distinto del original.
- El `.blend` guardado si se quiere *Disk Cache* (`blendcache_[filename]`, ficheros
  `name_frame_index.bphys`); si no, la cache va a memoria y puede perderse.
- Con varios sistemas de física en un mismo objeto, cada uno necesita su **Cache Name**
  (`PointCache.name`) o se pisan los ficheros.
- La simulación solo se calcula para frames positivos entre *Start* y *End* del cache, se hornee o no.

Si el entregable es un `.blend` para otra persona o para una granja de render, hornear no es opcional:
es lo que garantiza que "el resultado de la simulación siga siendo exactamente el mismo cada vez".

Cuando el destino es un motor externo o un pipeline sin física, convierte a keyframes:

```python
with bpy.context.temp_override(object=cube, active_object=cube, selected_objects=[cube]):
    bpy.ops.rigidbody.bake_to_keyframes(frame_start=scene.frame_start,
                                        frame_end=scene.frame_end, step=1)
cube.rigid_body.kinematic = True     # o rigidbody.object_remove: si no, la sim vuelve a pisar
```

---

## 5. Headless: qué falla y cómo evitarlo

En `blender --background --python script.py` no hay ventana, no hay área de 3D View y muchos
operadores no encuentran contexto. Consecuencias:

- Todo operador va con `temp_override` explícito (`INV-02`, `INV-12`). Los inevitables de este pack
  son: `object.mode_set`, `rigidbody.*`, `ptcache.*`, `nla.*`, `paint.weight_from_bones`,
  `object.parent_set`.
- `bpy.context.scene.frame_set(f)` sí funciona sin UI y es la vía documentada para forzar
  actualización ([Scene](https://docs.blender.org/api/current/bpy.types.Scene.html)).
- Para leer resultados, `obj.evaluated_get(bpy.context.evaluated_depsgraph_get())`.
- *Auto Run Python Scripts* sigue siendo una preferencia de usuario: en headless se controla con
  `--enable-autoexec` / `--disable-autoexec` en la línea de comandos, no editando preferencias desde
  el script. Los drivers `SCRIPTED` no simples fallan si no está habilitado
  ([manual](https://docs.blender.org/manual/en/latest/editors/preferences/save_load.html)).
- Guarda con `bpy.ops.wm.save_as_mainfile(filepath=...)` **antes** de hornear si quieres *Disk Cache*.

Plantilla de script de entrega:

```python
import bpy, sys

def main():
    scene = bpy.context.scene
    print(f"VERSION {bpy.app.version_string}")            # INV-01
    assert bpy.app.version >= (4, 5, 0), bpy.app.version
    snapshot = {o.name: o.matrix_world.copy() for o in scene.objects}   # INV-06
    try:
        build()          # mutaciones, todas idempotentes y con prefijo BKB_
        verify()         # aserciones de V-ANIM
    except Exception:
        for name, mw in snapshot.items():
            if name in scene.objects:
                scene.objects[name].matrix_world = mw
        raise
    print("REPORT ok")

if __name__ == "__main__":
    main()
```

---

## 6. Checklist de entrega (V-ANIM aplicado)

Ejecuta todo esto antes de dar por terminada cualquier tarea del pack:

```python
def bkb_verify_anim(scene, objs, armatures):
    problems = []

    for obj in objs:                                    # 1. Action + slot
        ad = obj.animation_data
        if ad and ad.action and ad.action_slot is None:
            problems.append(f"{obj.name}: action assigned without slot")

    for obj in objs:                                    # 2. rango de escena
        ad = obj.animation_data
        if ad and ad.action:
            lo, hi = ad.action.curve_frame_range
            if lo < scene.frame_start or hi > scene.frame_end:
                problems.append(f"{obj.name}: keys {lo}-{hi} outside scene range")

    for arm in armatures:                               # 3. bones y constraints
        for b in arm.data.bones:
            if b.parent is None and len(arm.data.bones) > 1 and not b.children:
                problems.append(f"{arm.name}/{b.name}: orphan bone")
        for pb in arm.pose.bones:
            for con in pb.constraints:
                if not con.is_valid:
                    problems.append(f"{arm.name}/{pb.name}/{con.name}: invalid constraint")

    for obj in objs:                                    # 4. drivers
        ad = obj.animation_data
        for fc in (ad.drivers if ad else []):
            if not fc.driver.is_valid:
                problems.append(f"{obj.name}: invalid driver on {fc.data_path}")
            if fc.driver.type == 'SCRIPTED' and not fc.driver.is_simple_expression:
                problems.append(f"{obj.name}: {fc.data_path} needs Auto Run Python Scripts")

    for obj in objs:                                    # 5. skinning
        mods = [m for m in obj.modifiers if m.type == 'ARMATURE' and m.object]
        if mods and obj.type == 'MESH':
            ids = {obj.vertex_groups[b.name].index
                   for m in mods for b in m.object.data.bones
                   if b.use_deform and b.name in obj.vertex_groups}
            bad = sum(1 for v in obj.data.vertices
                      if sum(g.weight for g in v.groups if g.group in ids) <= 0.0)
            if bad:
                problems.append(f"{obj.name}: {bad} vertices with zero deform weight")

    if scene.rigidbody_world:                           # 6. física
        rbw = scene.rigidbody_world
        if rbw.collection is None:
            problems.append("rigidbody_world without collection")
        else:
            for obj in objs:
                if obj.rigid_body and obj.name not in rbw.collection.objects:
                    problems.append(f"{obj.name}: rigid body outside world collection")
        if rbw.point_cache.frame_step != 1:
            problems.append("point cache step != 1: non-deterministic bake")

    return problems
```

`Action.curve_frame_range`, `Constraint.is_valid`, `Driver.is_valid`,
`Driver.is_simple_expression`, `Bone.use_deform` y `RigidBodyWorld.collection` son todas propiedades
documentadas ([Action](https://docs.blender.org/api/current/bpy.types.Action.html),
[Constraint](https://docs.blender.org/api/current/bpy.types.Constraint.html),
[Driver](https://docs.blender.org/api/current/bpy.types.Driver.html),
[Bone](https://docs.blender.org/api/current/bpy.types.Bone.html),
[RigidBodyWorld](https://docs.blender.org/api/current/bpy.types.RigidBodyWorld.html)).

Además, en el REPORT final declara siempre:

1. Versión de Blender detectada y rama de la API de Action usada (4.5 legacy o 5.x slotted).
2. Frames de render y de simulación consumidos frente al presupuesto de `GOV-005`.
3. Si algo depende de *Auto Run Python Scripts* o de `driver_namespace`.
4. Si el bake es determinista (`frame_step == 1`, `is_baked`, `.blend` guardado).
5. Qué quedó marcado `experimental` o sin verificar.

---

## 7. Interoperabilidad y exportación

Lo que sobrevive a un export y lo que no, en la práctica de este pack:

- **Sobrevive**: keyframes de `location` / `rotation_*` / `scale`, jerarquía de bones, vertex groups y
  pesos.
- **No sobrevive tal cual**: constraints, drivers, NLA con blending complejo, custom shapes, bendy
  bones, cualquier simulación no horneada.

Por eso la regla de entrega para destinos externos es: **hornear a keyframes y verificar el resultado
horneado**, no el rig. Un rig correcto que exporta mal sigue siendo una entrega fallida.

Las bone collections sustituyeron a armature layers y bone groups en 4.0 y estos se eliminaron con
todas sus propiedades y métodos
([4.0 Python API](https://developer.blender.org/docs/release_notes/4.0/python_api/),
[manual](https://docs.blender.org/manual/en/latest/animation/armatures/bones/bone_collections.html)):
cualquier script heredado que lea `armature.layers` falla en 4.5 y en 5.2 por igual. Lo mismo con
`Action.fcurves`, `Action.groups` e `Action.id_root`, eliminados en 5.0
([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)). Si recibes
código de terceros, mígralo antes de ejecutarlo: en 5.2 no lanza `AttributeError` en todos los casos,
a veces simplemente anima nada.
