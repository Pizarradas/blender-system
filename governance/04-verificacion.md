---
id: GOV-004
title: Catálogo de verificación
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Verificación

Cómo demostrar que una tarea salió bien. Estos bloques son el vocabulario común de la fase VERIFY;
las recetas los referencian por nombre en lugar de reinventarlos.

## Primitivas

```python
import bpy

def d(obj):  # mesh evaluado, con modificadores aplicados en memoria
    dg = bpy.context.evaluated_depsgraph_get()
    return obj.evaluated_get(dg)

def counts(obj):
    me = d(obj).to_mesh()
    try:
        return {"verts": len(me.vertices), "edges": len(me.edges),
                "faces": len(me.polygons), "tris": len(me.loop_triangles)}
    finally:
        d(obj).to_mesh_clear()

def census():
    return {k: len(getattr(bpy.data, k)) for k in
            ("objects", "meshes", "materials", "images", "node_groups",
             "actions", "armatures", "collections")}

def orphans():
    return {k: [x.name for x in getattr(bpy.data, k) if x.users == 0]
            for k in ("meshes", "materials", "images", "node_groups", "actions")}
```

## V-GEO · Geometría

| Check | Cómo |
|---|---|
| Conteos esperados | `counts(obj)` antes/después, con delta declarado |
| Sin caras degeneradas | área de cada `polygon.area > 1e-8` |
| Sin verts sueltos | todo vértice pertenece al menos a una arista |
| Variedad cerrada (manifold) | ninguna arista con `len(link_faces) != 2` vía `bmesh` |
| Normales coherentes | signo consistente del producto `polygon.normal · dirección al centroide` en mallas convexas; si no, `mesh.validate()` y recalculado explícito |
| Escala aplicada | `obj.scale == (1,1,1)` cuando la tarea lo exige |
| Bounding box | `obj.dimensions` dentro del rango del criterio de aceptación |

## V-MOD · Modificadores

- El modificador existe, es del `type` esperado y está en la posición esperada del stack.
- `show_viewport` y `show_render` coherentes con la intención.
- Si se aplicó: el modificador ya no está en el stack **y** los conteos del mesh reflejan su efecto.

## V-NODE · Nodos (Geometry Nodes y Shader)

- El `node_group` existe y su `bl_idname` es el esperado.
- Todo socket de entrada requerido está conectado o tiene valor por defecto explícito.
- Ningún nodo con `node.mute == True` inesperado.
- No hay ciclos: el árbol evalúa sin error (`node_group.interface` accesible y la evaluación del
  objeto produce mesh sin excepción).
- El output final llega al nodo `Group Output` correspondiente.

## V-MAT · Materiales

- `obj.data.materials` tiene la longitud esperada y sin ranuras `None`.
- Cada material tiene `material.node_tree is not None` y un nodo de salida conectado. **No compruebes
  `use_nodes`**: está deprecado desde 5.0, devuelve siempre `True` y asignarlo no tiene efecto
  ([5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)).
- Rutas de imagen resueltas: para toda `bpy.data.images`, `image.has_data` es `True` o su
  `filepath` existe en disco.
- Espacio de color declarado por textura (datos no-color en `Non-Color`).

## V-ANIM · Animación y rigging

- La `Action` existe y, en 4.4+, **el slot está asignado** además de la action (ver `GOV-002` §3).
- Número de keyframes por F-Curve y frames exactos coincidentes con lo pedido.
- Rango de frames de la escena cubre la animación creada.
- Bones: jerarquía padre-hijo esperada, sin bones huérfanos, `use_deform` coherente.
- Pesos: todo vértice deformable tiene suma de pesos > 0; ningún grupo vacío no intencionado.
- Sin dependencias cíclicas en constraints ni drivers.

## V-RENDER · Render y salida

- `scene.render.engine` es el esperado y el device también.
- Resolución, `resolution_percentage`, fps y rango de frames coincidentes.
- El fichero de salida existe, tamaño > 0 y la extensión corresponde al formato configurado.
- Para secuencias: el número de ficheros escritos coincide con el número de frames.

## V-PERF · Rendimiento

- Recuento de elementos evaluados por debajo del umbral declarado (`05-limites-y-seguridad.md`).
- Tiempo de evaluación del depsgraph medido antes y después si la tarea afecta a interactividad.

## Antipatrones de verificación

- Verificar con `print` y leerlo como éxito. Sin aserción no hay verificación.
- Verificar sobre el mesh original cuando el efecto está en el evaluado.
- Verificar el valor que acabas de escribir en lugar de su consecuencia.
- Reintentar la operación fallida sin diagnosticar. Prohibido por `GOV-001`.
