from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from bkb_runtime.extensions import ExtensionError, discover_extensions, read_manifest


def make_extension(root: Path, extension_id: str = "test-extension") -> Path:
    extension = root / extension_id
    extension.mkdir()
    (extension / "knowledge.md").write_text("# Knowledge\n", encoding="utf-8")
    (extension / "recipes.py").write_text("def register():\n    pass\n", encoding="utf-8")
    manifest = {
        "schema_version": "1.0",
        "id": extension_id,
        "version": "1.0.0",
        "title": "Test extension",
        "domains": ["CORE"],
        "knowledge": ["knowledge.md"],
        "recipe_modules": ["recipes.py"],
    }
    (extension / "bkb-extension.json").write_text(json.dumps(manifest), encoding="utf-8")
    return extension


class ExtensionTests(unittest.TestCase):
    def test_discovers_without_executing_modules(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            extension = make_extension(Path(folder))
            manifest = discover_extensions([extension])[0]
            self.assertEqual(manifest["id"], "test-extension")

    def test_rejects_paths_outside_extension(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            extension = make_extension(root)
            manifest_path = extension / "bkb-extension.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["knowledge"] = ["../outside.md"]
            (root / "outside.md").write_text("outside", encoding="utf-8")
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ExtensionError, "escapes its root"):
                read_manifest(extension)

    def test_rejects_duplicate_extension_ids(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = make_extension(root, "first-extension")
            second = make_extension(root, "second-extension")
            second_manifest = second / "bkb-extension.json"
            value = json.loads(second_manifest.read_text(encoding="utf-8"))
            value["id"] = "first-extension"
            second_manifest.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(ExtensionError, "duplicate extension ids"):
                discover_extensions([first, second])


if __name__ == "__main__":
    unittest.main()

