# AGENTS.md — Pack ANM: Animación, rigging y física

> Fichero de **routing**, no de contenido. El detalle está en `L1..L4`.

## Cuándo cargar este pack

La petición menciona: keyframes, `Action`, action slot, F-Curve, `data_path`, interpolación, NLA,
armature, bone, pose, rig, IK, constraint, driver, vertex group, pesos, skinning, rigid body, cloth,
soft body, particles como simulación, force field, collision, bake de simulación, point cache, fps,
motion blur, rango de frames, o "haz que esto se mueva / caiga / se deforme con el tiempo".

## Cuándo NO cargarlo

| Confusión | Pack correcto |
|---|---|
| "Anima este material" → es un keyframe sobre una propiedad de material, pero el resto (nodos, salida) | `30-shading-render` + este pack para el keyframe |
| Scatter, instancing, deformación procedural sin tiempo | `20-geometry-nodes` |
| Simulation Zones de Geometry Nodes | `20-geometry-nodes` (aquí solo la frontera: fps, cache, `simulation_frame_start`) |
| Topología para que deforme bien (loops, retopo) | `10-modeling` |
| Renderizar la secuencia ya animada | `30-shading-render` |
| Contexto, modos, `temp_override`, data-blocks | `00-core` (prerrequisito) |

## Modelo mental en cinco líneas

1. La animación vive en `ID.animation_data` (`AnimData`), no en el objeto: `animation_data.action` +
   `animation_data.action_slot`.
2. Desde 4.4 una `Action` es **layered**: `Action.slots` → `Action.layers[0].strips[0]` →
   `strip.channelbag(slot)` → `channelbag.fcurves`. **`Action.fcurves` no existe en 5.x.**
3. Un rig son tres vistas del mismo hueso: `EditBone` (reposo, solo Edit Mode), `Bone` (reposo,
   evaluado), `PoseBone` (transformación animada + constraints).
4. Los constraints y drivers no son datos: son **evaluación**. El depsgraph decide el orden y un ciclo
   lo rompe todo en silencio.
5. Una simulación no es una función de `frame`: es un estado acumulado. Saltar a un frame sin haber
   evaluado los anteriores da un resultado incorrecto, no un error.

## Routing interno

| Si la tarea… | Lee |
|---|---|
| necesita el modelo de datos: `AnimData`, slots, F-Curves, `data_path`, bones, evaluación | `L1-fundamentos.md` |
| es keyframear, crear un rig simple, skinning, un constraint, un driver, un rigid body | `L2-operativo.md` |
| tiene orden de evaluación, ciclos, espacios de constraint, IK, subframes, precisión, NLA blending | `L3-avanzado.md` |
| es headless, por lotes, bake masivo, intercambio (FBX/glTF/USD), rendimiento del depsgraph | `L4-produccion.md` |
| falló algo y no sabes por qué | `pitfalls.md` |

## Reglas duras del dominio

1. **Asignar `action` no basta.** Sin `action_slot` asignado el data-block no se anima
   (`BKB-ANM-L2-002`).
2. **Nunca `action.fcurves`.** Eliminado en 5.0. Usa el channelbag (`BKB-ANM-L2-003`).
3. **Frame explícito siempre.** `keyframe_insert(..., frame=N)`; nunca dependas de `frame_current`
   (`BKB-ANM-L2-004`).
4. **Simulación: evalúa desde `frame_start` hacia delante**, un `frame_set` por frame
   (`BKB-ANM-L3-013`).
5. **Rigid body: el objeto tiene que estar en `scene.rigidbody_world.collection`**, o no simula
   (`BKB-ANM-L2-012`).
6. **Drivers: tipado antes que `SCRIPTED`.** Una expresión Python depende de *Auto Run Python
   Scripts*, que no debes habilitar tú (`BKB-ANM-L2-011`).
7. **Bone layers no existen desde 4.0.** Son `Armature.collections` (`BKB-ANM-L2-007`).
8. **`rotation_mode` antes de animar rotación**, y keyframea solo el canal activo
   (`BKB-ANM-L2-005`).
9. **Espacios de constraint explícitos**: el default `WORLD` casi nunca sirve en un rig
   (`BKB-ANM-L2-009`); y comprueba que ningún constraint pisa el canal animado (`BKB-ANM-L3-014`).

## Recetas disponibles

| ID | Produce | Coste |
|---|---|---|
| `RCP-ANM-001` | Objeto animado con Action + slot correctos y keyframes en frames exactos | low |
| `RCP-ANM-002` | Armature de cadena + skinning con todo vértice pesado | medium |
| `RCP-ANM-003` | IK de dos huesos con pole target y sin dependencias cíclicas | medium |
| `RCP-ANM-004` | Driver tipado (`TRANSFORMS`) sin expresión Python | low |
| `RCP-ANM-005` | Caída de rigid body horneada a keyframes deterministas | high |
| `RCP-ANM-006` | Action convertida en NLA strip con blending controlado | low |
| `RCP-ANM-007` | Bake headless de pose/objeto a Action con `anim_utils.bake_action` | medium |

Índice completo de reglas: `rules/` (15 ficheros, `BKB-ANM-L1-001` … `BKB-ANM-L4-015`).

## Datos consultables

| Fichero | Contenido |
|---|---|
| `data/action-api-matrix.yaml` | Rama 4.5 vs 5.2 de la API de Action/slots, con equivalencias y removals |
| `data/operators-context.yaml` | Operadores del dominio, su modo/contexto requerido y su alternativa por API de datos |
| `data/datapaths-and-enums.yaml` | `data_path` habituales, enums de interpolación/espacios/constraints, tipos de física |

## Verificación obligatoria de este dominio

Siempre `V-ANIM` de `governance/04-verificacion.md`. Además:

- `V-ANIM` extendido de este pack: slot asignado (`animation_data.action_slot is not None`), frames
  exactos, sin ciclos, pesos > 0, rango de escena cubierto.
- `V-PERF` cuando haya simulación o bake (umbral de 100/500 frames de `GOV-005`).
- `V-GEO` cuando el skinning altere geometría evaluada.

## Dependencias con otros packs

- **Antes**: `00-core` (contexto, `temp_override`, data-blocks, unidades) — obligatorio.
- **Antes**, si hay que construir la malla que se va a deformar: `10-modeling`.
- **Después**, si hay que renderizar la animación: `30-shading-render` (fps y rango se fijan aquí,
  no allí).
- **Frontera** con `20-geometry-nodes`: las Simulation Zones son de ese pack; el fps, el rango y el
  cacheado por frame son de este.
