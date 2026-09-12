---
id: BKB-SHD-L2-008
title: Respeta la unidad de energy propia de cada tipo de luz
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["PointLight.energy", "SunLight.energy", "AreaLight.energy", "SpotLight.energy", "Light.normalize"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["lights", "units", "physics"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/manual/en/latest/render/lights/light_object.html
  - https://docs.blender.org/api/current/bpy.types.SunLight.html
  - https://docs.blender.org/api/current/bpy.types.AreaLight.html
---

# Respeta la unidad de energy propia de cada tipo de luz

## Norma
Trata `energy` como vatios (W) de potencia radiante en `POINT`, `SPOT` y `AREA`, y como irradiancia en
W/m² en `SUN`; no copies valores numéricos entre tipos ni cambies `type` esperando conservar la
intensidad.

## Motivo
`energy` no está declarada en la clase base `Light`, sino en cada subclase, y su magnitud física es
distinta: potencia total emitida frente a irradiancia sobre la superficie. Un valor razonable para un
Area (cientos de W) aplicado a un Sun quema la escena por completo, y el recorrido inverso deja la
escena casi negra. Además `type` recategoriza el data-block: al cambiarlo, las propiedades específicas
del tipo anterior dejan de existir. Y con `normalize` activo (por defecto) `energy` es la potencia
total, así que agrandar la luz suaviza las sombras sin alterar la energía emitida; desactivarlo cambia
la interpretación a intensidad por unidad de área y agrandar la luz también la aclara.

## Procedimiento
```python
import bpy

RANGES = {"POINT": (10.0, 1000.0), "SPOT": (10.0, 1000.0),
          "AREA": (10.0, 1000.0), "SUN": (0.1, 10.0)}

def set_light_energy(light_data, value):
    lo, hi = RANGES[light_data.type]
    if not (lo <= value <= hi):
        raise ValueError(f"{value} fuera del rango típico {lo}-{hi} para {light_data.type} "
                         f"({'W/m^2' if light_data.type == 'SUN' else 'W'})")
    light_data.energy = value
    return light_data.energy

key = bpy.data.lights.new("BKB_Key", type="AREA")
key.size = 1.5
set_light_energy(key, 250.0)          # W

sun = bpy.data.lights.new("BKB_Sun", type="SUN")
sun.angle = 0.526 * 3.14159 / 180.0   # diámetro angular del sol real
set_light_energy(sun, 3.0)            # W/m^2
```

## Verificación
```python
assert key.type == "AREA" and 10.0 <= key.energy <= 1000.0
assert sun.type == "SUN" and 0.1 <= sun.energy <= 10.0
assert hasattr(sun, "angle") and not hasattr(sun, "size")
assert key.normalize is True
```
