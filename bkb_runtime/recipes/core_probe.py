"""Implementación ejecutable de RCP-CORE-001."""

from __future__ import annotations

from typing import Any

from bkb_runtime.registry import Recipe


def _names(items: Any) -> list[str]:
    return sorted(item.name for item in items)


def run(bpy: Any, parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    active = view_layer.objects.active
    unit = scene.unit_settings
    datablock_names = (
        "objects",
        "meshes",
        "materials",
        "images",
        "node_groups",
        "actions",
        "armatures",
        "collections",
    )
    counts = {name: len(getattr(bpy.data, name)) for name in datablock_names}
    orphan_names = (
        "meshes",
        "materials",
        "images",
        "node_groups",
        "actions",
    )
    orphans = {
        name: _names(item for item in getattr(bpy.data, name) if item.users == 0)
        for name in orphan_names
    }
    return {
        "file": bpy.data.filepath or None,
        "is_dirty": bool(bpy.data.is_dirty),
        "scene": scene.name,
        "view_layer": view_layer.name,
        "mode": bpy.context.mode,
        "active_object": active.name if active else None,
        "selected": sorted(
            item.name for item in view_layer.objects if item.select_get(view_layer=view_layer)
        ),
        "units": {
            "system": unit.system,
            "scale_length": unit.scale_length,
            "length_unit": unit.length_unit,
            "system_rotation": unit.system_rotation,
        },
        "frame": {
            "current": scene.frame_current,
            "start": scene.frame_start,
            "end": scene.frame_end,
            "fps": scene.render.fps,
        },
        "engine": scene.render.engine,
        "counts": counts,
        "objects": {item.name: item.type for item in scene.objects},
        "orphans": orphans,
        "orphans_total": sum(len(items) for items in orphans.values()),
        "linked_libraries": _names(bpy.data.libraries),
        "agent_owned": sorted(
            item.name for item in bpy.data.objects if item.get("BKB_created_by") == "bkb-agent"
        ),
    }


RECIPE = Recipe(
    id="RCP-CORE-001",
    title="Censo JSON completo para PROBE",
    operation="probe",
    mutates_scene=False,
    effects=("scene:read",),
    version_min=(4, 5),
    handler=run,
)
