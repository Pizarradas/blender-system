# INDEX.md — índice generado

> Generado por `tools/build_index.py`. **No editar a mano.**
> Última generación: 2026-09-12

Consulta este índice para localizar la regla o receta aplicable antes de cargar cuerpos completos. La gobernanza está en [`governance/AGENTS.md`](governance/AGENTS.md).

## CORE — Fundamentos

Routing: [`packs/00-core/AGENTS.md`](packs/00-core/AGENTS.md) · 17 reglas · 7 recetas

### Reglas

| ID | Nivel | Título | Autoridad | Versión | Verificación |
|---|---|---|---|---|---|
| [`BKB-CORE-L1-001`](packs/00-core/rules/bkb-core-l1-001-leer-datos-por-bpy-data.md) | L1 | Lee y escribe datos por bpy.data; usa bpy.context solo para saber qué mira el usuario | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L1-002`](packs/00-core/rules/bkb-core-l1-002-referencias-no-nombres.md) | L1 | Identifica data-blocks por referencia o session_uid, nunca por el nombre que pediste | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L1-003`](packs/00-core/rules/bkb-core-l1-003-enlazar-objeto-a-coleccion.md) | L1 | Enlaza todo objeto creado a una colección en el mismo paso de creación | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L1-004`](packs/00-core/rules/bkb-core-l1-004-borrado-seguro-sin-huerfanos.md) | L1 | Borra data-blocks comprobando usuarios y cierra la tarea sin huérfanos nuevos | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L2-005`](packs/00-core/rules/bkb-core-l2-005-temp-override-completo.md) | L2 | Si un operador es inevitable, invócalo con temp_override explícito y verifica el efecto | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L2-006`](packs/00-core/rules/bkb-core-l2-006-escribir-transform-por-matrices.md) | L2 | Coloca objetos con matrix_world y reserva location/rotation/scale para objetos sin padre | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L2-007`](packs/00-core/rules/bkb-core-l2-007-rotation-mode-antes-de-escribir.md) | L2 | Fija rotation_mode antes de escribir cualquier canal de rotación | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L2-008`](packs/00-core/rules/bkb-core-l2-008-parenting-con-matrix-parent-inverse.md) | L2 | Al emparentar por API de datos, fija matrix_parent_inverse para conservar la transformación | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L2-016`](packs/00-core/rules/bkb-core-l2-016-unidades-y-scale-length.md) | L2 | Trabaja en metros del sistema de escena y no modifiques unit_settings sin petición explícita | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L3-009`](packs/00-core/rules/bkb-core-l3-009-actualizar-view-layer-antes-de-leer.md) | L3 | Actualiza el view layer antes de leer cualquier dato derivado de una escritura | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L3-010`](packs/00-core/rules/bkb-core-l3-010-evaluated-get-y-to-mesh.md) | L3 | Mide geometría sobre el objeto evaluado y libera siempre con to_mesh_clear | norma | 4.5+ | V-GEO, V-PERF |
| [`BKB-CORE-L3-011`](packs/00-core/rules/bkb-core-l3-011-no-guardar-referencias-evaluadas.md) | L3 | No conserves referencias a datos evaluados ni a instancias entre pasos | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L3-012`](packs/00-core/rules/bkb-core-l3-012-introspeccion-antes-de-usar-api.md) | L3 | Comprueba por introspección que la propiedad, el enum o el operador existen antes de usarlos | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L3-017`](packs/00-core/rules/bkb-core-l3-017-aislar-datos-multiusuario.md) | L3 | Aísla los datos multiusuario antes de mutarlos | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L4-013`](packs/00-core/rules/bkb-core-l4-013-headless-cli-reproducible.md) | L4 | Ejecuta en headless con --factory-startup y --python-exit-code, en el orden correcto de argumentos | norma | 4.5+ | V-PERF |
| [`BKB-CORE-L4-014`](packs/00-core/rules/bkb-core-l4-014-custom-props-vs-bpy-props-5-0.md) | L4 | Guarda el estado del agente en custom properties con prefijo BKB_ y no accedas por diccionario a propiedades ajenas | norma | 4.5+ | V-GEO |
| [`BKB-CORE-L4-015`](packs/00-core/rules/bkb-core-l4-015-link-append-override.md) | L4 | No edites datos enlazados; crea un library override o hazlos locales de forma explícita | norma | 4.5+ | V-GEO |

### Recetas

| ID | Título | Coste | Destructiva | Idempotente | Versión |
|---|---|---|---|---|---|
| [`RCP-CORE-001`](packs/00-core/recipes/rcp-core-001-censo-probe-json.md) | Censo JSON completo de la escena para la fase PROBE | low | no | sí | 4.5+ |
| [`RCP-CORE-002`](packs/00-core/recipes/rcp-core-002-objeto-namespaced-idempotente.md) | Objeto namespaced, idempotente, en su colección BKB_ | low | no | sí | 4.5+ |
| [`RCP-CORE-003`](packs/00-core/recipes/rcp-core-003-aplicar-transformacion-sin-operador.md) | Transformación aplicada a los datos sin operador ni romper hijos | medium | sí | no | 4.5+ |
| [`RCP-CORE-004`](packs/00-core/recipes/rcp-core-004-conteos-y-bbox-evaluados.md) | Conteos y bounding box de la geometría evaluada | low | no | sí | 4.5+ |
| [`RCP-CORE-005`](packs/00-core/recipes/rcp-core-005-limpieza-auditada-con-snapshot.md) | Borrado seguro de todo lo creado por el agente, con snapshot | medium | sí | sí | 4.5+ |
| [`RCP-CORE-006`](packs/00-core/recipes/rcp-core-006-runner-headless-report.md) | Ejecución headless con código de salida y REPORT en JSON | low | no | sí | 4.5+ |
| [`RCP-CORE-007`](packs/00-core/recipes/rcp-core-007-link-coleccion-y-override.md) | Colección enlazada de una librería y su library override | medium | no | sí | 4.5+ |

## MOD — Modelado y topología

Routing: [`packs/10-modeling/AGENTS.md`](packs/10-modeling/AGENTS.md) · 17 reglas · 8 recetas

### Reglas

| ID | Nivel | Título | Autoridad | Versión | Verificación |
|---|---|---|---|---|---|
| [`BKB-MOD-L1-001`](packs/10-modeling/rules/bkb-mod-l1-001-ciclo-bmesh.md) | L1 | Cierra siempre el ciclo de bmesh con to_mesh y free, y no liberes el BMesh de Edit Mode | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L1-002`](packs/10-modeling/rules/bkb-mod-l1-002-from-pydata-orden-y-normales.md) | L1 | Construye con from_pydata declarando el winding y recalcula las normales al terminar | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L1-003`](packs/10-modeling/rules/bkb-mod-l1-003-validate-es-alarma.md) | L1 | Trata un True de mesh.validate como alarma, no como éxito | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L1-004`](packs/10-modeling/rules/bkb-mod-l1-004-sharp-edges-y-custom-normals-4-1.md) | L1 | No uses auto_smooth; controla la nitidez con sharp_edge y las custom split normals por su API | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L1-005`](packs/10-modeling/rules/bkb-mod-l1-005-atributos-dominio-y-tipo.md) | L1 | Declara dominio y tipo al crear atributos y no reutilices nombres reservados | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L2-001`](packs/10-modeling/rules/bkb-mod-l2-001-modificador-idempotente-prefijado.md) | L2 | Crea modificadores con nombre prefijado BKB_ y patrón get-antes-de-new | norma | 4.5+ | V-MOD |
| [`BKB-MOD-L2-002`](packs/10-modeling/rules/bkb-mod-l2-002-orden-del-stack.md) | L2 | Impón el orden del stack explícitamente tras crear los modificadores | norma | 4.5+ | V-MOD |
| [`BKB-MOD-L2-003`](packs/10-modeling/rules/bkb-mod-l2-003-escala-uniforme-antes-de-bevel.md) | L2 | Comprueba que la escala del objeto es uniforme antes de añadir Bevel, Solidify o Shrinkwrap | norma | 4.5+ | V-MOD, V-GEO |
| [`BKB-MOD-L2-004`](packs/10-modeling/rules/bkb-mod-l2-004-boolean-manifold-y-solver.md) | L2 | Verifica manifold en los dos operandos y elige el solver de Boolean según la versión | norma | 4.5+ | V-GEO, V-MOD, V-PERF |
| [`BKB-MOD-L2-005`](packs/10-modeling/rules/bkb-mod-l2-005-doubles-y-caras-degeneradas.md) | L2 | Audita doubles y caras degeneradas antes de mutar, con tolerancia relativa al tamaño del objeto | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L2-006`](packs/10-modeling/rules/bkb-mod-l2-006-verificar-sobre-mesh-evaluado.md) | L2 | Verifica el efecto de los modificadores sobre el mesh evaluado y libera con to_mesh_clear | norma | 4.5+ | V-MOD, V-GEO |
| [`BKB-MOD-L2-007`](packs/10-modeling/rules/bkb-mod-l2-007-uv-map-y-unwrap-por-version.md) | L2 | Crea el UV map por API de datos y filtra los kwargs de uv.unwrap por versión | norma | 4.5+ | V-GEO |
| [`BKB-MOD-L3-001`](packs/10-modeling/rules/bkb-mod-l3-001-limites-de-coste-subsurf-remesh.md) | L3 | Estima el coste antes de aplicar Subdivision, Remesh o Array y aborta si supera el límite declarado | norma | 4.5+ | V-PERF, V-MOD |
| [`BKB-MOD-L3-002`](packs/10-modeling/rules/bkb-mod-l3-002-preservar-capas-ante-remesh.md) | L3 | Haz snapshot y reporta las capas de datos antes de cualquier remesh destructivo | norma | 4.5+ | V-GEO, V-PERF |
| [`BKB-MOD-L3-003`](packs/10-modeling/rules/bkb-mod-l3-003-no-copiar-enums-entre-bmesh-y-modificador.md) | L3 | No copies identificadores de enum entre bmesh.ops y el modificador equivalente | norma | 4.5+ | V-MOD, V-GEO |
| [`BKB-MOD-L4-001`](packs/10-modeling/rules/bkb-mod-l4-001-aplicar-modificador-con-snapshot.md) | L4 | Aplica modificadores solo con snapshot previo, temp_override y control de multiusuario | norma | 4.5+ | V-MOD, V-GEO |
| [`BKB-MOD-L4-002`](packs/10-modeling/rules/bkb-mod-l4-002-lote-con-aislamiento-e-higiene.md) | L4 | Procesa lotes con aislamiento por objeto, escritura por bloque y auditoría de data-blocks | norma | 4.5+ | V-PERF, V-GEO, V-MOD |

### Recetas

| ID | Título | Coste | Destructiva | Idempotente | Versión |
|---|---|---|---|---|---|
| [`RCP-MOD-001`](packs/10-modeling/recipes/rcp-mod-001-mesh-desde-listas.md) | Mesh construido desde listas de vértices y caras, validado y con normales coherentes | low | no | sí | 4.5+ |
| [`RCP-MOD-002`](packs/10-modeling/recipes/rcp-mod-002-informe-salud-topologica.md) | Informe de salud topológica de una malla, sin mutar nada | low | no | sí | 4.5+ |
| [`RCP-MOD-003`](packs/10-modeling/recipes/rcp-mod-003-stack-hard-surface-idempotente.md) | Stack de hard surface idempotente en orden verificado (Mirror, Array, Boolean, Bevel, Weld) | medium | no | sí | 4.5+ |
| [`RCP-MOD-004`](packs/10-modeling/recipes/rcp-mod-004-boolean-con-validacion-y-fallback.md) | Boolean con validación previa de manifold y selección de solver por versión | medium | no | sí | 4.5+ |
| [`RCP-MOD-005`](packs/10-modeling/recipes/rcp-mod-005-nitidez-por-angulo-sin-auto-smooth.md) | Nitidez por ángulo en 4.1+ sin auto_smooth, con rama destructiva y rama por modificador | low | no | sí | 4.5+ |
| [`RCP-MOD-006`](packs/10-modeling/recipes/rcp-mod-006-uv-map-unwrap-y-auditoria.md) | UV map creado, desenvuelto y auditado (escala de texel y solape de islas) | medium | sí | sí | 4.5+ |
| [`RCP-MOD-007`](packs/10-modeling/recipes/rcp-mod-007-limpieza-con-bmesh.md) | Limpieza de mesh con bmesh (doubles, geometría suelta, caras degeneradas) con conteos antes y después | low | sí | sí | 4.5+ |
| [`RCP-MOD-008`](packs/10-modeling/recipes/rcp-mod-008-retopologia-voxel-remesh-con-presupuesto.md) | Retopología por voxel remesh con presupuesto declarado y capas de datos inventariadas | high | sí | no | 4.5+ |

## GEO — Geometry Nodes y procedural

Routing: [`packs/20-geometry-nodes/AGENTS.md`](packs/20-geometry-nodes/AGENTS.md) · 13 reglas · 7 recetas

### Reglas

| ID | Nivel | Título | Autoridad | Versión | Verificación |
|---|---|---|---|---|---|
| [`BKB-GEO-L1-001`](packs/20-geometry-nodes/rules/bkb-geo-l1-001-verificar-bl-idname-antes-de-crear-nodos.md) | L1 | Verifica el bl_idname contra el registro antes de llamar a nodes.new | norma | 4.5+ | V-NODE |
| [`BKB-GEO-L1-002`](packs/20-geometry-nodes/rules/bkb-geo-l1-002-crear-node-group-con-group-input-output.md) | L1 | Crea el node group de tipo GeometryNodeTree y anade Group Input/Output explícitamente | norma | 4.5+ | V-NODE |
| [`BKB-GEO-L1-003`](packs/20-geometry-nodes/rules/bkb-geo-l1-003-declarar-sockets-con-interface-new-socket.md) | L1 | Declara los sockets del grupo con interface.new_socket, nunca con tree.inputs | norma | 4.5+ | V-NODE |
| [`BKB-GEO-L2-004`](packs/20-geometry-nodes/rules/bkb-geo-l2-004-links-new-orden-y-sockets-homonimos.md) | L2 | Enlaza con links.new pasando primero el socket de salida y resolviendo homonimos por índice | norma | 4.5+ | V-NODE |
| [`BKB-GEO-L2-005`](packs/20-geometry-nodes/rules/bkb-geo-l2-005-asignar-node-group-a-modifier-nodes.md) | L2 | Asigna el node group a un modifier de tipo NODES de forma idempotente | norma | 4.5+ | V-MOD, V-NODE |
| [`BKB-GEO-L2-006`](packs/20-geometry-nodes/rules/bkb-geo-l2-006-escribir-inputs-del-modifier-por-identifier.md) | L2 | Escribe los inputs del modifier por identifier y ramifica entre 4.5 y 5.2 | norma | 4.5+ | V-MOD |
| [`BKB-GEO-L2-007`](packs/20-geometry-nodes/rules/bkb-geo-l2-007-store-named-attribute-explicito.md) | L2 | Usa Store Named Attribute con data_type y domain explícitos y nombre con prefijo propio | norma | 4.5+ | V-GEO, V-NODE |
| [`BKB-GEO-L2-008`](packs/20-geometry-nodes/rules/bkb-geo-l2-008-dominios-e-interpolacion-explicita.md) | L2 | Declara el dominio en el que evalúas un campo y no confíes en la interpolación implícita | norma | 4.5+ | V-GEO, V-NODE |
| [`BKB-GEO-L3-009`](packs/20-geometry-nodes/rules/bkb-geo-l3-009-instancias-frente-a-realize-instances.md) | L3 | Mantén la geometría como instancias y realiza solo cuando una operación lo exija | norma | 4.5+ | V-PERF, V-GEO |
| [`BKB-GEO-L3-010`](packs/20-geometry-nodes/rules/bkb-geo-l3-010-zonas-emparejadas-y-sin-links-salientes.md) | L3 | Empareja las zonas con pair_with_output y no saques links del interior de la zona | norma | 4.5+ | V-NODE |
| [`BKB-GEO-L3-011`](packs/20-geometry-nodes/rules/bkb-geo-l3-011-determinismo-seed-y-cambios-de-version.md) | L3 | Fija el Seed y documenta que el resultado aleatorio no es estable entre versiones | norma | 4.5+ | V-GEO, V-NODE |
| [`BKB-GEO-L4-012`](packs/20-geometry-nodes/rules/bkb-geo-l4-012-diagnostico-con-node-warnings.md) | L4 | Diagnostica el árbol con node_warnings y con una auditoría de sockets desconectados | norma | 4.5+ | V-NODE, V-MOD |
| [`BKB-GEO-L4-013`](packs/20-geometry-nodes/rules/bkb-geo-l4-013-simulacion-y-bake-headless.md) | L4 | Recorre los frames antes de leer una simulación y declara el coste del bake | norma | 4.5+ | V-PERF, V-GEO |

### Recetas

| ID | Título | Coste | Destructiva | Idempotente | Versión |
|---|---|---|---|---|---|
| [`RCP-GEO-001`](packs/20-geometry-nodes/recipes/rcp-geo-001-node-group-minimo-pass-through.md) | Node group mínimo pass-through asignado a un modifier NODES, idempotente | low | no | sí | 4.5+ |
| [`RCP-GEO-002`](packs/20-geometry-nodes/recipes/rcp-geo-002-scatter-determinista-con-instancias.md) | Scatter determinista de instancias sobre una malla sin realizar geometría | medium | no | sí | 4.5+ |
| [`RCP-GEO-003`](packs/20-geometry-nodes/recipes/rcp-geo-003-exponer-y-escribir-parametros-del-modifier.md) | Exponer parámetros del node group y escribirlos desde Python en 4.5 y en 5.2 | low | no | sí | 4.5+ |
| [`RCP-GEO-004`](packs/20-geometry-nodes/recipes/rcp-geo-004-store-named-attribute-y-verificar-en-evaluado.md) | Escribir un named attribute desde el árbol y verificarlo sobre el objeto evaluado | low | no | sí | 4.5+ |
| [`RCP-GEO-005`](packs/20-geometry-nodes/recipes/rcp-geo-005-repeat-zone-por-python.md) | Construir una Repeat Zone emparejada por Python con coste acotado | medium | no | sí | 4.5+ |
| [`RCP-GEO-006`](packs/20-geometry-nodes/recipes/rcp-geo-006-simulation-zone-headless.md) | Simulation Zone construida por Python y evaluada frame a frame en headless | high | no | sí | 4.5+ |
| [`RCP-GEO-007`](packs/20-geometry-nodes/recipes/rcp-geo-007-diagnostico-de-un-arbol-existente.md) | Diagnóstico completo de un node group existente y de su modifier | low | no | sí | 4.5+ |

## SHD — Materiales, luces y render

Routing: [`packs/30-shading-render/AGENTS.md`](packs/30-shading-render/AGENTS.md) · 15 reglas · 7 recetas

### Reglas

| ID | Nivel | Título | Autoridad | Versión | Verificación |
|---|---|---|---|---|---|
| [`BKB-SHD-L1-001`](packs/30-shading-render/rules/bkb-shd-l1-001-resolver-identificador-de-engine.md) | L1 | Resuelve el identificador del engine leyendo el enum vivo, nunca por literal | norma | 4.5+ | V-RENDER |
| [`BKB-SHD-L1-002`](packs/30-shading-render/rules/bkb-shd-l1-002-node-tree-y-salida-conectada.md) | L1 | Garantiza node_tree y una salida de material conectada antes de tocar nodos | norma | 4.5+ | V-MAT, V-NODE |
| [`BKB-SHD-L1-003`](packs/30-shading-render/rules/bkb-shd-l1-003-sockets-del-principled-por-nombre.md) | L1 | Escribe los sockets del Principled BSDF por nombre introspeccionado, nunca por índice | norma | 4.5+ | V-NODE |
| [`BKB-SHD-L1-004`](packs/30-shading-render/rules/bkb-shd-l1-004-link-de-slot-object-o-data.md) | L1 | Decide explícitamente si el material va en el DATA o en el OBJECT | norma | 4.5+ | V-MAT |
| [`BKB-SHD-L2-005`](packs/30-shading-render/rules/bkb-shd-l2-005-material-index-coherente.md) | L2 | Mantén material_index dentro del rango de slots existentes | norma | 4.5+ | V-MAT, V-GEO |
| [`BKB-SHD-L2-006`](packs/30-shading-render/rules/bkb-shd-l2-006-non-color-en-mapas-de-datos.md) | L2 | Declara Non-Color en toda textura que no represente color | norma | 4.5+ | V-MAT |
| [`BKB-SHD-L2-007`](packs/30-shading-render/rules/bkb-shd-l2-007-rutas-de-imagen-resueltas.md) | L2 | Resuelve la ruta con bpy.path.abspath y confirma que la imagen tiene datos | norma | 4.5+ | V-MAT |
| [`BKB-SHD-L2-008`](packs/30-shading-render/rules/bkb-shd-l2-008-unidades-de-luz-por-tipo.md) | L2 | Respeta la unidad de energy propia de cada tipo de luz | norma | 4.5+ | V-RENDER |
| [`BKB-SHD-L2-009`](packs/30-shading-render/rules/bkb-shd-l2-009-camara-encuadre-y-scene-camera.md) | L2 | Fija sensor_fit y scene.camera antes de dar un encuadre por válido | norma | 4.5+ | V-RENDER |
| [`BKB-SHD-L2-010`](packs/30-shading-render/rules/bkb-shd-l2-010-media-type-antes-de-file-format.md) | L2 | En 5.x fija media_type antes de file_format y valida color_depth | norma | 4.5+ | V-RENDER |
| [`BKB-SHD-L2-011`](packs/30-shading-render/rules/bkb-shd-l2-011-render-still-con-write-still.md) | L2 | Renderiza por script con write_still y verifica el archivo en disco | norma | 4.5+ | V-RENDER |
| [`BKB-SHD-L2-012`](packs/30-shading-render/rules/bkb-shd-l2-012-view-transform-antes-de-juzgar-iluminacion.md) | L2 | Lee view transform, look y exposure antes de juzgar o corregir la iluminación | norma | 4.5+ | V-RENDER |
| [`BKB-SHD-L3-013`](packs/30-shading-render/rules/bkb-shd-l3-013-arbol-de-compositing-por-rama-de-version.md) | L3 | Crea el árbol de compositing según la rama de versión, no con scene.node_tree | norma | 4.5+ | V-NODE, V-RENDER |
| [`BKB-SHD-L3-014`](packs/30-shading-render/rules/bkb-shd-l3-014-introspeccionar-denoiser-y-device.md) | L3 | Introspecciona denoiser y compute device antes de asignarlos en Cycles | norma | 4.5+ | V-RENDER, V-PERF |
| [`BKB-SHD-L3-015`](packs/30-shading-render/rules/bkb-shd-l3-015-precondiciones-de-bake.md) | L3 | Verifica UV, nodo de imagen activo y margen antes de hornear, y guarda el resultado | norma | 4.5+ | V-MAT, V-RENDER |

### Recetas

| ID | Título | Coste | Destructiva | Idempotente | Versión |
|---|---|---|---|---|---|
| [`RCP-SHD-001`](packs/30-shading-render/recipes/rcp-shd-001-material-pbr-desde-set-de-texturas.md) | Material PBR completo a partir de un set de texturas en disco | low | no | sí | 4.5+ |
| [`RCP-SHD-002`](packs/30-shading-render/recipes/rcp-shd-002-world-hdri-con-rotacion.md) | World con HDRI, rotación controlada y fondo opcionalmente transparente | low | no | sí | 4.5+ |
| [`RCP-SHD-003`](packs/30-shading-render/recipes/rcp-shd-003-camara-con-dof-y-encuadre-estable.md) | Cámara con encuadre estable, DOF enfocado a un objeto y resolución declarada | low | no | sí | 4.5+ |
| [`RCP-SHD-004`](packs/30-shading-render/recipes/rcp-shd-004-render-de-still-verificado.md) | Render de un fotograma a disco con verificación de archivo, agnóstico de motor | medium | no | sí | 4.5+ |
| [`RCP-SHD-005`](packs/30-shading-render/recipes/rcp-shd-005-exr-multilayer-con-passes.md) | Salida EXR multilayer con passes y árbol de compositing mínimo | medium | no | sí | 4.5+ |
| [`RCP-SHD-006`](packs/30-shading-render/recipes/rcp-shd-006-bake-de-textura-a-imagen.md) | Bake de un pass a textura de imagen guardada en disco | high | no | sí | 4.5+ |
| [`RCP-SHD-007`](packs/30-shading-render/recipes/rcp-shd-007-preset-de-calidad-cycles.md) | Preset de calidad de Cycles con device y denoiser introspeccionados | low | no | sí | 4.5+ |

## ANM — Animación, rigging y física

Routing: [`packs/40-animation-rigging-physics/AGENTS.md`](packs/40-animation-rigging-physics/AGENTS.md) · 15 reglas · 7 recetas

### Reglas

| ID | Nivel | Título | Autoridad | Versión | Verificación |
|---|---|---|---|---|---|
| [`BKB-ANM-L1-001`](packs/40-animation-rigging-physics/rules/bkb-anm-l1-001-resolver-rama-api-action.md) | L1 | Resuelve la rama de la API de Action antes de tocar animación | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-002`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-002-asignar-action-slot.md) | L2 | Asigna el action slot además de la Action, o no habrá animación | norma | 4.4+ | V-ANIM |
| [`BKB-ANM-L2-003`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-003-fcurves-via-channelbag.md) | L2 | Accede a las F-Curves por channelbag del slot, nunca por Action.fcurves en 5.x | norma | 4.4+ | V-ANIM |
| [`BKB-ANM-L2-004`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-004-keyframe-insert-frame-e-index-explicitos.md) | L2 | Inserta keyframes con frame, data_path y array_index explícitos | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-005`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-005-rotation-mode-antes-de-keyframear-rotacion.md) | L2 | Fija rotation_mode antes de keyframear cualquier rotación | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-006`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-006-editbone-vs-posebone-segun-modo.md) | L2 | Usa edit_bones solo en Edit Mode y pose.bones solo fuera de él | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-007`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-007-bone-collections-no-bone-layers.md) | L2 | Organiza huesos con bone collections; bone layers y bone groups no existen | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-008`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-008-pesos-sin-vertices-huerfanos.md) | L2 | Garantiza que todo vértice deformable tiene peso y que los pesos están normalizados | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-009`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-009-constraints-espacios-explicitos.md) | L2 | Declara owner_space y target_space en todo constraint que crees | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-011`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-011-drivers-tipados-antes-que-scripted.md) | L2 | Prefiere drivers tipados a expresiones SCRIPTED y declara la dependencia de Auto Run | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L2-012`](packs/40-animation-rigging-physics/rules/bkb-anm-l2-012-rigid-body-en-collection-del-world.md) | L2 | Enlaza todo rigid body a la colección del Rigid Body World | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L3-010`](packs/40-animation-rigging-physics/rules/bkb-anm-l3-010-detectar-dependencias-ciclicas.md) | L3 | Detecta dependencias cíclicas antes de dar por bueno un rig | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L3-013`](packs/40-animation-rigging-physics/rules/bkb-anm-l3-013-evaluar-frames-secuencialmente.md) | L3 | Evalúa las simulaciones frame a frame desde frame_start con frame_set | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L3-014`](packs/40-animation-rigging-physics/rules/bkb-anm-l3-014-orden-evaluacion-constraints-pisa-animacion.md) | L3 | Comprueba que ningún constraint pisa el canal animado antes de dar la animación por buena | norma | 4.5+ | V-ANIM |
| [`BKB-ANM-L4-015`](packs/40-animation-rigging-physics/rules/bkb-anm-l4-015-rango-escena-y-bake-determinista.md) | L4 | Cubre el rango de escena y hornea de forma determinista antes de entregar | norma | 4.5+ | V-ANIM |

