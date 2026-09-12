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


_REGISTRY: dict[str, Recipe] = {}
_BUILTINS_LOADED = False


def register_recipe(recipe: Recipe, *, replace: bool = False) -> None:
    """Registra una receta sin acoplarla a un proveedor ni transporte."""
    if recipe.id in _REGISTRY and not replace:
        raise ValueError(f"recipe already registered: {recipe.id}")
    _REGISTRY[recipe.id] = recipe


def _load_builtins() -> None:
    global _BUILTINS_LOADED
    if _BUILTINS_LOADED:
        return
    from .recipes.core_probe import RECIPE as core_probe

    register_recipe(core_probe)
    _BUILTINS_LOADED = True


def list_recipes() -> list[dict[str, Any]]:
    _load_builtins()
    return [recipe.public() for recipe in sorted(_REGISTRY.values(), key=lambda item: item.id)]


def get_recipe(recipe_id: str) -> Recipe:
    _load_builtins()
    try:
        return _REGISTRY[recipe_id]
    except KeyError as exc:
        raise KeyError(f"unknown recipe_id: {recipe_id}") from exc
