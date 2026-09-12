from __future__ import annotations

import unittest

from tools.new_knowledge import slug


class NewKnowledgeTests(unittest.TestCase):
    def test_slug_is_path_safe(self) -> None:
        value = slug("Tutorial: ../../escape & Bevel")
        self.assertEqual(value, "tutorial-escape-bevel")
        self.assertNotIn("/", value)
        self.assertNotIn("\\", value)


if __name__ == "__main__":
    unittest.main()
