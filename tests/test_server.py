from __future__ import annotations

import io
import json
import unittest

from bkb_runtime.server import dispatch, serve


class ServerTests(unittest.TestCase):
    def test_capabilities_are_provider_neutral(self) -> None:
        response = dispatch({"id": "1", "method": "capabilities", "params": {}})
        encoded = json.dumps(response).lower()
        self.assertIsNone(response["error"])
        self.assertNotIn("claude", encoded)
        self.assertNotIn("codex", encoded)

    def test_unknown_method_is_structured_error(self) -> None:
        response = dispatch({"id": "2", "method": "unknown", "params": {}})
        self.assertIsNone(response["result"])
        self.assertEqual(response["error"]["type"], "ValueError")

    def test_jsonl_server_recovers_after_bad_message(self) -> None:
        source = io.StringIO("not-json\n{\"id\":\"3\",\"method\":\"capabilities\",\"params\":{}}\n")
        target = io.StringIO()
        serve(source, target)
        lines = [json.loads(line) for line in target.getvalue().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertIsNotNone(lines[0]["error"])
        self.assertIsNone(lines[1]["error"])


if __name__ == "__main__":
    unittest.main()