### Recetas

| ID | Título | Coste | Destructiva | Idempotente | Versión |
|---|---|---|---|---|---|
| [`RCP-ANM-001`](packs/40-animation-rigging-physics/recipes/rcp-anm-001-objeto-animado-action-slot.md) | Objeto animado con Action y slot correctos y keyframes en frames exactos | low | no | sí | 4.5+ |
| [`RCP-ANM-002`](packs/40-animation-rigging-physics/recipes/rcp-anm-002-armature-y-skinning-verificado.md) | Armature de cadena con skinning y todo vértice con peso | medium | sí | sí | 4.5+ |
| [`RCP-ANM-003`](packs/40-animation-rigging-physics/recipes/rcp-anm-003-ik-dos-huesos-con-pole-target.md) | IK de dos huesos con pole target y sin dependencias cíclicas | medium | no | sí | 4.5+ |
| [`RCP-ANM-004`](packs/40-animation-rigging-physics/recipes/rcp-anm-004-driver-tipado-transforms.md) | Driver tipado TRANSFORMS sin expresión Python | low | no | sí | 4.5+ |
| [`RCP-ANM-005`](packs/40-animation-rigging-physics/recipes/rcp-anm-005-rigid-body-horneado-a-keyframes.md) | Caída de rigid body horneada a keyframes deterministas | high | sí | no | 4.5+ |
| [`RCP-ANM-006`](packs/40-animation-rigging-physics/recipes/rcp-anm-006-action-a-nla-strip.md) | Action convertida en NLA strip con blending controlado | low | no | sí | 4.5+ |
| [`RCP-ANM-007`](packs/40-animation-rigging-physics/recipes/rcp-anm-007-bake-headless-con-anim-utils.md) | Bake headless de pose y objeto a una Action con anim_utils.bake_action | medium | sí | no | 4.5+ |

## Totales

- Reglas: **77**
- Recetas: **36**
- Packs: **5**
