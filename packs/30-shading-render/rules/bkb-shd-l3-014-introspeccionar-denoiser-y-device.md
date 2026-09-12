---
id: BKB-SHD-L3-014
title: Introspecciona denoiser y compute device antes de asignarlos en Cycles
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["scene.cycles.denoiser", "scene.cycles.device", "CyclesPreferences.compute_device_type"]
requires: ["BKB-SHD-L1-001"]
conflicts_with: []
superseded_by: ""
tags: ["cycles", "denoising", "gpu", "performance"]
verification: ["V-RENDER", "V-PERF"]
sources:
  - https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/addon/properties.py
  - https://docs.blender.org/manual/en/latest/render/cycles/render_settings/sampling.html
  - https://docs.blender.org/manual/en/latest/render/cycles/gpu_rendering.html
---

# Introspecciona denoiser y compute device antes de asignarlos en Cycles

## Norma
Elige `scene.cycles.denoiser` entre los items del enum vivo, y antes de poner
`scene.cycles.device = 'GPU'` comprueba que hay al menos un device no-CPU activo en las preferencias
del add-on `cycles`; si no lo hay, informa y renderiza con lo disponible en lugar de reconfigurar las
preferencias del usuario.

## Motivo
El enum `denoiser` se construye según la build y el hardware: `OPTIX` solo aparece con GPU NVIDIA
configurada, `OPENIMAGEDENOISE` solo si la build lo incluye y `DLSS` requiere CUDA. Asignar un
identificador ausente lanza `TypeError`. Con el device pasa algo peor y silencioso: `device = 'GPU'`
significa "usa el compute device de preferencias", y si no hay ninguno activo Cycles cae a CPU sin
avisar, con lo que la estimación de tiempo del plan queda invalidada. Tocar las preferencias de usuario
está clasificado como operación prohibida sin petición literal en GOV-005.

## Procedimiento
```python
import bpy

scene = bpy.context.scene
scene.render.engine = "CYCLES"
c = scene.cycles

c.use_denoising = True
den = [i.identifier for i in c.bl_rna.properties["denoiser"].enum_items]
for candidate in ("OPTIX", "OPENIMAGEDENOISE"):
    if candidate in den:
        c.denoiser = candidate
        break
else:
    c.use_denoising = False            # ningún denoiser disponible: dilo en el REPORT
c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
c.denoising_prefilter = "ACCURATE"

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.get_devices_for_type(prefs.compute_device_type)     # enumera, no activa
gpus = [d.name for d in prefs.devices if d.use and d.type != "CPU"]
c.device = "GPU" if gpus else "CPU"
print({"denoiser": c.denoiser if c.use_denoising else None,
       "compute_device_type": prefs.compute_device_type,
       "device": c.device, "gpus": gpus})
```

## Verificación
```python
den = [i.identifier for i in c.bl_rna.properties["denoiser"].enum_items]
assert (not c.use_denoising) or c.denoiser in den
if c.device == "GPU":
    assert any(d.use and d.type != "CPU" for d in prefs.devices), \
        "device='GPU' sin ningun compute device activo: Cycles caeria a CPU"
assert c.device in [i.identifier for i in c.bl_rna.properties["device"].enum_items]
assert scene.render.engine == "CYCLES"
```
