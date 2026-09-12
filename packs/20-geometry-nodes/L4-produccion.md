---
id: BKB-GEO-L4
title: Geometry Nodes en producción: headless, bake, rendimiento y pipeline
pack: GEO
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
---

# L4 · Producción

Entra aquí cuando hay volumen, repetición, pipeline o una restricción de rendimiento: generar N
variantes, ejecutar en `--background`, hornear una simulación, reutilizar un árbol entre ficheros o
diagnosticar un cuelgue.

---

## 1. Headless: qué no existe

En `blender --background` no hay editor de nodos, no hay spreadsheet y no hay `Viewer`. La
depuración se hace por datos:

| En sesión interactiva | En headless |
|---|---|
| Nodo `Viewer` + Spreadsheet | `Store Named Attribute` temporal + lectura del evaluado |
| Aviso pintado sobre el nodo | `mod.node_warnings` |
| Mirar el viewport | `counts(obj)` sobre el objeto evaluado |
| Arrastrar un valor | `mod.properties.inputs[...]` / `mod[identifier]` |

Patrón base de lectura, con liberación obligatoria de la malla temporal:

```python
import bpy

def evaluated_counts(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        return {"verts": len(me.vertices), "edges": len(me.edges),
                "faces": len(me.polygons)}
    finally:
        ev.to_mesh_clear()        # sin esto, fuga de memoria por iteración
```

Antes de leer avisos hace falta una evaluación: `obj.update_tag()` seguido de
`bpy.context.view_layer.update()`. Sin eso `node_warnings` puede estar vacío aunque el árbol tenga
errores.

## 2. Generación por lotes

Para N variantes del mismo árbol, **no** dupliques el árbol: expón los parámetros y varía el
modifier por objeto. Un árbol compartido entre 200 objetos ocupa un árbol.

```python
import bpy

tree = bpy.data.node_groups["GN_Scatter"]
ids = {i.name: i.identifier for i in tree.interface.items_tree
       if i.item_type == 'SOCKET' and i.in_out == 'INPUT'}
NEW_API = bpy.app.version >= (5, 2, 0)

def set_value(mod, identifier, value):
    if NEW_API and hasattr(mod, "properties"):
        mod.properties.inputs[identifier].value = value
    else:
        mod[identifier] = value

for index, obj in enumerate(o for o in bpy.data.objects if o.type == 'MESH'):
    mod = next((m for m in obj.modifiers
                if m.type == 'NODES' and m.node_group == tree), None) \\
          or obj.modifiers.new("GN_Scatter", 'NODES')
    mod.node_group = tree
    set_value(mod, ids["Density"], 4.0 + index)
    set_value(mod, ids["Seed"], 1000 + index)     # semilla distinta y reproducible
```

Solo duplica el árbol (`tree.copy()`) cuando la **topología del árbol** deba cambiar, no cuando
cambien valores. Y recuerda que `tree.copy()` deja un árbol con `users == 0` hasta que lo asignas.

## 3. Reutilizar árboles entre ficheros

- Un `GeometryNodeTree` es un data-block: se puede *append* o *link* desde otro `.blend`.
- Con **link**, el árbol es de solo lectura: no puedes añadirle sockets, pero sí variar los
  parámetros del modifier. Es la forma correcta de compartir una librería de árboles.
- Marca `tree.use_fake_user = True` en las librerías para que el árbol sobreviva aunque ningún
  objeto lo use en ese momento.
- Los `identifier` de los sockets se conservan al enlazar: los scripts que escriben por
  `identifier` siguen funcionando. Los que escribían por nombre no funcionaban ya.
- Un árbol guardado en 5.2 y abierto en 4.5 pierde los nodos que no existan en 4.5
  (`NodeUndefined`). Para intercambio con 4.5, restringe el árbol a nodos con
  `version_min: "4.5"` en `data/nodes-catalog.yaml`.

## 4. Bake

