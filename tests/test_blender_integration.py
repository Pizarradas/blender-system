from __future__ import annotations

import os
import unittest
from pathlib import Path

from bkb_runtime.runner import build_command, run_headless


@unittest.skipUnless(os.environ.get("BKB_BLENDER_EXE"), "set BKB_BLENDER_EXE for Blender integration")
class BlenderIntegrationTests(unittest.TestCase):
    def test_probe_factory_scene(self) -> None:
        request = {
            "protocol_version": "1.0",
            "request_id": "integration-probe",
            "operation": "probe",
            "recipe_id": "RCP-CORE-001",
            "parameters": {},
            "execution": {"dry_run": False, "blend_path": None},
        }
        report = run_headless(os.environ["BKB_BLENDER_EXE"], request)["report"]
        self.assertEqual(report["status"], "ok")
        self.assertTrue(report["blender"]["background"])
        self.assertEqual(report["verification"]["failed"], 0)
        self.assertIn("counts", report["data"])


class RunnerSafetyTests(unittest.TestCase):
    def test_command_uses_argument_list_and_headless_mode(self) -> None:
        request = {
            "protocol_version": "1.0",
            "request_id": "command-test",
            "operation": "probe",
            "recipe_id": "RCP-CORE-001",
            "parameters": {},
            "execution": {"dry_run": False, "blend_path": None},
        }
        command = build_command(
            Path("C:/Blender/blender.exe"), request, Path("request.json"), Path("report.json")
        )
        self.assertIsInstance(command, list)
        self.assertIn("--background", command)
        self.assertIn("--factory-startup", command)
        self.assertIn("--python-exit-code", command)


if __name__ == "__main__":
    unittest.main()
