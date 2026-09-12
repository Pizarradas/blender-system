---
id: SHD-L3
title: Passes, compositing, baking y control fino de motor
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
---

# L3 · Avanzado

Todo lo que aquí aparece asume el L2 resuelto: motor identificado, materiales verificados, cámara
enlazada a la escena.

## 1. View layers y passes

Un `ViewLayer` es la unidad de render: tiene sus propios passes, su `material_override`, su
`world_override`, sus AOVs y sus light groups, y puede fijar `samples` propias (0 = usar las de la
escena) ([bpy.types.ViewLayer](https://docs.blender.org/api/current/bpy.types.ViewLayer.html)).

```python
vl = bpy.context.scene.view_layers["ViewLayer"]
vl.use_pass_combined = True
vl.use_pass_z = True
vl.use_pass_normal = True
vl.use_pass_position = True
vl.use_pass_object_index = True
vl.use_pass_cryptomatte_object = True
vl.use_pass_cryptomatte_material = True
vl.use_pass_cryptomatte_levels = 6
```

Los passes de componentes de luz (`use_pass_diffuse_direct`, `use_pass_glossy_indirect`,
`use_pass_transmission_color`, subsurface…) son de mundo Cycles; EEVEE expone un subconjunto y
además **los materiales con `surface_render_method = 'BLENDED'` quedan fuera de los passes**, lo que
produce huecos en el Depth y en las máscaras. El inventario completo está en
`data/output-and-bake.yaml`.

Trampa de 5.0: varios passes cambiaron de nombre en el archivo resultante — `DiffCol` pasó a
`Diffuse Color`, `IndexMA` a `Material Index` y `Z` a `Depth`
([release notes 5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)).
Cualquier script o comp que busque nombres de capa por cadena se rompe al migrar.

### AOVs y light groups

```python
if "BKB_Mask" not in [a.name for a in vl.aovs]:
    aov = vl.aovs.add()
    aov.name = "BKB_Mask"
    aov.type = "VALUE"        # 'COLOR' o 'VALUE'
```

En el material se escribe con un `ShaderNodeOutputAOV` cuyo `name` debe coincidir **exactamente** con
el AOV declarado; si no coincide, el pass sale vacío sin ningún error. Los light groups
(`vl.lightgroups`) permiten separar la contribución por luz y se asignan por objeto/luz vía
`object.lightgroup`.

### Multi-view layer

Añadir un view layer duplica el coste de render. Antes de crear uno hay que declararlo (INV-14) y
recordar que `bpy.ops.render.render(layer=...)` acepta renderizar solo uno
([bpy.ops.render](https://docs.blender.org/api/current/bpy.ops.render.html)).

## 2. EXR multilayer

```python
im = bpy.context.scene.render.image_settings
if hasattr(im, "media_type"):
    im.media_type = "MULTI_LAYER_IMAGE"      # 5.0+: antes de file_format
im.file_format = "OPEN_EXR_MULTILAYER"
im.color_depth = "16"                        # half float; '32' solo si hace falta precisión
im.exr_codec = "ZIP"                         # DWAA/DWAB comprimen con pérdida
```

Los formatos EXR y HDR guardan valores lineales de escena, así que el view transform no queda
horneado; PNG y JPEG sí lo aplican
([manual: Color Management](https://docs.blender.org/manual/en/latest/render/color_management.html)).
Regla práctica: EXR half + ZIP para intermedios de comp, `color_depth='32'` solo para Depth/Position
cuando se van a hacer operaciones geométricas, y DWAA solo en dailies desechables.

## 3. Compositing: la ruptura de 5.0

En 4.5 el árbol de compositing es `scene.node_tree` con `scene.use_nodes = True` y termina en un
`CompositorNodeComposite`. En 5.0 `scene.node_tree` **desapareció**: el compositing es un node group
independiente asignado a `scene.compositing_node_group`, y la salida es un `NodeGroupOutput` con un
socket declarado en la interfaz del grupo
([release notes 5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)).

```python
scene = bpy.context.scene

if hasattr(scene, "compositing_node_group"):            # 5.0+
    tree = scene.compositing_node_group
    if tree is None:
        tree = bpy.data.node_groups.new("BKB_Comp", "CompositorNodeTree")
        scene.compositing_node_group = tree
    rl = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers"), None) \
         or tree.nodes.new("CompositorNodeRLayers")
    gout = next((n for n in tree.nodes if n.bl_idname == "NodeGroupOutput"), None) \
           or tree.nodes.new("NodeGroupOutput")
    if "Image" not in [s.name for s in tree.interface.items_tree if s.item_type == "SOCKET"]:
        tree.interface.new_socket(name="Image", in_out="OUTPUT",
                                  socket_type="NodeSocketColor")
    tree.links.new(gout.inputs["Image"], rl.outputs["Image"])
else:                                                    # 4.5
    scene.use_nodes = True
    tree = scene.node_tree
    rl = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers"), None) \
         or tree.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeComposite"), None) \
           or tree.nodes.new("CompositorNodeComposite")
    tree.links.new(rl.outputs["Image"], comp.inputs["Image"])

scene.render.use_compositing = True
```

Otros cambios de 5.0 que rompen scripts existentes:

- Nodos sustituidos por su equivalente de shader: `CompositorNodeGamma` → `ShaderNodeGamma`, y los
  Math/Mix del compositor pasan a `ShaderNodeMath` / `ShaderNodeMix`. Los Combine/Separate
  deprecados desaparecieron.
- La salida `"RGBA"` del nodo Color del compositor pasó a llamarse `"Color"`.
- El File Output cambió de API: `base_path`, `file_slots` y `layer_slots` se eliminaron en favor de
  `directory`, `file_name` y `file_output_items`.

```python
fo = tree.nodes.new("CompositorNodeOutputFile")
if hasattr(fo, "file_output_items"):        # 5.0+
    fo.directory = "//comp/"
    fo.file_name = "beauty_####"
    fo.file_output_items[0].name = "Beauty"
else:                                       # 4.5
    fo.base_path = "//comp/"
    fo.file_slots[0].path = "beauty_"
```

El catálogo de `bl_idname` de compositor verificados en 5.2 (y los ausentes) está en
`data/shader-nodes.yaml`.

## 4. Baking

El bake se ejecuta con `bpy.ops.object.bake`, usa los ajustes de Cycles y **requiere que el motor
activo sea `CYCLES`** ([manual: Baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html),
[bpy.ops.object](https://docs.blender.org/api/current/bpy.ops.object.html)).

Precondiciones no negociables:

1. Objeto malla, seleccionado y **activo**.
2. Un UV map sin solapes (para normal/AO/color; los solapes solo son aceptables en casos concretos).
3. Con `target='IMAGE_TEXTURES'`: el material del destino necesita un `ShaderNodeTexImage`
   **activo** (`node_tree.nodes.active`) con una imagen asignada y de tamaño no nulo.
4. Con `target='VERTEX_COLORS'`: un color attribute activo.

```python
scene.render.engine = "CYCLES"
img = bpy.data.images.get("BKB_Bake_Normal") or bpy.data.images.new(
    "BKB_Bake_Normal", width=2048, height=2048, alpha=False, float_buffer=False)
img.colorspace_settings.name = "Non-Color"

nt = mat.node_tree
tex = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeTexImage"
            and n.image == img), None) or nt.nodes.new("ShaderNodeTexImage")
tex.image = img
nt.nodes.active = tex                       # el bake escribe en el nodo ACTIVO

with bpy.context.temp_override(active_object=obj, selected_objects=[obj]):
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT",
                        width=2048, height=2048,
                        margin=16, margin_type="EXTEND",
                        target="IMAGE_TEXTURES", use_clear=True)

assert img.is_dirty or img.has_data
img.filepath_raw = "//bake/normal.png"
img.file_format = "PNG"
img.save()                                  # sin esto, el bake se pierde al cerrar
```

Detalles que cuestan horas:

- **El resultado vive en memoria.** Tras el bake, `image.is_dirty` es `True`; hay que `save()` o
  `pack()`.
- `margin_type` tiene **defaults distintos** según la vía: `BakeSettings` usa `'ADJACENT_FACES'` y el
  operador `'EXTEND'` ([bpy.types.BakeSettings](https://docs.blender.org/api/current/bpy.types.BakeSettings.html)).
  Pásalo siempre explícito.
- Selected-to-Active necesita fuentes seleccionadas y destino activo; `max_ray_distance` solo aplica
  **sin** cage, y el cage debe tener el mismo número y orden de caras que el destino.
- El mapa de normales horneado es dato no-color: `'Non-Color'` y, si se guarda, formato de 16 bits
  para evitar banding.
- Resolución: GOV-005 avisa a 4096² y bloquea a 8192².

## 5. Cycles: control de ruido y coste

Orden de intervención cuando hay ruido, de más barato a más caro:

1. **Adaptive sampling** con `adaptive_threshold` (0.01 es un punto de partida razonable) y
   `adaptive_min_samples` a 0 para que Cycles lo decida.
2. **Denoising**: `use_denoising`, `denoising_input_passes = 'RGB_ALBEDO_NORMAL'` y
   `denoising_prefilter = 'ACCURATE'`. `denoiser` es enum dinámico: OptiX solo existe con GPU NVIDIA
   configurada.
3. **Clamping indirecto** (`sample_clamp_indirect`) y `blur_glossy` para fireflies; ambos sesgan la
   imagen, así que se documentan.
4. **Light paths**: bajar `max_bounces` y los específicos (`diffuse_bounces`, `glossy_bounces`,
   `transmission_bounces`) antes de subir muestras. `transparent_max_bounces` alto es imprescindible
   con vegetación alfa.
5. **Cáusticas**: `caustics_reflective` / `caustics_refractive` en `False` eliminan el ruido más caro
   de convergir a costa de realismo en vidrio y agua.
6. Solo entonces, subir `samples`.

Los identificadores, tipos y valores por defecto de todas estas propiedades están en
`data/engines-and-versions.yaml`, extraídos de
[properties.py del add-on Cycles](https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/addon/properties.py);
la página `bpy.types.CyclesRenderSettings` no está publicada en la referencia de la API, de modo que
la fuente autoritativa es el código del add-on y el
[manual de Cycles](https://docs.blender.org/manual/en/latest/render/cycles/index.html).

### GPU

`scene.cycles.device = 'GPU'` no basta: si en preferencias no hay compute device activo, Cycles cae a
CPU en silencio.

```python
prefs = bpy.context.preferences.addons["cycles"].preferences
types = [i.identifier for i in prefs.bl_rna.properties["compute_device_type"].enum_items]
for candidate in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
    if candidate in types:
        prefs.compute_device_type = candidate
        break
prefs.get_devices_for_type(prefs.compute_device_type)     # enumera; no activa
active = [d.name for d in prefs.devices if d.use and d.type != "CPU"]
assert active, f"sin GPU activa; compute_device_type={prefs.compute_device_type}"
scene.cycles.device = "GPU"
```

Cambiar preferencias de usuario entra en la clase "prohibida sin petición literal" de GOV-005: si el
usuario no pidió tocar la configuración de dispositivos, se **informa** del estado y se renderiza en
lo que haya, no se reconfigura por iniciativa propia.

## 6. Displacement real

```python
mat.displacement_method = "BOTH"     # 'BUMP' | 'DISPLACEMENT' | 'BOTH'
disp = nt.nodes.new("ShaderNodeDisplacement")
nt.links.new(height_tex.outputs["Color"], disp.inputs["Height"])
nt.links.new(disp.outputs["Displacement"], out.inputs["Displacement"])
```

En Cycles el desplazamiento real necesita geometría que desplazar: subdivisión (idealmente adaptativa,
vía `scene.cycles.dicing_rate`) y el modificador Subdivision con `use_adaptive_subdivision` en el
objeto. Sin eso, `'DISPLACEMENT'` no cambia la silueta y el usuario cree que el mapa está mal. En
EEVEE el modo `'DISPLACEMENT'` puro no existe: se comporta como el combinado
([release notes 4.2 EEVEE](https://developer.blender.org/docs/release_notes/4.2/eevee/)).

## 7. EEVEE avanzado

- **Raytracing** (`scene.eevee.use_raytracing`, `ray_tracing_method` `'SCREEN'` o `'PROBE'`) mejora
  reflejos, refracción y SSS, pero sigue siendo espacio de pantalla: lo que está fuera del frustum no
  se refleja, y hay parámetros de grosor precisamente porque no hay información de volumen
  ([manual: EEVEE Limitations](https://docs.blender.org/manual/en/latest/render/eevee/limitations.html)).
- **Sombras**: `use_shadows`, `shadow_ray_count` (1–4), `shadow_step_count`, `shadow_pool_size`. Las
  sombras de contacto y los sesgos manuales desaparecieron con la reescritura de 4.2.
- **Light probes** (volumen y esfera) requieren bake y son data-blocks propios; su ausencia produce
  interiores planos.
- **`ShaderNodeShaderToRGB`** es exclusivo de EEVEE y es la base del NPR: un material que lo use no
  es portable a Cycles.
- **Volúmenes**: single scattering, solo para rayos de cámara, no aparecen en reflexiones ni
  refracciones.

Cuando la tarea pide "el mismo resultado en los dos motores", la respuesta correcta es enumerar qué
no se traslada (`data/engines-and-versions.yaml`), no prometer paridad.

## 8. Persistent data y tandas

`scene.render.use_persistent_data` conserva los datos de escena entre frames y reduce mucho el tiempo
de preparación en secuencias, a cambio de memoria que no se libera
([bpy.types.RenderSettings](https://docs.blender.org/api/current/bpy.types.RenderSettings.html)). Se
activa para secuencias homogéneas; con escenas que cambian de geometría cada frame puede empeorar.

Para reparto entre máquinas: `use_overwrite = False` y `use_placeholder = True` permiten que varios
procesos se repartan frames sin pisarse, y `scene.cycles.use_sample_subset` con `sample_offset`
divide las muestras del mismo frame entre nodos.

## 9. Verificación de este nivel

| Comprobación | Bloque |
|---|---|
| Passes solicitados presentes en `bpy.data.images['Render Result'].render_slots` o en el EXR escrito | V-RENDER |
| Nombre de AOV idéntico en `vl.aovs` y en `ShaderNodeOutputAOV` | V-NODE |
| Árbol de comp asignado al lugar correcto según versión y con salida conectada | V-NODE |
| Imagen de bake guardada en disco (`is_dirty == False` tras `save()`) | V-MAT |
| Device efectivo tras configurar GPU | V-RENDER |
| Coste declarado antes de subir muestras, resolución o frames | V-PERF |
