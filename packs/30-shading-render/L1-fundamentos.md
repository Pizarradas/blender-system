---
id: SHD-L1
title: Fundamentos de shading, iluminación, cámara y render
pack: SHD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
---

# L1 · Fundamentos

Este nivel establece el modelo mental. Sin él, cualquier script de materiales o render funciona por
casualidad. El detalle procedimental está en `L2-operativo.md`.

## 1. Todo lo de este dominio son data-blocks

Un material no es una propiedad del objeto: es un data-block (`bpy.data.materials`) referenciado
desde una ranura. Lo mismo vale para `bpy.data.images`, `bpy.data.lights`, `bpy.data.cameras`,
`bpy.data.worlds` y, en 5.x, para el árbol de compositing, que vive en `bpy.data.node_groups`.

Consecuencias directas:

- **Compartir es lo normal, duplicar es la excepción.** Asignar el mismo material a diez objetos es
  una asignación de referencia, no diez copias. Si el objetivo es "cambiar el color del cubo",
  primero hay que saber cuántos usuarios tiene ese material (`material.users`), o el cambio se
  propaga a toda la escena.
- **La identidad es la referencia, no el nombre** (INV-04). `bpy.data.materials["Metal"]` puede
  resolver a otro data-block después de un `append` que provoque `Metal.001`.
- **Lo que queda sin usuarios es basura** (INV-11). Materiales, imágenes y node groups con
  `users == 0` desaparecen al guardar y reabrir; crear y descartar sin limpiar deja la escena sucia.

## 2. Ranuras de material: `object` frente a `object.data`

Existen dos colecciones y una propiedad que decide cuál manda:

```python
obj.material_slots        # ranuras del OBJETO (bpy.types.MaterialSlot)
obj.data.materials        # lista de materiales del DATA (mesh/curve/...)
obj.material_slots[i].link   # 'DATA' (por defecto) o 'OBJECT'
```

