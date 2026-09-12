# CORE · L4 — Producción

Escala, headless, lotes, intercambio y coste. Entra aquí cuando hay volumen, repetición, pipeline o
restricción de rendimiento.

---

## 1. Ejecución headless: el contrato mínimo

```bash
blender --background --factory-startup scene.blend \
        --python-exit-code 1 \
        --python /path/to/task.py \
        -- --target BKB_Plate --segments 3
```

Verificado en el
[manual de argumentos](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html):

| Argumento | Efecto y por qué lo quieres |
|---|---|
| `--background` / `-b` | Sin interfaz; el dispositivo de audio queda deshabilitado por defecto |
| `--factory-startup` | Ignora el `startup.blend` del usuario: sin esto, sus add-ons y preferencias cambian el resultado y pierdes reproducibilidad |
| `--python <fichero>` / `-P` | Ejecuta el script |
| `--python-expr <expr>` | Ejecuta una expresión, que puede ser un script multilínea completo |
| `--python-exit-code <n>` | Código de salida `[0..255]` si el script lanza una excepción. **Sin esto, Blender sale con 0 aunque tu script haya fallado** |
| `--` | Fin del procesamiento de opciones; lo siguiente llega a `sys.argv` |
| `--disable-autoexec` / `-Y` | Es el **valor por defecto**: los drivers con expresiones Python y los scripts de arranque no se ejecutan |

**El orden importa.** El manual lo demuestra: `blender --background --render-output /tmp test.blend
--render-frame 1` no escribe en `/tmp` porque cargar el `.blend` sobrescribe la ruta de salida. Regla:
primero el fichero, después los ajustes, al final la acción.

Lectura de argumentos propios:

```python
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
```

Si tu tarea depende de drivers con expresiones Python, están desactivados por defecto: declara esa
dependencia y no habilites `--enable-autoexec` por iniciativa propia (`GOV-005` §5).

### Qué falta en headless

