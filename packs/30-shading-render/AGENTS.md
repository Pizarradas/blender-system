# AGENTS.md — Pack SHD: Materiales, luces, cámara, render y compositing

> Fichero de **routing**, no de contenido. El detalle está en `L1..L4`.

## Cuándo cargar este pack
- Crear, editar, asignar o depurar **materiales** y árboles de shader nodes.
- Cargar **texturas** e imágenes: rutas, espacios de color, UDIM, empaquetado.
- **Iluminación**: luces, unidades, world/HDRI, light linking, exposición y view transform.
- **Cámara**: focal, FOV, sensor, DOF, shift, resolución y relación de aspecto.
- **Render**: elección y ajustes de motor (EEVEE / Cycles / Workbench), muestras, ruido, device.
- **Salida**: formatos, bit depth, EXR multilayer, render passes, view layers, numeración de frames.
- **Compositing** de escena y **baking** a texturas.

## Cuándo NO cargarlo
- Crear o modificar geometría, UVs, modificadores → pack MOD (`10-modeling`).
- Generar materiales o instancias desde Geometry Nodes → pack GEO (`20-geometry-nodes`).
- Animar valores, keyframes, drivers de materiales o de cámara → pack ANM (`40-animation-rigging-physics`).
- Ciclo PLAN/PROBE/ACT/VERIFY, invariantes, límites y contexto de operadores → pack CORE (`00-core`).
- "El render tarda mucho" cuando la causa es geometría o simulación: diagnostica primero en MOD/ANM.

## Modelo mental en cinco líneas
1. Materiales, imágenes, luces, cámaras, worlds y el árbol de comp de 5.x son **data-blocks compartidos**.
2. El material efectivo depende de `material_slots[i].link` (`'DATA'` o `'OBJECT'`) y de `polygon.material_index`.
3. En los nodos, los **nombres de socket cambian entre versiones**: se introspeccionan, no se asumen.
4. Todo enum relevante aquí (engine, denoiser, view transform, colorspace) es **dinámico**: se lee del `bl_rna`.
5. La imagen final = valores lineales de escena + view transform + formato de salida; nada se escribe a disco sin pedirlo.

## Routing interno

| Si la tarea… | Lee |
|---|---|
| necesita el modelo mental: data-blocks, slots, PBR, unidades, motores, gestión de color | `L1-fundamentos.md` |
| es crear/asignar materiales, cargar texturas, poner luces y cámara, configurar salida y renderizar | `L2-operativo.md` |
| toca passes, view layers, AOVs, compositing, baking, control fino de Cycles/EEVEE, GPU | `L3-avanzado.md` |
| es una tanda, una entrega reproducible, una migración 4.5→5.x o un control de calidad | `L4-produccion.md` |
| falló algo y no sabes por qué | `pitfalls.md` |

## Reglas duras del dominio
1. Resuelve el identificador del engine leyendo el enum vivo: EEVEE es `BLENDER_EEVEE_NEXT` en 4.2–4.5 y `BLENDER_EEVEE` en 5.0+ (BKB-SHD-L1-001).
2. Escribe los sockets del Principled **por nombre introspeccionado**, nunca por índice (BKB-SHD-L1-003).
3. Todo mapa que no sea color va en `'Non-Color'` (BKB-SHD-L2-006).
4. Resuelve rutas con `bpy.path.abspath` y exige `has_data`: cargar una imagen inexistente no falla (BKB-SHD-L2-007).
5. `energy` es W en Point/Spot/Area y W/m² en Sun: no se copian valores entre tipos (BKB-SHD-L2-008).
6. Sin `write_still=True` no hay archivo; y sin comprobar el archivo, no hay verificación (BKB-SHD-L2-011).
7. Antes de tocar luces por "está oscuro", registra `view_transform`, `look` y `exposure` (BKB-SHD-L2-012).

## Recetas disponibles
| ID | Produce | Coste |
|---|---|---|
| RCP-SHD-001 | Material PBR completo desde un set de texturas en disco | low |
| RCP-SHD-002 | World con HDRI, rotación y fondo opcionalmente transparente | low |
| RCP-SHD-003 | Cámara con encuadre estable, DOF a un objeto y resolución declarada | low |
| RCP-SHD-004 | Render de un fotograma a disco, verificado y agnóstico de motor | medium |
| RCP-SHD-005 | Salida EXR multilayer con passes y comp mínimo por rama de versión | medium |
| RCP-SHD-006 | Bake de un pass a textura de imagen guardada en disco | high |
| RCP-SHD-007 | Preset de calidad de Cycles con device y denoiser introspeccionados | low |

## Datos consultables
| Fichero | Contenido |
|---|---|
| `data/shader-nodes.yaml` | `bl_idname` de shader y compositor presentes en 5.2, sockets del Principled (con los renombrados de 4.0), enums de nodos, nivel de confianza por entrada |
| `data/engines-and-versions.yaml` | Identificadores de engine por versión, matriz de cambios 4.5→5.x, propiedades de EEVEE y Cycles, qué no se traslada entre motores |
| `data/output-and-bake.yaml` | Formatos y bit depth, `media_type`, gestión de color, passes de view layer, firma y precondiciones del bake |
| `data/lights-and-camera.yaml` | Unidades de `energy` por tipo de luz, enums de luz, light linking, world/HDRI, propiedades de cámara y DOF |

## Verificación obligatoria de este dominio
- **V-MAT** en todo cambio de material o textura: slots sin `None`, salida conectada, imágenes con datos, espacios de color declarados.
- **V-NODE** en todo cambio de árbol: `bl_idname` esperados, entradas requeridas conectadas, salida final alcanzada.
- **V-RENDER** en todo render o cambio de salida: motor y device esperados, resolución y rango, archivo en disco con tamaño > 0.
- **V-PERF** cuando se suben muestras, resolución de bake o número de frames (umbrales en `governance/05-limites-y-seguridad.md`).

## Dependencias con otros packs
- **Antes**: CORE (ciclo de trabajo, invariantes, límites) siempre; MOD si hace falta UV para texturas o bake.
- **Después**: ANM si los materiales, luces o la cámara se van a animar; GEO si el material se asigna desde Geometry Nodes.
- **Orden típico**: CORE → MOD (UV) → SHD (material + luz + cámara) → SHD (render/salida) → ANM (animación) → SHD (tanda final).
