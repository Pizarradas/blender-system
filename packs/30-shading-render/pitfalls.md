---
id: SHD-PITFALLS
title: Fallos típicos de shading, iluminación, render y compositing
pack: SHD
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
---

# Pitfalls · Pack SHD

Síntoma observable → causa real → remedio. Ordenados por frecuencia con la que un agente los provoca.
Cada entrada apunta a la regla o receta que lo evita.

| ID | Síntoma | Causa | Remedio |
|---|---|---|---|
| PIT-SHD-001 | `KeyError: 'Specular'` (o `'Subsurface'`, `'Transmission'`, `'Emission'`) al escribir en el Principled | Blender 4.0 renombró esas entradas: `Specular IOR Level`, `Subsurface Weight`, `Transmission Weight`, `Emission Color`; `Subsurface Color` se eliminó ([release notes 4.0](https://developer.blender.org/docs/release_notes/4.0/python_api/)) | Introspeccionar `node.inputs.keys()` y probar la lista de alias nuevo→antiguo (BKB-SHD-L1-003, `data/shader-nodes.yaml`) |
| PIT-SHD-002 | El material cambia de color pero no en el canal esperado, sin ningún error | Se escribió por índice numérico (`inputs[7]`) y el orden de sockets cambió entre versiones | Escribir siempre por nombre; el índice solo para sockets homónimos (los dos `Shader` de `ShaderNodeMixShader`) |
| PIT-SHD-003 | `AttributeError: 'NoneType' object has no attribute 'nodes'` sobre `mat.node_tree` | En 4.5 un material nuevo tiene `node_tree is None` hasta activar `use_nodes` | Guarda `if mat.node_tree is None: mat.use_nodes = True`, que en 5.x es un no-op deprecado (BKB-SHD-L1-002) |
| PIT-SHD-004 | `TypeError` al asignar `scene.render.engine = "BLENDER_EEVEE_NEXT"` en 5.x, o el motor no cambia en 4.5 | El identificador de EEVEE pasó de `BLENDER_EEVEE_NEXT` (4.2–4.5) a `BLENDER_EEVEE` (5.0+) ([release notes 5.0 EEVEE](https://developer.blender.org/docs/release_notes/5.0/eevee/)) | Resolver el identificador leyendo `bl_rna.properties["engine"].enum_items` (BKB-SHD-L1-001) |
| PIT-SHD-005 | Render en magenta, o textura completamente negra | `bpy.data.images.load` no falla con rutas inexistentes: crea el data-block con `has_data == False` | `bpy.path.abspath` + `os.path.isfile` antes, `img.reload()` y aserción sobre `has_data` (BKB-SHD-L2-007) |
| PIT-SHD-006 | El material "casi" cuadra: brillos apagados, normales blandas | Mapas de datos (roughness, metallic, normal) etiquetados como color y transformados por la curva sRGB | `image.colorspace_settings.name = 'Non-Color'` en todo mapa que no sea color (BKB-SHD-L2-006) |
| PIT-SHD-007 | Se asigna el material y el objeto no cambia de aspecto | El slot está en `link='OBJECT'` y se escribió en `obj.data.materials`, o al revés | Fijar `material_slots[i].link` explícitamente y escribir en la colección correspondiente (BKB-SHD-L1-004) |
| PIT-SHD-008 | Al añadir un segundo material, las caras siguen con el primero; o al borrar un slot cambian de acabado caras que no se tocaron | La asignación por cara es `polygon.material_index`, un índice a la lista de slots, y se desplaza al eliminar slots | Reescribir `material_index` tras cualquier cambio de slots y verificar el rango (BKB-SHD-L2-005) |
| PIT-SHD-009 | Editar un material afecta a objetos que no eran el objetivo | El material es un data-block compartido: `mat.users > 1` | Comprobar `mat.users` antes de mutar; para una variante, `mat.copy()` o slot en `'OBJECT'` |
| PIT-SHD-010 | `bpy.ops.render.render()` devuelve `{'FINISHED'}` y no hay ningún archivo | Sin `write_still=True` el resultado se queda en `bpy.data.images['Render Result']` | `write_still=True` para still, `animation=True` para secuencia, y aserción sobre el archivo (BKB-SHD-L2-011) |
| PIT-SHD-011 | El render sale a la mitad de resolución | `resolution_percentage` heredado de una prueba al 50% | Fijar `resolution_percentage = 100` en el paso final y verificarlo (V-RENDER) |
| PIT-SHD-012 | "Cannot render, no camera" o el render se hace desde otra cámara | El render usa `scene.camera`, no el objeto seleccionado ni el último creado | `scene.camera = cam` explícito (BKB-SHD-L2-009, RCP-SHD-003) |
| PIT-SHD-013 | Al pasar de 1920×1080 a 1080×1920 el plano se reencuadra sin haber tocado la cámara | Con `sensor_fit='AUTO'` el FOV se aplica al lado mayor de la resolución | Fijar `sensor_fit='HORIZONTAL'` (o `'VERTICAL'`) de forma explícita |
| PIT-SHD-014 | La escena aparece quemada o casi negra tras cambiar el tipo de luz | `energy` está en las subclases y su unidad cambia: W en Point/Spot/Area, W/m² en Sun ([manual: Light Object](https://docs.blender.org/manual/en/latest/render/lights/light_object.html)) | Reasignar la energía con el rango propio del tipo, nunca copiar el número (BKB-SHD-L2-008) |
| PIT-SHD-015 | Se corrige la iluminación subiendo vatios y al abrir el archivo en otra máquina vuelve a estar mal | El problema estaba en `view_transform`, `look` o `exposure`, no en las luces | Registrar y normalizar la gestión de color antes de tocar potencias (BKB-SHD-L2-012) |
| PIT-SHD-016 | `file_format` vuelve a un valor inesperado, o `OPEN_EXR_MULTILAYER` no se acepta en 5.x | `media_type` (nuevo en 5.0) filtra los formatos válidos y se fijó después de `file_format` | Asignar `media_type` primero y luego `file_format` (BKB-SHD-L2-010) |
| PIT-SHD-017 | `AttributeError: 'Scene' object has no attribute 'node_tree'` en 5.x | 5.0 eliminó `scene.node_tree`: el comp es un node group en `scene.compositing_node_group` y termina en `NodeGroupOutput` ([release notes 5.0](https://developer.blender.org/docs/release_notes/5.0/python_api/)) | Ramificar con `hasattr` y crear el `CompositorNodeTree` en `bpy.data.node_groups` (BKB-SHD-L3-013) |
| PIT-SHD-018 | El comp de 5.x no escribe archivos desde el File Output | `base_path` y `file_slots` se eliminaron en favor de `directory`, `file_name` y `file_output_items` | Detectar con `hasattr(node, "file_output_items")` y usar la API de cada rama |
| PIT-SHD-019 | Un script de comp no encuentra la capa `DiffCol`, `IndexMA` o `Z` en el EXR | 5.0 renombró los passes a `Diffuse Color`, `Material Index` y `Depth` | Usar los nombres nuevos con fallback a los antiguos según versión |
| PIT-SHD-020 | El bake termina con "No active image found to bake to" | El bake escribe en el `ShaderNodeTexImage` **activo** del material del destino | `nt.nodes.active = tex` con `tex.image` asignada y tamaño no nulo (BKB-SHD-L3-015) |
| PIT-SHD-021 | El bake se pierde al cerrar Blender | El resultado vive en memoria: `image.is_dirty == True` hasta guardar o empaquetar | `img.filepath_raw` + `img.file_format` + `img.save()` (RCP-SHD-006) |
| PIT-SHD-022 | Costuras negras en los bordes de las islas UV del bake | Margen insuficiente, y `margin_type` tiene defaults distintos en `BakeSettings` (`ADJACENT_FACES`) y en el operador (`EXTEND`) | Pasar `margin` y `margin_type` explícitos en la llamada al operador |
| PIT-SHD-023 | El bake sale negro | Motor distinto de `CYCLES` (el bake usa los ajustes de Cycles), o `pass_filter` sin componentes | Conmutar temporalmente a `CYCLES` y revisar `type`/`pass_filter` ([manual: Baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html)) |
| PIT-SHD-024 | `TypeError` al asignar `scene.cycles.denoiser = 'OPTIX'` | El enum depende de build y hardware: OptiX exige GPU NVIDIA configurada | Elegir del enum vivo y desactivar denoising si no hay ninguno (BKB-SHD-L3-014) |
| PIT-SHD-025 | `device='GPU'` y el render tarda como en CPU | Sin compute device activo en las preferencias del add-on, Cycles cae a CPU en silencio | Enumerar `prefs.devices` y comprobar `d.use`; informar en lugar de reconfigurar preferencias (GOV-005 §5) |
| PIT-SHD-026 | Passes con huecos, Depth incompleto o máscaras rotas en EEVEE | Materiales con `surface_render_method='BLENDED'` quedan fuera del depth prepass y de los passes | Pasar esos materiales a `'DITHERED'` (el equivalente del antiguo Alpha Hashed) |
| PIT-SHD-027 | Un mapa de displacement no cambia la silueta | En Cycles hace falta `displacement_method` distinto de `'BUMP'` **más** subdivisión; en EEVEE no existe displacement puro | Configurar método + subdivisión adaptativa, o aceptar bump y decirlo |
| PIT-SHD-028 | `TypeError` al asignar `node.interpolation = 'LINEAR'` | Los items de `ShaderNodeTexImage.interpolation` están capitalizados: `'Linear'`, `'Closest'`, `'Cubic'`, `'Smart'`, a diferencia de `extension`/`projection` que van en mayúsculas | Copiar el identificador exacto de `data/shader-nodes.yaml` |
| PIT-SHD-029 | Geometría lejana ausente o pass Depth en bandas | `clip_end` demasiado corto para la escala de la escena | Ajustar `clip_start`/`clip_end` al bounding box real |
| PIT-SHD-030 | El AOV sale vacío sin ningún error | El `name` del `ShaderNodeOutputAOV` no coincide exactamente con el declarado en `view_layer.aovs` | Igualar la cadena y verificarlo con una aserción |
| PIT-SHD-031 | Fondo negro donde se esperaba alfa | `film_transparent = True` pero `color_mode = 'RGB'`, o formato sin canal alfa (JPEG) | `color_mode='RGBA'` y formato con alfa (PNG, OPEN_EXR, WEBP) |
| PIT-SHD-032 | Materiales o imágenes que desaparecen al reabrir el archivo | Data-blocks creados y dejados con `users == 0` | Asignarlos a algo o eliminarlos en la reversión (INV-11) |
| PIT-SHD-033 | Al reejecutar el script se acumulan nodos y materiales `.001` | La receta no era idempotente: creaba en lugar de reutilizar | Buscar por `bl_idname`/`label`/nombre antes de crear (INV-09) |
| PIT-SHD-034 | El render funciona en local y falla en otra máquina o en la granja | Rutas absolutas o texturas no empaquetadas, y `//` sin `.blend` guardado | Auditoría de dependencias y rutas relativas o `pack()` (L4 §2) |
