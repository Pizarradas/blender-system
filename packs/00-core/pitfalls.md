# CORE · Pitfalls

Índice de fallos con su síntoma observable. Busca el síntoma, no la causa: si ya supieras la causa no
estarías aquí. IDs `PIT-CORE-NNN`, no reutilizables.

| ID | Síntoma | Causa | Remedio | Regla |
|---|---|---|---|---|
| PIT-CORE-001 | `RuntimeError: Operator bpy.ops.X.poll() failed, context is incorrect` | El operador exige área, modo, objeto activo o selección que no existen (típico en `--background`) | Usar la API de datos, o `context.temp_override(...)` con todos los miembros que el operador consulta | BKB-CORE-L2-005 |
| PIT-CORE-002 | `matrix_world` leída justo después de escribir `location` devuelve el valor viejo | Evaluación diferida del depsgraph | `bpy.context.view_layer.update()` antes de leer | BKB-CORE-L3-009 |
| PIT-CORE-003 | El objeto se crea pero no aparece en la escena ni en el outliner | `bpy.data.objects.new()` no enlaza a ninguna colección | `collection.objects.link(obj)` en el mismo paso | BKB-CORE-L1-003 |
| PIT-CORE-004 | `KeyError` al buscar por el nombre que acabas de asignar | Blender ajusta el nombre si es demasiado largo, ya existe o está vacío | Guardar la referencia devuelta, o `session_uid`; nunca reconstruir el nombre | BKB-CORE-L1-002 |
| PIT-CORE-005 | `ReferenceError: StructRNA of type Object has been removed` | La referencia sobrevivió a un borrado, un undo, una carga de fichero o una reevaluación | Re-resolver por `session_uid`; no almacenar referencias entre pasos | BKB-CORE-L3-011 |
| PIT-CORE-006 | El conteo de vértices no refleja los modificadores | Se leyó `obj.data` (original) en vez del evaluado | `obj.evaluated_get(depsgraph).data`, o `to_mesh()` + `to_mesh_clear()` | BKB-CORE-L3-010 |
| PIT-CORE-007 | La memoria crece en cada iteración del bucle | Falta `to_mesh_clear()` tras cada `to_mesh()` | Envolver en `try/finally` | BKB-CORE-L3-010 |
| PIT-CORE-008 | Se escribe `rotation_euler` y el objeto no gira | `rotation_mode` es `QUATERNION` o `AXIS_ANGLE`: los valores de otros modos no se usan | Fijar `rotation_mode` **antes** de escribir el canal correspondiente | BKB-CORE-L2-007 |
| PIT-CORE-009 | Al emparentar, el hijo salta de posición | `matrix_parent_inverse` quedó en identidad | Asignar `child.matrix_parent_inverse = parent.matrix_world.inverted()` y restaurar `matrix_world` | BKB-CORE-L2-008 |
| PIT-CORE-010 | Escribir `location` no mueve el objeto donde esperabas | Hay padre, constraints o delta transforms; `location` es local y previa a todo eso | Escribir `matrix_world`, o calcular `matrix_basis` compensando el padre | BKB-CORE-L2-006 |
| PIT-CORE-011 | Editar un objeto cambia otros objetos a la vez | `obj.data.users > 1`: geometría compartida | `obj.data = obj.data.copy()` antes de mutar, o `isolate_users=True` al aplicar transformaciones | BKB-CORE-L3-017 |
| PIT-CORE-012 | Tras borrar objetos, el `.blend` sigue pesando y hay mallas sin dueño | `objects.remove()` no borra la data; queda huérfana | Borrar la data si `users == 0`, o `bpy.data.orphans_purge()` y registrar el conteo | BKB-CORE-L1-004 |
| PIT-CORE-013 | `orphans_purge()` deja huérfanos | Una sola pasada: la data queda huérfana después de borrar el objeto | `do_recursive=True`, o repetir hasta que el retorno sea 0 | BKB-CORE-L1-004 |
| PIT-CORE-014 | Un ID sin usuarios no se borra nunca | `use_fake_user = True` | Poner `use_fake_user = False` antes de purgar (y solo si es tuyo) | BKB-CORE-L1-004 |
| PIT-CORE-015 | Objeto en `bpy.data.objects` pero ausente de `view_layer.objects`; `evaluated_get` inútil | La `LayerCollection` está excluida (`exclude=True`) o el objeto no está en este view layer | Comprobar pertenencia al view layer antes de evaluar; distinguir `hide_viewport` de `exclude` | BKB-CORE-L1-003 |
| PIT-CORE-016 | `AttributeError` al asignar a una propiedad de contexto | Todos los valores de `bpy.context` son de solo lectura | Escribir sobre el data-block (`scene.frame_current = n`), no sobre el contexto | BKB-CORE-L1-001 |
| PIT-CORE-017 | El operador devuelve `{'FINISHED'}` pero se lanza `RuntimeError` | Los operadores que emiten informes de error lanzan excepción aunque devuelvan FINISHED | `try/except RuntimeError` **y** comprobar el resultado con una aserción sobre los datos | BKB-CORE-L2-005 |
| PIT-CORE-018 | El script falla en headless pero el proceso sale con código 0 | Sin `--python-exit-code`, la excepción no cambia el código de salida | Añadir `--python-exit-code 1` y `sys.exit(code)` explícito | BKB-CORE-L4-013 |
| PIT-CORE-019 | Un `.blend` de 4.5 abierto en 5.x muestra usuarios de ID inexplicables y va lento | 5.0 duplica los `IDProperties` de custom data en el almacenamiento de sistema al cargar ficheros ≤4.5 | Diagnosticar, no "arreglar": borrar las claves antiguas rompe la compatibilidad hacia delante | BKB-CORE-L4-014 |
| PIT-CORE-020 | `scene['cycles']` lanza `KeyError` en 5.0 y funcionaba en 4.5 | En 5.0 el almacenamiento de `bpy.props` se separó de las custom properties: no hay acceso por diccionario | Acceder por ruta RNA; `property_unset()` para resetear; `bl_system_properties_get()` para versionado | BKB-CORE-L4-014 |
| PIT-CORE-021 | Al enlazar dos librerías, el nombre resuelve al ID equivocado | Colisión de nombres entre datos enlazados y locales | Resolver por par `(nombre, ruta_librería)`; `(nombre, None)` para forzar local | BKB-CORE-L1-002 |
| PIT-CORE-022 | `AttributeError` al escribir en un objeto enlazado | Los IDs de librería son de solo lectura (`id.library != None`) | `override_create()` para editar en sincronía, o `make_local()` para romper el vínculo | BKB-CORE-L4-015 |
| PIT-CORE-023 | El resultado varía entre la máquina del usuario y CI | El `startup.blend` y los add-ons del usuario se cargan por defecto | `--factory-startup` en toda ejecución automatizada | BKB-CORE-L4-013 |
| PIT-CORE-024 | Blender se cuelga o entra en bucle al ejecutar un handler | El handler muta datos en `depsgraph_update_post`, provocando otra actualización | Flag de reentrada; evitar mutaciones en handlers; retirar el handler al cerrar | BKB-CORE-L3-009 |
| PIT-CORE-025 | Al aplicar transformaciones, se deforman objetos que no tocabas | La data era multiusuario o el objeto tenía hijos | `isolate_users=True` / copiar data; recomponer `matrix_parent_inverse` de los hijos | BKB-CORE-L3-017 |
| PIT-CORE-026 | Booleanos, merges o snaps fallan de forma errática en escenas grandes | Precisión de float32 lejos del origen | Trabajar cerca del origen y colocar con `matrix_world`; ajustar `scale_length` | BKB-CORE-L2-016 |
| PIT-CORE-027 | `Matrix.inverted()` lanza `ValueError` | Matriz singular: alguna escala es 0 | Comprobar `determinant()` o usar `inverted_safe()` | BKB-CORE-L2-006 |
| PIT-CORE-028 | Cambian todas las medidas del proyecto tras un script | Se modificó `unit_settings.scale_length` o `system` | Leerlas y no escribirlas; documentar unidades en el REPORT | BKB-CORE-L2-016 |
| PIT-CORE-029 | `--render-output` u otras opciones se ignoran | Los argumentos de CLI se ejecutan en el orden dado y cargar el `.blend` sobrescribe los ajustes previos | Fichero primero, ajustes después, acción al final | BKB-CORE-L4-013 |
| PIT-CORE-030 | `dimensions` asignado repetidamente no surte efecto | Requiere datos evaluados al día entre asignaciones | Actualizar el view layer entre escrituras, o escribir `scale` directamente | BKB-CORE-L3-009 |

Referencias de comportamiento:
[gotchas de operadores](https://docs.blender.org/api/current/info_gotchas_operators.html),
[gotchas de datos internos](https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html),
[bpy.ops](https://docs.blender.org/api/current/bpy.ops.html),
[bpy.types.ID](https://docs.blender.org/api/current/bpy.types.ID.html),
[bpy.types.Object](https://docs.blender.org/api/current/bpy.types.Object.html),
[bpy.types.BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html),
[argumentos de línea de comandos](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html),
[notas de 5.0](https://developer.blender.org/docs/release_notes/5.0/python_api/).
