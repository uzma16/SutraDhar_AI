from django.test import SimpleTestCase

from apps.simulation.engine import impact_analysis


WARD = {
    "id": 1,
    "name": "Old Market",
    "ward_code": "W-01",
    "population": 100000,
    "vulnerability_score": 80,
    "elderly_population_percentage": 15,
    "outdoor_worker_percentage": 20,
    "cooling_access_percentage": 20,
}
INFRASTRUCTURE = [
    {"id": 1, "name": "Substation", "type": "POWER_SUBSTATION", "ward_id": 1, "ward_code": "W-01"},
    {"id": 2, "name": "Pump", "type": "WATER_PUMP", "ward_id": 1, "ward_code": "W-01"},
    {"id": 3, "name": "Hospital", "type": "HOSPITAL", "ward_id": 1, "ward_code": "W-01"},
]
SECTORS = {"heat": 70, "electricity": 60, "water": 55, "healthcare": 65}


class WardImpactTests(SimpleTestCase):
    def _run(self, interventions=None):
        return impact_analysis.calculate_ward_impacts(
            wards=[WARD],
            infrastructure=INFRASTRUCTURE,
            node_scores={1: 60, 2: 55, 3: 65},
            sector_scores=SECTORS,
            temperature=45,
            duration_days=3,
            interventions=interventions,
        )[0]

    def test_scores_and_classification(self):
        ward = self._run()
        self.assertLessEqual(ward["impact_score"], 100)
        self.assertGreaterEqual(ward["impact_score"], 0)
        self.assertIn(ward["risk_classification"], {"LOW", "MODERATE", "HIGH", "CRITICAL"})
        self.assertLessEqual(ward["exposed_population"], WARD["population"])
        self.assertLessEqual(
            ward["vulnerable_population_exposed"], ward["exposed_population"]
        )

    def test_interventions_reduce_modelled_impact(self):
        baseline = self._run()
        relieved = self._run(
            interventions=[
                {"ward_id": 1, "type": "WATER_TANKER", "quantity": 2},
                {"ward_id": 1, "type": "BACKUP_GENERATOR", "quantity": 1},
                {"ward_id": 1, "type": "COOLING_CENTRE_SLOTS", "quantity": 200},
            ]
        )
        self.assertLess(relieved["impact_score"], baseline["impact_score"])
        self.assertLess(relieved["water_disruption"], baseline["water_disruption"])

    def test_risk_classification_boundaries(self):
        self.assertEqual(impact_analysis.risk_classification(25), "LOW")
        self.assertEqual(impact_analysis.risk_classification(26), "MODERATE")
        self.assertEqual(impact_analysis.risk_classification(75), "HIGH")
        self.assertEqual(impact_analysis.risk_classification(76), "CRITICAL")

    def test_ward_without_assets_falls_back_to_city_sector_scores(self):
        ward = {**WARD, "id": 99, "ward_code": "W-99"}
        result = impact_analysis.calculate_ward_impacts(
            wards=[ward],
            infrastructure=INFRASTRUCTURE,
            node_scores={1: 60, 2: 55, 3: 65},
            sector_scores=SECTORS,
            temperature=45,
            duration_days=3,
        )[0]
        self.assertGreater(result["electricity_disruption"], 0)