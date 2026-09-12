"""Registro explícito de recetas ejecutables."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable

RecipeHandler = Callable[[Any, dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class Recipe:
    id: str
    title: str
    operation: str
    mutates_scene: bool
    effects: tuple[str, ...]
    version_min: tuple[int, int]
    handler: RecipeHandler

    def public(self) -> dict[str, Any]:
        value = asdict(self)
        value.pop("handler")
        value["version_min"] = ".".join(map(str, self.version_min))
        value["effects"] = list(self.effects)
        return value


def _recipes() -> dict[str, Recipe]:
    from .recipes.core_probe import RECIPE as core_probe

    return {core_probe.id: core_probe}


def list_recipes() -> list[dict[str, Any]]:
    return [recipe.public() for recipe in sorted(_recipes().values(), key=lambda item: item.id)]


def get_recipe(recipe_id: str) -> Recipe:
    try:
        return _recipes()[recipe_id]
    except KeyError as exc:
        raise KeyError(f"unknown recipe_id: {recipe_id}") from exc
