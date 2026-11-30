from django.test import SimpleTestCase

from apps.optimisation.resource_optimizer import allocate_resources


def _ward(ward_id, impact=80, population=100000, vulnerability=80, **overrides):
    base = {
        "ward_id": ward_id,
        "ward_code": f"W-0{ward_id}",
        "ward_name": f"Ward {ward_id}",
        "impact_score": impact,
        "risk_classification": "CRITICAL",
        "population": population,
        "vulnerability_score": vulnerability,
        "heat_stress": 90,
        "electricity_disruption": 75,
        "water_disruption": 70,
        "healthcare_pressure": 80,
    }
    base.update(overrides)
    return base


class ResourceAllocationTests(SimpleTestCase):
    def test_allocation_never_exceeds_inventory(self):
        inventory = {
            "WATER_TANKER": 2,
            "BACKUP_GENERATOR": 1,
            "COOLING_CENTRE_SLOTS": 100,
        }
        result = allocate_resources([_ward(1), _ward(2)], inventory)
        totals = {}
        for item in result["allocations"]:
            totals[item["intervention_type"]] = (
                totals.get(item["intervention_type"], 0) + item["quantity"]
            )
        for resource, allocated in totals.items():
            self.assertLessEqual(allocated, inventory[resource])
        for resource, remaining in result["inventory_after"].items():
            self.assertGreaterEqual(remaining, 0)

    def test_empty_inventory_produces_no_allocations(self):
        result = allocate_resources([_ward(1)], {"WATER_TANKER": 0, "BACKUP_GENERATOR": 0, "COOLING_CENTRE_SLOTS": 0})
        self.assertEqual(result["allocations"], [])

    def test_low_impact_wards_are_skipped(self):
        result = allocate_resources(
            [_ward(1, impact=10)],
            {"WATER_TANKER": 5, "BACKUP_GENERATOR": 5, "COOLING_CENTRE_SLOTS": 500},
        )
        self.assertEqual(result["allocations"], [])

    def test_higher_priority_ward_is_served_first(self):
        result = allocate_resources(
            [_ward(1, impact=60), _ward(2, impact=90)],
            {"WATER_TANKER": 1, "BACKUP_GENERATOR": 0, "COOLING_CENTRE_SLOTS": 0},
        )
        self.assertEqual(len(result["allocations"]), 1)
        self.assertEqual(result["allocations"][0]["ward_id"], 2)

    def test_recommendations_and_reductions_present(self):
        result = allocate_resources(
            [_ward(1)],
            {"WATER_TANKER": 5, "BACKUP_GENERATOR": 5, "COOLING_CENTRE_SLOTS": 500},
        )
        self.assertTrue(result["allocations"])
        for item in result["allocations"]:
            self.assertGreater(item["expected_modelled_impact_reduction"], 0)
            self.assertTrue(item["recommendation"])