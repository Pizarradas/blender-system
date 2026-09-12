from __future__ import annotations

import unittest

from bkb_runtime.contracts import ContractError, validate_request


def valid_request() -> dict:
    return {
        "protocol_version": "1.0",
        "request_id": "test-1",
        "operation": "probe",
        "recipe_id": "RCP-CORE-001",
        "parameters": {},
        "execution": {"dry_run": False, "blend_path": None},
    }


class ContractTests(unittest.TestCase):
    def test_accepts_canonical_request(self) -> None:
        self.assertEqual(validate_request(valid_request())["request_id"], "test-1")

    def test_rejects_unknown_top_level_field(self) -> None:
        request = valid_request()
        request["provider"] = "vendor-specific"
        with self.assertRaisesRegex(ContractError, "unknown fields"):
            validate_request(request)

    def test_rejects_unknown_execution_field(self) -> None:
        request = valid_request()
        request["execution"]["auto_approve"] = True
        with self.assertRaisesRegex(ContractError, "unknown execution fields"):
            validate_request(request)

    def test_rejects_protocol_drift(self) -> None:
        request = valid_request()
        request["protocol_version"] = "2.0"
        with self.assertRaisesRegex(ContractError, "unsupported protocol_version"):
            validate_request(request)


if __name__ == "__main__":
    unittest.main()
