from __future__ import annotations

import unittest

from bkb_runtime.registry import get_recipe, list_recipes


class RegistryTests(unittest.TestCase):
    def test_core_probe_is_registered_as_read_only(self) -> None:
        recipe = get_recipe("RCP-CORE-001")
        self.assertFalse(recipe.mutates_scene)
        self.assertEqual(recipe.operation, "probe")
        self.assertIn("scene:read", recipe.effects)

    def test_public_recipe_does_not_expose_callable(self) -> None:
        public = list_recipes()[0]
        self.assertNotIn("handler", public)
        self.assertEqual(public["version_min"], "4.5")


if __name__ == "__main__":
    unittest.main()
