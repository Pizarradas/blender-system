---
id: SHD-L2
title: Operativa de materiales, texturas, luces, cámara y render
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
---

# L2 · Operativo

Procedimientos de uso diario. Todo el código de este nivel es API de datos salvo donde se declara lo
contrario (INV-02), es idempotente (INV-09) y usa el prefijo `BKB_` en lo que crea (INV-10).

## 1. Preludio obligatorio: resolver versión y motor

```python
import bpy

VER = bpy.app.version                      # p. ej. (5, 2, 1)
IS_5X = VER >= (5, 0, 0)

def engine_ids(scene):
    return [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]

def resolve_eevee(scene):
    ids = engine_ids(scene)
    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if candidate in ids:
            return candidate
    raise RuntimeError(f"EEVEE no registrado; motores disponibles: {ids}")
```

`BLENDER_EEVEE_NEXT` se prueba primero porque en 4.2–4.5 conviven ese identificador y el legacy
`BLENDER_EEVEE`, mientras que en 5.x solo existe `BLENDER_EEVEE`
([release notes 5.0 EEVEE](https://developer.blender.org/docs/release_notes/5.0/eevee/)). Ver
BKB-SHD-L1-001.

## 2. Crear o reutilizar un material sin duplicar

```python
def get_material(name):
    """Idempotente: devuelve el material existente o lo crea con node_tree listo."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True               # necesario en 4.5; no-op deprecado en 5.x
    return mat

mat = get_material("BKB_Metal_Brushed")
```

En 5.x `use_nodes` siempre devuelve `True` y asignarlo no hace nada, por lo que la guarda
`node_tree is None` cubre ambas ramas sin ramificar por versión
([bpy.types.Material](https://docs.blender.org/api/current/bpy.types.Material.html)).

## 3. Asignar el material a la ranura correcta

```python
def assign_material(obj, mat, index=0, link="DATA"):
    data = obj.data
    while len(data.materials) <= index:
        data.materials.append(None)
    if link == "DATA":
        data.materials[index] = mat
    else:
        obj.material_slots[index].link = "OBJECT"
        obj.material_slots[index].material = mat
    return obj.material_slots[index]
```

- `link='DATA'` (por defecto) comparte con todo objeto que use esa malla; `link='OBJECT'` permite
  variantes por objeto sobre la misma malla
  ([bpy.types.MaterialSlot](https://docs.blender.org/api/current/bpy.types.MaterialSlot.html)).
- Para que las caras usen la ranura *n* hay que escribir `material_index`:

```python
for poly in obj.data.polygons:
    poly.material_index = 1                # o una condición geométrica
obj.data.update()
```

- Antes de sustituir un material, mira `mat.users`: si es mayor que 1, cambiarlo afecta a otros
  objetos. Si se quiere una variante, `mat.copy()` y renombrar.

## 4. Construir un Principled BSDF sin inventar sockets

```python
def principled_of(mat):
    nt = mat.node_tree
    for n in nt.nodes:
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            return n
    return nt.nodes.new("ShaderNodeBsdfPrincipled")

def set_input(node, candidates, value):
    """Escribe en el primer socket existente de `candidates`. Devuelve el nombre usado o None."""
    keys = node.inputs.keys()
    for name in candidates:
        if name in keys:
            node.inputs[name].default_value = value
            return name
    return None

bsdf = principled_of(mat)
set_input(bsdf, ["Base Color"], (0.8, 0.8, 0.82, 1.0))
set_input(bsdf, ["Metallic"], 1.0)
set_input(bsdf, ["Roughness"], 0.35)
set_input(bsdf, ["IOR"], 1.45)
# nombres que cambiaron en 4.0: se pasa la pareja nuevo/antiguo
set_input(bsdf, ["Specular IOR Level", "Specular"], 0.5)
set_input(bsdf, ["Transmission Weight", "Transmission"], 0.0)
set_input(bsdf, ["Subsurface Weight", "Subsurface"], 0.0)
```

La lista de renombrados de 4.0 y el inventario de entradas por panel están en
`data/shader-nodes.yaml`, verificados contra las
[release notes 4.0](https://developer.blender.org/docs/release_notes/4.0/python_api/) y el
[manual del Principled BSDF](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html).
Nunca se escribe por índice numérico en este nodo: el orden ha cambiado varias veces.

Conectar la salida:

```python
out = next((n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
if out is None:
    out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
if not out.inputs["Surface"].is_linked:
    mat.node_tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
```

## 5. Cargar imágenes y declarar su espacio de color

```python
import os

def load_image(path, colorspace="sRGB", check_existing=True):
    abspath = bpy.path.abspath(path)
    if not os.path.isfile(abspath):
        raise FileNotFoundError(abspath)
    img = bpy.data.images.load(path, check_existing=check_existing)
    valid = [i.name for i in img.colorspace_settings.bl_rna
             .properties["name"].enum_items]
    if colorspace not in valid:
        raise ValueError(f"colorspace {colorspace!r} no existe en esta config OCIO: {valid}")
    img.colorspace_settings.name = colorspace
    assert img.has_data or img.size[0] > 0, f"imagen sin datos: {abspath}"
    return img
```

- `check_existing=True` evita duplicar el data-block si la misma ruta ya está cargada.
- **Datos no-color van a `'Non-Color'`**: roughness, metallic, normal, displacement, AO, máscaras,
  ID. Base color y HDRI van al espacio de color correspondiente
  ([manual: Color Management](https://docs.blender.org/manual/en/latest/render/color_management.html)).
- Rutas: `//textures/x.png` es relativa al .blend y no resuelve si el archivo no está guardado
  (`bpy.data.filepath == ""`). Para entregables autocontenidos, `img.pack()`; para pipelines,
  rutas relativas y `bpy.ops.file.make_paths_relative` bajo demanda del usuario.
- `alpha_mode`: `'CHANNEL_PACKED'` cuando el canal alfa transporta otro dato (evita la
  premultiplicación), `'STRAIGHT'` para transparencia normal
  ([bpy.types.Image](https://docs.blender.org/api/current/bpy.types.Image.html)).

### Cadena de textura completa

```python
nt = mat.node_tree
coord = nt.nodes.new("ShaderNodeTexCoord")
mapping = nt.nodes.new("ShaderNodeMapping")          # vector_type='POINT' por defecto
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = load_image("//tex/base_color.png", "sRGB")
tex.interpolation = "Linear"       # OJO: capitalizado ('Linear','Closest','Cubic','Smart')
tex.extension = "REPEAT"           # este sí en mayúsculas: REPEAT/EXTEND/CLIP/MIRROR
nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])
nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
```

La mezcla de convenciones de `interpolation` (capitalizado) y `extension`/`projection` (mayúsculas)
está en la [API de ShaderNodeTexImage](https://docs.blender.org/api/current/bpy.types.ShaderNodeTexImage.html)
y es una fuente constante de `TypeError`.

Para tiling por UV se escala en `mapping.inputs["Scale"].default_value`; usar
`ShaderNodeTexCoord.Generated` en su lugar ignora los UV y rompe con objetos no uniformes.

### Normal map

```python
nmap = nt.nodes.new("ShaderNodeNormalMap")
nmap.space = "TANGENT"
nmap.uv_map = obj.data.uv_layers.active.name if obj.data.uv_layers else ""
ntex = nt.nodes.new("ShaderNodeTexImage")
ntex.image = load_image("//tex/normal.png", "Non-Color")
nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
```

Normal maps de DirectX (verde invertido) no se corrigen con `space`: hay que invertir el canal verde
con un `ShaderNodeSeparateColor` + `ShaderNodeMath` (`SUBTRACT`, 1.0) + `ShaderNodeCombineColor`.

### UDIM

Un set UDIM requiere `image.source = 'TILED'` y tiles poblados en `image.tiles`; el `filepath` lleva
el token de tile. Antes de renderizar se comprueba que `len(image.tiles) > 1` y que cada tile tiene
tamaño no nulo ([bpy.types.Image](https://docs.blender.org/api/current/bpy.types.Image.html)).

## 6. Transparencia y método de render en EEVEE

```python
if hasattr(mat, "surface_render_method"):        # 4.2+
    mat.surface_render_method = "DITHERED"      # 'BLENDED' rompe passes y raytracing
mat.use_transparent_shadow = True
mat.use_backface_culling = False
```

`blend_method` está deprecado en favor de `surface_render_method`, y el antiguo `Alpha Clip` ya no
existe: se reproduce con un `ShaderNodeMath` en modo `GREATER_THAN` sobre el alfa
([release notes 4.2 EEVEE](https://developer.blender.org/docs/release_notes/4.2/eevee/),
[bpy.types.Material](https://docs.blender.org/api/current/bpy.types.Material.html)).

## 7. Luces

```python
def make_light(name, ltype, energy, size=None, temperature=None):
    data = bpy.data.lights.get(name) or bpy.data.lights.new(name, type=ltype)
    data.type = ltype
    data.energy = energy                     # W en POINT/SPOT/AREA, W/m² en SUN
    if temperature is not None:
        data.use_temperature = True
        data.temperature = temperature
    if size is not None:
        if ltype == "AREA":
            data.size = size
        elif ltype == "SUN":
            data.angle = size                # radianes
        else:
            data.shadow_soft_size = size
    obj = bpy.data.objects.get(name)
    if obj is None or obj.data != data:
        obj = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(obj)
    return obj

key = make_light("BKB_Key", "AREA", 200.0, size=1.5, temperature=5600)
key.location = (3.0, -3.0, 3.0)
```

Escala de referencia para un interior en metros con view transform AgX: Area de 1–2 m a 2–3 m del
sujeto en el orden de 100–500 W; Sun entre 1 y 5 W/m². Son puntos de partida, no valores canónicos:
`exposure` de la vista y el tamaño de la escena los desplazan.

Para restringir qué ilumina cada luz (4.2+) se usa light linking, que sí depende de operadores:

```python
with bpy.context.temp_override(active_object=key, selected_objects=[key]):
    bpy.ops.object.light_linking_receiver_collection_new()
coll = key.light_linking.receiver_collection
coll.objects.link(obj)                       # el objeto pasa a recibir solo esa luz
```

Ver `data/lights-and-camera.yaml` y
[bpy.types.ObjectLightLinking](https://docs.blender.org/api/current/bpy.types.ObjectLightLinking.html).

## 8. World e HDRI

```python
world = bpy.data.worlds.get("BKB_World") or bpy.data.worlds.new("BKB_World")
bpy.context.scene.world = world
if getattr(world, "node_tree", None) is None:
    world.use_nodes = True
wnt = world.node_tree
bg = next((n for n in wnt.nodes if n.bl_idname == "ShaderNodeBackground"), None) \
     or wnt.nodes.new("ShaderNodeBackground")
env = wnt.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load("//hdri/studio.exr", check_existing=True)
wout = next(n for n in wnt.nodes if n.bl_idname == "ShaderNodeOutputWorld")
wnt.links.new(env.outputs["Color"], bg.inputs["Color"])
wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])
bg.inputs["Strength"].default_value = 1.0
```

Rotar el HDRI: `ShaderNodeTexCoord.Generated` → `ShaderNodeMapping` → `env.inputs["Vector"]`, y girar
en `mapping.inputs["Rotation"]`. Para conservar la iluminación pero eliminar el fondo visible:
`scene.render.film_transparent = True` (y `color_mode='RGBA'` en la salida).

## 9. Cámara

```python
cam_data = bpy.data.cameras.get("BKB_Cam") or bpy.data.cameras.new("BKB_Cam")
cam_data.lens = 85.0                 # mm; escribir `angle` es equivalente y recalcula `lens`
cam_data.sensor_fit = "HORIZONTAL"   # encuadre estable frente a cambios de resolución
cam_data.sensor_width = 36.0
cam_data.clip_start, cam_data.clip_end = 0.1, 500.0
cam_data.dof.use_dof = True
cam_data.dof.focus_object = obj      # si se asigna, focus_distance se ignora
cam_data.dof.aperture_fstop = 2.0

cam = bpy.data.objects.get("BKB_Cam")
if cam is None or cam.data != cam_data:
    cam = bpy.data.objects.new("BKB_Cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
bpy.context.scene.camera = cam       # sin esto, el render no sabe por dónde mirar
```

Para encuadrar sin mover la cámara físicamente se usan `shift_x` / `shift_y`; para arquitectura son
preferibles a inclinar la cámara porque no introducen convergencia
([bpy.types.Camera](https://docs.blender.org/api/current/bpy.types.Camera.html)).

## 10. Ajustes de escena y motor

```python
scene = bpy.context.scene
r = scene.render
r.resolution_x, r.resolution_y = 1920, 1080
r.resolution_percentage = 100          # el 50% olvidado es el bug más común de salida
r.film_transparent = False
scene.view_settings.exposure = 0.0

vt = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
for candidate in ("AgX", "Filmic", "Standard"):
    if candidate in vt:
        scene.view_settings.view_transform = candidate
        break
```

El enum de `view_transform` lo aporta la configuración OCIO y la API solo documenta `'NONE'`, así que
se introspecciona ([bpy.types.ColorManagedViewSettings](https://docs.blender.org/api/current/bpy.types.ColorManagedViewSettings.html),
[release notes 5.0 Color Management](https://developer.blender.org/docs/release_notes/5.0/color_management/)).

### EEVEE

```python
scene.render.engine = resolve_eevee(scene)
ev = scene.eevee
ev.taa_render_samples = 64
ev.use_raytracing = True               # 4.2+; coste alto, mejora reflejos y SSS
ev.use_shadows = True
ev.shadow_ray_count = 2
```

### Cycles

```python
scene.render.engine = "CYCLES"
c = scene.cycles
c.samples = 128                        # umbral de aviso de GOV-005 para tests
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.01
c.use_denoising = True
den = [i.identifier for i in c.bl_rna.properties["denoiser"].enum_items]
c.denoiser = "OPENIMAGEDENOISE" if "OPENIMAGEDENOISE" in den else den[0]
c.max_bounces = 8
c.sample_clamp_indirect = 10.0         # mata fireflies sin aplanar la luz directa
```

El enum `denoiser` depende de build y hardware (OptiX exige GPU NVIDIA configurada), por eso se
introspecciona antes de asignar; los identificadores y valores por defecto están en
`data/engines-and-versions.yaml`, extraídos de
[properties.py del add-on Cycles](https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/addon/properties.py)
y del [manual de Cycles](https://docs.blender.org/manual/en/latest/render/cycles/index.html).

## 11. Salida: formato y ruta

```python
im = scene.render.image_settings
if hasattr(im, "media_type"):            # 5.0+
    im.media_type = "IMAGE"              # SIEMPRE antes de file_format
im.file_format = "PNG"
im.color_mode = "RGBA"
im.color_depth = "16"
im.compression = 15
scene.render.filepath = "//render/shot_a_####"
scene.render.use_file_extension = True
```

`media_type` filtra los `file_format` admitidos, de modo que fijarlo después deja el formato en un
valor incoherente ([bpy.types.ImageFormatSettings](https://docs.blender.org/api/current/bpy.types.ImageFormatSettings.html)).
Los `#` del `filepath` definen el padding de frame; si no hay ninguno, Blender añade la numeración al
final en animación ([bpy.types.RenderSettings](https://docs.blender.org/api/current/bpy.types.RenderSettings.html)).

## 12. Renderizar y comprobar que existe el archivo

`bpy.ops.render.render` es uno de los pocos casos donde no hay alternativa en la API de datos
(INV-02, excepción declarada).

```python
import os

scene.render.filepath = "//render/still_test"
bpy.ops.render.render(write_still=True)        # sin write_still NO se escribe nada

path = bpy.path.abspath(scene.render.filepath)
ext = scene.render.file_extension
assert os.path.isfile(path + ext), f"no se escribió {path + ext}"
assert os.path.getsize(path + ext) > 0
```

Para secuencia: `bpy.ops.render.render(animation=True)` ignora `write_still`, usa
`scene.frame_start`/`frame_end` y escribe un archivo por frame. Antes de lanzar, cuenta los frames:
GOV-005 fija aviso en 50 y bloqueo (confirmación del usuario) en 500.

## 13. Checklist de cierre

| Comprobación | Bloque |
|---|---|
| Ranuras sin `None`, salida de material conectada | V-MAT |
| Imágenes con `has_data` o ruta existente; `Non-Color` donde toca | V-MAT |
| `bl_idname` esperados, entradas requeridas conectadas | V-NODE |
| Motor, device, resolución, `resolution_percentage`, rango | V-RENDER |
| Archivo en disco, tamaño > 0, extensión coherente | V-RENDER |
| Nada creado con `users == 0` | INV-11 |