Con `link == 'DATA'` el material efectivo se lee de `obj.data.materials[i]`, así que todos los
objetos que comparten esa malla comparten materiales. Con `link == 'OBJECT'` el material vive en la
ranura del objeto y permite que dos objetos con la misma malla tengan materiales distintos; el valor
por defecto es `'DATA'` ([bpy.types.MaterialSlot](https://docs.blender.org/api/current/bpy.types.MaterialSlot.html)).

La ranura que se aplica a cada cara la decide `polygon.material_index`, que es un índice a la lista
de ranuras. Añadir un material al final no cambia el aspecto de nada: hay que asignar los índices.
Y borrar una ranura intermedia desplaza los índices de todas las posteriores.

## 3. El árbol de nodos y la deriva de `use_nodes`

Un material moderno se define por su `node_tree` (un `ShaderNodeTree`) cuya salida es un
`ShaderNodeOutputMaterial` conectado por su socket `Surface`.

Aquí hay una bifurcación de versión que hay que respetar:

- En **4.5** un material nuevo tiene `node_tree is None` hasta que se pone `use_nodes = True`.
- En **5.0+** `Material.use_nodes` está **deprecado**: siempre devuelve `True`, asignarlo no tiene
  efecto y desaparece en 6.0. Lo mismo para `World.use_nodes` y `Scene.use_nodes`
  ([bpy.types.Material](https://docs.blender.org/api/current/bpy.types.Material.html),
  [release notes 5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)).

El código que debe funcionar en las dos ramas escribe `use_nodes = True` solo si la propiedad existe
y no está deprecada, o directamente comprueba `node_tree` y actúa en consecuencia (BKB-SHD-L1-002).

## 4. Nodos: `bl_idname` exactos y sockets por nombre

Los nodos se crean con su clase registrada, no con su etiqueta de UI:

```python
nt = mat.node_tree
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")   # no "Principled BSDF"
tex  = nt.nodes.new("ShaderNodeTexImage")         # no "Image Texture"
```

Los identificadores de este dominio están catalogados en `data/shader-nodes.yaml`. Dos trampas de
base:

1. **Los nombres de socket cambian entre versiones.** Blender 4.0 renombró media docena de entradas
   del Principled BSDF: `Subsurface` → `Subsurface Weight`, `Specular` → `Specular IOR Level`,
   `Transmission` → `Transmission Weight`, `Coat` → `Coat Weight`, `Sheen` → `Sheen Weight`,
   `Emission` → `Emission Color`, y `Subsurface Color` desapareció
   ([release notes 4.0 Python API](https://developer.blender.org/docs/release_notes/4.0/python_api/)).
   En 5.2 el nodo sigue el modelo OpenPBR y añade entradas como `Thin Wall` y un panel *Thin Film*
   ([manual: Principled BSDF](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html)).
2. **Un socket que no existe no falla al escribir: falla al leer.** `node.inputs["Specular"]` lanza
   `KeyError`, pero un `try/except` silencioso deja el material sin especular y nadie se entera. La
   norma es introspeccionar `node.inputs.keys()` antes de conectar (BKB-SHD-L1-003).

Cuando dos sockets comparten nombre (los dos `Shader` de `ShaderNodeMixShader`, los sockets tipados
de `ShaderNodeMix`) el acceso por nombre devuelve solo el primero: ahí se conecta por índice.

## 5. Imágenes: el color space es parte del significado

Una textura es un `Image` data-block más un `ShaderNodeTexImage` que lo referencia. Lo que convierte
una textura en correcta o incorrecta es su interpretación:

- Datos de color (base color, HDRI) → espacio de color de display/escena (`'sRGB'` y similares).
- Datos que no son color (roughness, metallic, normal, displacement, máscaras, ID) → **`'Non-Color'`**.

Aplicar la curva sRGB a un mapa de roughness cambia todos los valores intermedios y produce
materiales que "casi" funcionan pero nunca cuadran ([manual: Color Management](https://docs.blender.org/manual/en/latest/render/color_management.html)).
El enum de `image.colorspace_settings.name` lo define la configuración OCIO, así que es dinámico:
se lee, no se asume.

Además, un `Image` puede existir sin píxeles. `image.has_data` en `False` con un `filepath` que no
resuelve es la causa habitual del render en magenta o negro
([bpy.types.Image](https://docs.blender.org/api/current/bpy.types.Image.html)).

## 6. PBR: qué significa cada canal

- **Metallic** es binario en la práctica: 0 (dieléctrico) o 1 (conductor). Los valores intermedios
  solo tienen sentido en máscaras de mezcla o transiciones de desgaste.
- **Roughness** es rugosidad, no brillo, y es percepcionalmente no lineal: los cambios interesantes
  están entre 0.1 y 0.5.
- **IOR** gobierna el reflejo de los dieléctricos. En el modelo actual el especular se controla por
  `IOR` y `Specular IOR Level` es un ajuste secundario, no la palanca principal.
- **Normal map**: se conecta *a través* de `ShaderNodeNormalMap`, nunca directo al socket `Normal`.
  Ese nodo necesita saber el espacio (`space`, por defecto `'TANGENT'`) y, si hay varios UV, el
  `uv_map` correcto ([bpy.types.ShaderNodeNormalMap](https://docs.blender.org/api/current/bpy.types.ShaderNodeNormalMap.html)).
- **Bump vs displacement**: bump perturba la normal y no cambia la silueta; displacement mueve
  geometría de verdad y en Cycles requiere `material.displacement_method` distinto de `'BUMP'` y
  subdivisión. EEVEE no ofrece displacement puro: recae en el modo combinado
  ([release notes 4.2 EEVEE](https://developer.blender.org/docs/release_notes/4.2/eevee/)).

## 7. Motores: tres identificadores y un enum dinámico

`scene.render.engine` acepta los motores registrados en la build. Los de serie son `CYCLES`,
`BLENDER_WORKBENCH` y EEVEE, cuyo identificador **cambió de rama**:

| Versión | Identificador de EEVEE |
|---|---|
| ≤ 4.1 | `BLENDER_EEVEE` (EEVEE legacy) |
| 4.2 – 4.5 | `BLENDER_EEVEE_NEXT` |
| 5.0+ | `BLENDER_EEVEE` (la reescritura pasa a ocupar el nombre corto) |

El renombrado está documentado en las [release notes de EEVEE 5.0](https://developer.blender.org/docs/release_notes/5.0/eevee/)
y en las [de Python API 5.0](https://developer.blender.org/docs/release_notes/5.0/python_api/); la
API 5.2 lista `BLENDER_EEVEE` como valor por defecto de
[RenderSettings.engine](https://docs.blender.org/api/current/bpy.types.RenderSettings.html).
Escribir el identificador equivocado lanza `TypeError` o selecciona otro motor en silencio: se
resuelve leyendo el enum vivo (BKB-SHD-L1-001).

Diferencia conceptual: Cycles es un path tracer físicamente basado que converge con muestras; EEVEE
es un rasterizador que aproxima. Muchas cosas no se trasladan: EEVEE trabaja con efectos en espacio
de pantalla y no puede ver lo que está fuera del frustum, sus volúmenes son single-scattering y solo
se evalúan para rayos de cámara, y no existe render por CPU
([manual: EEVEE Limitations](https://docs.blender.org/manual/en/latest/render/eevee/limitations.html)).
La lista operativa de lo que no cruza está en `data/engines-and-versions.yaml`.

## 8. Luces: unidades distintas por tipo

`Light` es la clase base con `color`, `exposure`, `normalize`, `temperature` y `use_shadow`, pero
`energy` **no está en la base**: vive en cada subclase, y su unidad cambia. Point, Spot y Area miden
potencia radiante en **W**; Sun mide irradiancia en **W/m²**
([manual: Light Object](https://docs.blender.org/manual/en/latest/render/lights/light_object.html),
[bpy.types.SunLight](https://docs.blender.org/api/current/bpy.types.SunLight.html)). Copiar el
número de una a otra no es un ajuste fino: es un error de magnitud.

El tamaño de la luz controla la suavidad de la sombra: `shadow_soft_size` en Point y Spot, `size`
y `size_y` en Area, `angle` en Sun. Con `normalize` activo (por defecto) agrandar la luz suaviza sin
cambiar la energía total emitida.

## 9. Cámara: una sola magnitud con dos representaciones

`camera.lens` (mm) y `camera.angle` (radianes) describen lo mismo y están acopladas: escribir una
recalcula la otra. `lens_unit` solo decide qué se edita en la interfaz. El encuadre real depende
además de `sensor_fit`: en `'AUTO'` el campo de visión se aplica al lado mayor de la resolución, de
modo que pasar de 1920×1080 a 1080×1920 reencuadra el plano sin haber tocado la cámara
([bpy.types.Camera](https://docs.blender.org/api/current/bpy.types.Camera.html)).

El desenfoque vive en `camera.dof`: `use_dof`, `focus_object` o `focus_distance`, y
`aperture_fstop` (menor = más desenfoque). Si `focus_object` está asignado, `focus_distance` se
ignora ([bpy.types.CameraDOFSettings](https://docs.blender.org/api/current/bpy.types.CameraDOFSettings.html)).

Y la cámara que se usa al renderizar es `scene.camera`, no la seleccionada.

## 10. Color management: el render no es la imagen

El pipeline es: valores lineales de escena → *view transform* → display. El view transform
(`scene.view_settings.view_transform`) no es cosmética: AgX, Filmic, Standard o Khronos PBR Neutral
producen imágenes distintas del mismo render, y en 5.0 se añadieron vistas ACES y el concepto de
*working space* configurable ([release notes 5.0 Color Management](https://developer.blender.org/docs/release_notes/5.0/color_management/)).
Ese enum lo define la configuración OCIO, por lo que la API solo documenta `'NONE'`: hay que
introspeccionar los items reales antes de asignar.

Corolario práctico: guardar en OpenEXR conserva los valores lineales de escena (el view transform no
se aplica destructivamente); guardar en PNG o JPEG hornea la vista. Comparar un EXR con un PNG del
mismo render y concluir que "el render cambió" es un error de lectura, no de escena.

## 11. Salida: nada se escribe si no se pide

`bpy.ops.render.render()` sin argumentos renderiza y deja el resultado en
`bpy.data.images['Render Result']`. Para obtener un archivo hay que pedir `write_still=True` (still)
o `animation=True` (secuencia), y en el segundo caso la ruta y el rango los toma de la escena
([bpy.ops.render](https://docs.blender.org/api/current/bpy.ops.render.html)). El `filepath` empieza
por `//` (relativo al .blend) y los `#` definen el padding de la numeración de frame
([bpy.types.RenderSettings](https://docs.blender.org/api/current/bpy.types.RenderSettings.html)).

En 5.0 apareció un paso previo obligatorio: `image_settings.media_type`
(`'IMAGE'` / `'MULTI_LAYER_IMAGE'` / `'VIDEO'`) filtra los `file_format` válidos, así que se fija
**antes** ([bpy.types.ImageFormatSettings](https://docs.blender.org/api/current/bpy.types.ImageFormatSettings.html)).

## 12. Verificación mínima de este dominio

Ningún cambio de este pack se considera hecho sin al menos:

- **V-MAT** para materiales: ranuras sin `None`, salida conectada, imágenes con datos, espacios de
  color declarados.
- **V-NODE** para árboles: nodos del `bl_idname` esperado, entradas requeridas conectadas, salida
  final alcanzada.
- **V-RENDER** para render: motor y device esperados, resolución y rango correctos, fichero en disco
  con tamaño mayor que cero.

Los bloques están definidos en `governance/04-verificacion.md`. Verificar el valor que acabas de
escribir no es verificar: hay que comprobar su consecuencia.
