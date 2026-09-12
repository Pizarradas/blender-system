---
id: RCP-SHD-007
kind: recipe
title: Preset de calidad de Cycles con device y denoiser introspeccionados
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["profile: 'preview'|'test'|'final'"]
outputs: ["scene.cycles configurado", "dict con device, denoiser y muestras efectivas"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-SHD-L1-001", "BKB-SHD-L3-014"]
tags: ["cycles", "performance", "denoising", "sampling"]
verification: ["V-RENDER", "V-PERF"]
sources:
  - https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/addon/properties.py
  - https://docs.blender.org/manual/en/latest/render/cycles/render_settings/sampling.html
  - https://docs.blender.org/manual/en/latest/render/cycles/gpu_rendering.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# Preset de calidad de Cycles con device y denoiser introspeccionados

## Objetivo
Dejar Cycles configurado en uno de tres perfiles reproducibles sin asumir hardware ni identificadores
de denoiser, y con el coste declarado.

## Criterio de aceptación
- `scene.render.engine == 'CYCLES'` y `scene.cycles.device` refleja el hardware realmente activo.
- `denoiser` pertenece al enum vivo, o `use_denoising` queda en `False` con motivo declarado.
- Las muestras del perfil respetan los umbrales de GOV-005 (aviso 128, bloqueo 4096).
- El dict devuelto documenta el estado para el REPORT.

## Precondiciones
- Add-on `cycles` presente (viene de serie).
- No se modifican preferencias de usuario: solo se leen (GOV-005 §5).

## Procedimiento
```python
import bpy

PROFILES = {
    "preview": dict(samples=32,  threshold=0.05, max_bounces=4,  clamp_indirect=10.0),
    "test":    dict(samples=128, threshold=0.01, max_bounces=8,  clamp_indirect=10.0),
    "final":   dict(samples=1024, threshold=0.005, max_bounces=12, clamp_indirect=0.0),
}

def apply_cycles_profile(profile="test"):
    # 1. PROBE
    scene = bpy.context.scene
    cfg = PROFILES[profile]
    ids = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
    assert "CYCLES" in ids, f"Cycles no registrado: {ids}"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.get_devices_for_type(prefs.compute_device_type)      # enumera, no activa
    gpus = [d.name for d in prefs.devices if d.use and d.type != "CPU"]
    if profile == "final" and cfg["samples"] > 128:
        print(f"AVISO GOV-005: {cfg['samples']} muestras supera el umbral de aviso de 128")
    assert cfg["samples"] < 4096, "GOV-005: 4096 muestras exige confirmación explícita"

    # 2. ACT
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.samples = cfg["samples"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = cfg["threshold"]
    c.max_bounces = cfg["max_bounces"]
    c.sample_clamp_indirect = cfg["clamp_indirect"]
    c.use_animated_seed = False                                # determinismo (INV-08)
    c.seed = 0
    c.use_denoising = True
    den = [i.identifier for i in c.bl_rna.properties["denoiser"].enum_items]
    chosen = next((d for d in ("OPTIX", "OPENIMAGEDENOISE") if d in den), None)
    if chosen:
        c.denoiser = chosen
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        c.denoising_prefilter = "ACCURATE"
    else:
        c.use_denoising = False
    c.device = "GPU" if gpus else "CPU"
    scene.render.use_persistent_data = (profile == "final")

    # 3. VERIFY
    assert scene.render.engine == "CYCLES"
    assert c.samples == cfg["samples"] and c.use_adaptive_sampling
    assert (not c.use_denoising) or c.denoiser in den
    if c.device == "GPU":
        assert gpus, "device GPU sin dispositivo activo"
    return {"profile": profile, "device": c.device, "gpus": gpus,
            "denoiser": c.denoiser if c.use_denoising else None,
            "samples": c.samples, "adaptive_threshold": c.adaptive_threshold,
            "max_bounces": c.max_bounces, "clamp_indirect": c.sample_clamp_indirect,
            "persistent_data": scene.render.use_persistent_data}

state = apply_cycles_profile("test")
print(state)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Motor | V-RENDER | `scene.render.engine == 'CYCLES'` |
| Device efectivo | V-RENDER | `'GPU'` solo con dispositivo activo |
| Denoiser válido | V-RENDER | `denoiser` en el enum vivo o denoising desactivado |
| Muestras presupuestadas | V-PERF | dentro de los umbrales de GOV-005 |
| Determinismo | INV-08 | `use_animated_seed is False` y `seed` fijo |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `TypeError` al asignar `denoiser` | identificador no disponible en la build | introspeccionar el enum (BKB-SHD-L3-014) |
| Render lento pese a `device='GPU'` | sin compute device activo en preferencias | informar al usuario; no reconfigurar por iniciativa |
| Imagen plana o apagada | `sample_clamp_indirect` demasiado bajo | subirlo o ponerlo a 0 en final |
| Vidrio ruidoso | cáusticas activas y pocas muestras | desactivar `caustics_*` y declararlo |
| Memoria agotada en secuencia | `use_persistent_data` con escenas pesadas | desactivarlo |

## Reversión
```python
c = bpy.context.scene.cycles
c.samples, c.adaptive_threshold, c.max_bounces = 4096, 0.01, 12
c.sample_clamp_indirect = 0.0
bpy.context.scene.render.use_persistent_data = False
```