El horneado se configura por modifier
([NodesModifierBake](https://docs.blender.org/api/current/bpy.types.NodesModifierBake.html)):

| Propiedad | Valores |
|---|---|
| `bake_mode` | `ANIMATION`, `STILL` |
| `bake_target` (por bake) | `INHERIT`, `PACKED`, `DISK` |
| `bake_target` (modifier) | `PACKED`, `DISK` |
| `frame_start`, `frame_end` | rango, con `use_custom_simulation_frame_range` |
| `directory`, `use_custom_path` | ruta en disco |
| `bake_id`, `node` | identidad del nodo horneado |

Reglas de producción:

1. **Declara el coste antes.** Aviso a partir de 100 frames, bloqueo a partir de 500
   (`data/cost-thresholds.yaml`). Multiplica por el coste por frame, no cuentes solo frames.
2. **Escribir a disco es irreversible fuera de Blender** (`GOV-005`): exige confirmación explícita
   del usuario y comprobación de que la ruta no existe o se versiona.
3. **El caché no es formato de intercambio.** Los datos horneados no se garantizan legibles en otra
   versión de Blender; el `.blend` y su caché viajan juntos, o se rehornea tras actualizar.
4. `PACKED` mete el caché en el `.blend` (fichero grande, autocontenido); `DISK` lo deja fuera
   (fichero ligero, dependencia externa). Elige según el pipeline y dilo en el informe.
5. Tras hornear, verifica que el rango horneado coincide con el declarado y que el resultado en el
   frame final es el esperado.

## 5. Rendimiento: qué medir y cómo

Magnitudes y umbrales (`GOV-005`, traducidos en `data/cost-thresholds.yaml`):

| Magnitud | Aviso | Bloqueo |
|---|---|---|
| Vértices evaluados por objeto | 1 M | 10 M |
| Instancias generadas | 100 k | 1 M |
| Niveles de Subdivision Surface en viewport | 3 | 5 |
| Frames de simulación a hornear | 100 | 500 |

Nodos de coste no lineal: `Realize Instances`, `Subdivision Surface`, `Subdivide Mesh`,
`Mesh Boolean`, `Merge by Distance`, `Geometry Proximity`, `Distribute Points on Faces` con
`POISSON`, y cualquier zona con muchas iteraciones.

Estimación antes de ejecutar, no después:

```python
area = sum(p.area for p in obj.data.polygons)
estimated_points = int(area * density)
estimated_verts = estimated_points * verts_per_instance
if estimated_verts > 10_000_000:
    raise RuntimeError(f"{estimated_verts} vértices: umbral de bloqueo, pide confirmación")
```

Medición del coste real de la evaluación:

```python
import time, bpy

t0 = time.perf_counter()
obj.update_tag()
bpy.context.view_layer.update()
elapsed = time.perf_counter() - t0
print(f"evaluación: {elapsed*1000:.1f} ms")
```

No existe una vía Python verificada para contar las instancias del resultado de un modifier `NODES`
sin realizarlas; esa medición está marcada `experimental` en `data/cost-thresholds.yaml`. Estima
desde la entrada (puntos × instancias por punto) y contrasta con el nodo `Domain Size`.

## 6. Optimizaciones que sí cambian el resultado

- **No realizar.** La optimización de mayor impacto del dominio (`BKB-GEO-L3-009`).
- **Mover el coste fuera del árbol.** Un `SUBSURF` como modifier posterior se puede desactivar en
  viewport de forma independiente; dentro del árbol, no.
- **`Is Viewport`.** `GeometryNodeIsViewport` permite densidad baja en viewport y alta en render, a
  cambio de que lo que ves no sea lo que renderizas: documéntalo en el informe.
- **Switch temprano.** Ramificar con `Switch`/`Index Switch` sobre geometría evita evaluar la rama
  descartada; ramificar al final no.
- **`Domain Size` en vez de realizar** para contar.
- **Bake de la parte estable** del árbol con el nodo `Bake`, dejando dinámica solo la parte final.
- **`Field to List` antes que `Closure to List`** cuando ambos sirven, en 5.x: el primero es más
  barato.

## 7. Integración en pipeline

- **Prefijo de nombres.** Todo data-block creado por el script lleva prefijo propio (`GN_`, `gn_`)
  para poder auditarlo y limpiarlo sin tocar lo del usuario.
- **Idempotencia obligatoria.** Un script de pipeline se ejecuta muchas veces: reutiliza árboles y
  modificadores existentes en lugar de crear `...001` (`BKB-GEO-L2-005`).
- **Informe con IDs.** El informe final cita las reglas y recetas aplicadas y los conteos antes y
  después.
- **Sin operadores.** En headless, `bpy.ops` depende de un contexto que a menudo no existe. Cuando
  sea inevitable, `bpy.context.temp_override(...)` (`INV-02`).
- **Snapshot antes de lo destructivo.** Aplicar el modifier (`object.modifier_apply`) es destructivo:
  exige snapshot previo (`GOV-005`). Un árbol sin aplicar siempre es reversible; aplicado, no.
- **Versión declarada.** Registra `bpy.app.version_string` junto al resultado. Con los cambios de
  `Random Value` en 5.0 y de identificadores de socket en 5.2, un resultado sin versión declarada no
  es reproducible.

## 8. Aplicar el árbol: cuándo y con qué cuidado

Aplicar convierte el resultado en malla real y descarta el árbol del stack. Es la operación
destructiva típica del dominio.

Antes de aplicar:

1. Comprueba que el resultado cabe en los umbrales de vértices (el aplicado materializa todo,
   incluidas las instancias).
2. Haz snapshot (`GOV-005` §3).
3. Avisa de que los atributos anónimos no sobreviven y que los named attributes pasan a ser
   atributos reales de la malla.
4. Después, verifica: el modifier ya no está en el stack **y** los conteos de la malla reflejan su
   efecto (V-MOD).

Alternativa no destructiva cuando solo se quiere exportar: exportar el objeto con modificadores
evaluados, o `to_mesh()` sobre el evaluado y crear un objeto nuevo, dejando el original intacto.

## 9. Lista de comprobación de entrega

Antes de dar por terminada una tarea de este pack:

- [ ] El árbol existe, es `GeometryNodeTree` y tiene `users >= 1`.
- [ ] `mod.node_warnings` está vacío tras `view_layer.update()`.
- [ ] Todos los links son `is_valid`; ningún nodo `NodeUndefined`; ningún `mute` inesperado.
- [ ] Los parámetros expuestos se escriben por `identifier`, con rama de versión.
- [ ] Los atributos propios llevan prefijo y no colisionan con built-ins ni vertex groups.
- [ ] No hay `Realize Instances` sin justificación escrita.
- [ ] Las semillas están fijadas y la versión de Blender queda registrada.
- [ ] Los conteos evaluados están por debajo del umbral declarado y se citan en el informe.
- [ ] Si hay simulación: rango de frames recorrido explícitamente y bake declarado.
- [ ] Lo no verificable contra documentación oficial queda marcado `experimental` en el informe.
