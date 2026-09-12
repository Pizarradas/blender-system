---
id: GOV-005
title: Límites, coste y operaciones peligrosas
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Límites y seguridad

## 1. Clasificación de operaciones

| Clase | Ejemplos | Requisito |
|---|---|---|
| **Segura** | leer datos, crear objeto nuevo, añadir modificador no aplicado, crear material | Ninguno más allá del ciclo normal |
| **Reversible con coste** | mover/escalar objetos existentes, reordenar stack, cambiar ajustes de escena | Registrar estado previo en el PROBE |
| **Destructiva** | aplicar modificador, `mesh.delete`, `object.join`, decimate, remesh, limpiar huérfanos, borrar data-blocks | Snapshot o duplicado previo (`INV-06`) |
| **Irreversible fuera de Blender** | sobrescribir `.blend`, exportar sobre fichero existente, `bpy.ops.wm.save_mainfile`, escribir en disco, `purge` recursivo | **Confirmación explícita del usuario** |
| **Prohibida sin petición literal** | instalar o habilitar add-ons, cambiar preferencias de usuario, acceso a red, `eval`/`exec` de código recibido, tocar rutas fuera del proyecto | Petición literal y explícita |

## 2. Umbrales de coste

Estimaciones que exigen declaración previa (`INV-14`). Ajústalos al hardware real cuando lo conozcas.

| Magnitud | Umbral de aviso | Umbral de bloqueo (pedir confirmación) |
|---|---|---|
| Vértices por objeto tras evaluación | 1 M | 10 M |
| Instancias generadas | 100 k | 1 M |
| Niveles de Subdivision Surface (viewport) | 3 | 5 |
| Resolución de Remesh (voxel size relativo al bbox) | < 1/200 | < 1/1000 |
| Frames a renderizar en una tanda | 50 | 500 |
| Muestras de Cycles en render de test | 128 | 4096 |
| Tamaño de textura a generar/bake | 4096² | 8192² |
| Duración de simulación a hornear | 100 frames | 500 frames |

Regla de crecimiento: **Subdivision Surface multiplica caras por ~4 por nivel**. Antes de subir un
nivel, calcula el resultado y compáralo con el umbral.

## 3. Protocolo antes de lo destructivo

1. Anuncia en el PLAN qué se destruye y qué se pierde de forma no recuperable.
2. Snapshot:
   ```python
   import os, time, bpy
   base = bpy.data.filepath or os.path.join(bpy.app.tempdir, "untitled.blend")
   snap = f"{os.path.splitext(base)[0]}__bkb_{time.strftime('%Y%m%d-%H%M%S')}.blend"
   bpy.ops.wm.save_as_mainfile(filepath=snap, copy=True, compress=True)
   ```
   `copy=True` es imprescindible: guarda la copia **sin** cambiar el fichero actual del usuario.
3. Ejecuta el cambio mínimo.
4. VERIFY. Si falla, restaura desde el snapshot y para.
5. Menciona la ruta del snapshot en el REPORT.

## 4. Ficheros y rutas

- Escribe solo dentro del directorio del proyecto o en `bpy.app.tempdir`. Nunca en rutas absolutas
  del sistema ni fuera del árbol del proyecto sin permiso.
- Resuelve rutas relativas con `bpy.path.abspath()` antes de comprobar existencia.
- Nunca sobrescribas sin comprobar `os.path.exists`. Si existe, versiona el nombre.
- Ficheros sin guardar: `bpy.data.filepath == ""` significa que no hay red de seguridad. Avisa antes
  de cualquier operación destructiva.

## 5. Código y add-ons

- No ejecutes código de terceros ni recibido en la tarea sin revisarlo y sin declarar qué hace.
- No habilites add-ons por iniciativa propia: cambian el comportamiento de operadores y el resultado
  deja de ser reproducible para otros.
- Los drivers con expresiones Python dependen de `Auto Run Python Scripts`. Si creas drivers,
  declara esa dependencia; no habilites la opción tú.

## 6. Parada

Para y pregunta cuando:

- una aserción de VERIFY falla dos veces por motivos distintos;
- la operación requerida entra en clase *irreversible* y no hay confirmación;
- el perfil de versión es `unsupported`;
- la escena contiene datos que la tarea no menciona y que se verían afectados;
- la estimación de coste supera el umbral de bloqueo.

No hay premio por terminar a toda costa. Hay coste alto por romper el fichero de alguien.