`bpy.app.background` es `True` y no hay área, región ni ventana, así que gran parte de `bpy.context`
es `None` ([API bpy.app](https://docs.blender.org/api/current/bpy.app.html)). En consecuencia, `bpy.ops`
que dependan del área fallan con `poll() failed`. Consulta
`data/core-operators-context.yaml`: para casi todo hay equivalente por API de datos.

### `bpy` como módulo de Python

Es en su mayor parte equivalente a ejecutar en background, pero con limitaciones documentadas
([Blender as a Python Module](https://docs.blender.org/api/current/info_advanced_blender_as_bpy.html)):
se comporta como si se pasara `--factory-startup`; al importar contiene la escena de inicio (cubo,
cámara, luz) — límpiala con `bpy.ops.wm.read_factory_settings(use_empty=True)`; los argumentos de línea
de comandos no están disponibles (no hay `--threads` ni `--log`); no se inicializan los gestores de
señales, no hay tratamiento de `Control-C` ni registro de fallos; `importlib.reload` sobre `bpy` no
está soportado y lanza excepción; y solo se puede editar **un** `.blend` a la vez. Para paralelizar,
varios procesos, cada uno con su propio estado.

---

## 2. Plantilla de tarea headless con REPORT

Receta ejecutable en `RCP-CORE-006`. Esqueleto:

```python
import bpy, json, sys, traceback

REPORT = {"version": tuple(bpy.app.version), "changes": [], "asserts": 0, "deviations": []}

def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    REPORT["asserts"] += 1

def main():
    check(bpy.app.version >= (4, 5, 0), f"unsupported Blender {bpy.app.version_string}")
    # PROBE / ACT / VERIFY
    return 0

if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        REPORT["error"] = traceback.format_exc()
        code = 2
    print("BKB_REPORT " + json.dumps(REPORT, default=str))
    sys.exit(code)
```

Dos condiciones para que el proceso padre pueda confiar en el resultado:

1. Un marcador único (`BKB_REPORT`) para extraer el JSON del `stdout`, que en background está lleno de
   mensajes de Blender.
2. Código de salida distinto de 0 en fallo — `sys.exit(code)` en el script **y**
   `--python-exit-code` en la línea de comandos, porque cubren casos distintos (excepción no capturada
   frente a fallo controlado).

---

## 3. Procesamiento por lotes de ficheros

Un proceso por fichero. No abras varios `.blend` en una misma sesión salvo que puedas asumir que todo
lo que quede en memoria del anterior contamina el siguiente.

```python
import json, subprocess, sys
from pathlib import Path

def run_one(blend, script, extra=()):
    cmd = ["blender", "--background", "--factory-startup", str(blend),
           "--python-exit-code", "1", "--python", str(script), "--", *extra]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    line = next((l for l in p.stdout.splitlines() if l.startswith("BKB_REPORT ")), None)
    return {"file": str(blend), "rc": p.returncode,
            "report": json.loads(line[len("BKB_REPORT "):]) if line else None,
            "stderr_tail": p.stderr[-2000:]}

results = [run_one(b, sys.argv[1]) for b in sorted(Path(sys.argv[2]).glob("*.blend"))]
print(json.dumps(results, indent=2))
```

Reglas de lote:

- `timeout` siempre. Un `.blend` con una simulación puede no terminar nunca.
- **Un fichero que falla no aborta el lote**, pero su fallo se registra y no se reintenta a ciegas
  (`GOV-001`).
- Escribe salidas a rutas nuevas, nunca sobre el original: sobrescribir un `.blend` es irreversible
  fuera de Blender y exige confirmación explícita (`GOV-005` §1).
- Si el lote debe modificar los originales, `bpy.ops.wm.save_as_mainfile(filepath=snap, copy=True,
  compress=True)` como snapshot previo por fichero (`GOV-005` §3).

### Alternativa sin proceso extra: `bpy.data.temp_data()`

Para leer datos de otro fichero sin contaminar la sesión actual:

```python
with bpy.data.temp_data(filepath=other_blend) as temp:
    with temp.libraries.load(other_blend) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("REF_")]
    names = [o.name for o in dst.objects if o is not None]
```

`temp_data(filepath=None)` es un context manager que crea datos de fichero temporales y los libera al
salir ([API BlendData](https://docs.blender.org/api/current/bpy.types.BlendData.html)). Nada de lo
cargado ahí puede referenciarse desde la sesión principal.

---

## 4. Intercambio: link, append y escritura de librerías

```python
# Enlazar una colección concreta y crear su override en una pasada
with bpy.data.libraries.load(lib_path, link=True) as (src, dst):
    dst.collections = [n for n in src.collections if n == "CHAR_Hero"]
linked = dst.collections[0]
```

`libraries.load(filepath, link=False, relative=False, assets_only=False,
create_liboverrides=False, reuse_liboverrides=False, create_liboverrides_runtime=False)` es la firma
real, y los nombres devueltos se sustituyen por los data-blocks cargados (o `None` si falló) al salir
del `with` ([API BlendDataLibraries](https://docs.blender.org/api/current/bpy.types.BlendDataLibraries.html)).

| Quieres | Usa | Nota |
|---|---|---|
| Referencia viva a otro fichero | `load(..., link=True)` | Los IDs quedan de solo lectura (`id.library != None`) |
| Copia local independiente | `load(..., link=False)` — equivalente a append | "When False reference to the original file is lost" |
| Enlazar y poder editar | `link=True` + `create_liboverrides=True`, o `id.override_create()` | Ver `L3` §8 y `RCP-CORE-007` |
| Publicar un subconjunto a una librería | `bpy.data.libraries.write(filepath, datablocks, path_remap='RELATIVE', fake_user=False, compress=False)` | Las dependencias indirectas "se expanden y se escriben también" |

`path_remap` admite `NONE|RELATIVE|RELATIVE_ALL|ABSOLUTE`; si el destino va a otra máquina,
`RELATIVE_ALL` o `ABSOLUTE`, nunca el valor por defecto sin pensarlo.

Los operadores equivalentes (`bpy.ops.wm.link`, `bpy.ops.wm.append`) existen y tienen decenas de
parámetros de file browser ([API bpy.ops.wm](https://docs.blender.org/api/current/bpy.ops.wm.html)):
en pipeline usa `bpy.data.libraries`, que no depende de contexto ni de selección.

Formatos entre aplicaciones: en 5.0 desaparecieron la I/O de Collada y la API obsoleta
`Scene.alembic_export`, y los pipelines deben ir por USD, glTF, FBX o Alembic con sus operadores
actuales ([compatibilidad](https://developer.blender.org/docs/release_notes/compatibility/),
[5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/)). El detalle de cada
exportador no es de este pack.

---

## 5. Namespacing y trazabilidad a escala de proyecto

`INV-10` exige prefijo; en producción el prefijo solo no basta para auditar. Marca además la
procedencia en custom properties del propio ID:

```python
import time

def stamp(id_block, rule_ids):
    id_block["BKB_created_by"] = "bkb-agent"
    id_block["BKB_rules"] = ",".join(rule_ids)
    id_block["BKB_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    id_block["BKB_blender"] = bpy.app.version_string

def created_by_agent(id_block):
    return id_block.get("BKB_created_by") == "bkb-agent"
```

Las custom properties funcionan en `ID`, `Bone` y `PoseBone`, con `get()`, `keys()`, `items()`
([API bpy_struct](https://docs.blender.org/api/current/bpy.types.bpy_struct.html)). Con este sello, la
limpieza de fin de tarea deja de depender del nombre (que el usuario puede cambiar) y `RCP-CORE-005`
puede borrar exactamente lo que el agente creó.

No uses `session_uid` para trazabilidad **entre** sesiones: es único "session-wide" y no persiste como
identidad semántica entre ficheros distintos
([API ID](https://docs.blender.org/api/current/bpy.types.ID.html)).

---

## 6. Coste: medir antes de crecer

```python
import time

def timed_eval():
    t0 = time.perf_counter()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for ob in dg.objects:
        if ob.type == 'MESH':
            total += len(ob.data.vertices)
    return {"eval_seconds": time.perf_counter() - t0, "evaluated_verts": total}
```

`Depsgraph.objects` son los objetos evaluados y para mallas su `.data` ya tiene los modificadores
aplicados ([API Depsgraph](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)), así que ese
conteo es el coste real, no el del original. Compáralo con los umbrales de `GOV-005` §2 y declara la
estimación antes de escalar (`INV-14`).

Costes que la documentación marca explícitamente y que hay que sacar de los bucles:

| Acceso | Coste documentado |
|---|---|
| `Object.users_collection` | `O(len(bpy.data.collections) + len(bpy.data.scenes))` |
| `Object.users_scene` | `O(len(bpy.data.scenes) * len(bpy.data.objects))` |
| `Collection.children_recursive` | `O(n)` sobre todos los descendientes |

Fuentes: [API Object](https://docs.blender.org/api/current/bpy.types.Object.html),
[API Collection](https://docs.blender.org/api/current/bpy.types.Collection.html).

Y las eficiencias de Python que la guía oficial recomienda: evita `in`, `.index()`, `.count()` sobre
listas grandes; reconstruye por comprensión en vez de borrar por índice; usa `extend` en lugar de
`append` en bucle ([Best Practice](https://docs.blender.org/api/current/info_best_practice.html)).

Para conteos por objeto, `to_mesh()` es caro: un `to_mesh` + `to_mesh_clear` por objeto en una escena
de miles de objetos es minutos. Mide con `len(ob_eval.data.vertices)` cuando basta el conteo, y reserva
`to_mesh(preserve_all_data_layers=True)` para cuando necesites UVs o grupos.

---

## 7. Higiene entre pasadas del pipeline

Checklist de cierre para cualquier proceso automatizado:

- [ ] `to_mesh_clear()` llamado por cada `to_mesh()` (usa `try/finally`).
- [ ] Handlers registrados por el script, retirados (`L3` §4).
- [ ] Sin nuevos huérfanos respecto al censo inicial (`INV-11`); si hubo purge, número de IDs borrados
      en el REPORT.
- [ ] Modo, activo y selección restaurados (`INV-12`).
- [ ] `unit_settings.system` y `scale_length` sin tocar (`INV-07`).
- [ ] Ficheros escritos solo en el directorio del proyecto o `bpy.app.tempdir`
      ([API bpy.app](https://docs.blender.org/api/current/bpy.app.html)), y nunca sobrescribiendo sin
      comprobar existencia (`GOV-005` §4).
- [ ] Códigos de salida y REPORT JSON emitidos por cada proceso del lote.
- [ ] Versión objetivo declarada: `bpy.app.version_string` y `bpy.app.version_file` en el REPORT, este
      último porque es el valor que rige la compatibilidad de fichero entre versiones.

---

## 8. Custom properties vs `bpy.props` en producción (ruptura de 5.0)

Rama según versión resuelta, verificado en
[5.0 Python API](https://developer.blender.org/docs/release_notes/5.0/python_api/):

| Operación | 4.5 | 5.0+ |
|---|---|---|
| Leer ajustes de un motor/add-on | `scene['cycles']` funcionaba | **No funciona**: usa la ruta RNA (`scene.cycles...`) |
| Resetear una propiedad de `bpy.props` | `del obj['cycles']` o `obj.property_unset('cycles')` | `obj.property_unset('cycles')` |
| Leer almacenamiento de sistema para versionado | acceso por diccionario | `obj.bl_system_properties_get()` |
| Custom properties propias del usuario/agente | `obj["BKB_x"] = 1` | igual |

Además, los ficheros de 4.5 y anteriores abiertos en 5.x **duplican** sus `IDProperties` de custom data
en las de sistema, con riesgo de usos de ID que nunca se limpian y de coste de rendimiento; hay una
herramienta genérica de limpieza prevista para 5.1. Borrar esas claves antiguas rompe la
compatibilidad hacia delante del fichero: no lo hagas sin petición explícita.

Regla de producción: el estado del agente vive en custom properties con prefijo `BKB_` sobre el ID
afectado, y todo lo demás se lee por ruta RNA. Nunca por sintaxis de diccionario sobre propiedades que
no creaste tú (`BKB-CORE-L4-014`).
