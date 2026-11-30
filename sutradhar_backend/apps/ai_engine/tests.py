from django.test import SimpleTestCase

from apps.ai_engine.response_service import (
    AIResponseValidationError,
    validate_ai_payload,
)

VALID = {
    "executive_summary": "Elevated pressure across services.",
    "critical_findings": ["Finding one"],
    "cascading_impacts": ["Power to pump"],
    "recommendations": ["Deploy tanker"],
    "priority_wards": [{"ward_code": "W-01", "priority": "HIGH"}],
    "resource_tradeoffs": ["Tankers vs generators"],
    "assumptions": ["Synthetic data"],
    "uncertainties": ["Prototype thresholds"],
}


class AIResponseValidationTests(SimpleTestCase):
    def test_valid_payload_passes(self):
        result = validate_ai_payload(VALID)
        self.assertEqual(result["executive_summary"], VALID["executive_summary"])
        self.assertEqual(len(result["critical_findings"]), 1)

    def test_missing_summary_rejected(self):
        payload = dict(VALID)
        payload.pop("executive_summary")
        with self.assertRaises(AIResponseValidationError):
            validate_ai_payload(payload)

    def test_non_list_field_rejected(self):
        payload = {**VALID, "recommendations": "Deploy tanker"}
        with self.assertRaises(AIResponseValidationError):
            validate_ai_payload(payload)

    def test_lists_are_truncated(self):
        payload = {**VALID, "critical_findings": [f"f{i}" for i in range(20)]}
        result = validate_ai_payload(payload)
        self.assertEqual(len(result["critical_findings"]), 8)

    def test_scalar_items_are_normalised(self):
        payload = {**VALID, "assumptions": [1, True, "x"]}
        result = validate_ai_payload(payload)
        self.assertEqual(result["assumptions"], ["1", "True", "x"])

    def test_non_object_rejected(self):
        with self.assertRaises(AIResponseValidationError):
            validate_ai_payload(["not", "an", "object"])