from io import StringIO
from unittest.mock import PropertyMock, patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.ai_engine.gemini_client import GeminiError
from apps.ai_engine.gemini_client import GeminiClient
from apps.cities.models import City
from apps.scenarios.models import Intervention, Scenario

User = get_user_model()


@override_settings(GEMINI_API_KEY="")
class ScenarioApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command(
            "seed_demo_data", "--skip-scenarios", stdout=StringIO(), stderr=StringIO()
        )
        cls.city = City.objects.get(name="Chennai")
        cls.analyst = User.objects.get(username="demo_analyst")
        cls.viewer = User.objects.get(username="demo_viewer")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.analyst)

    def _create_scenario(self, **overrides):
        payload = {
            "city_id": self.city.id,
            "name": f"Test Scenario {Scenario.objects.count() + 1}",
            "temperature": 47,
            "duration_days": 3,
            "heat_severity": "EXTREME",
            "power_disruption_percentage": 20,
            "water_reduction_percentage": 10,
            "hospital_capacity_reduction_percentage": 5,
        }
        payload.update(overrides)
        response = self.client.post("/api/v1/scenarios/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["scenario_id"]

    def _run(self, scenario_id):
        response = self.client.post(f"/api/v1/scenarios/{scenario_id}/run/")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    # --- City and infrastructure APIs -------------------------------------
    def test_city_ward_and_infrastructure_endpoints(self):
        cities = self.client.get("/api/v1/cities/")
        self.assertEqual(cities.status_code, 200)
        detail = self.client.get(f"/api/v1/cities/{self.city.id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["wards_count"], 8)

        wards = self.client.get(f"/api/v1/cities/{self.city.id}/wards/")
        self.assertEqual(len(wards.data["wards"]), 8)

        infra = self.client.get(f"/api/v1/cities/{self.city.id}/infrastructure/")
        self.assertEqual(infra.data["count"], 20)

        dependencies = self.client.get(f"/api/v1/cities/{self.city.id}/dependencies/")
        self.assertEqual(dependencies.data["count"], 22)

        graph = self.client.get(f"/api/v1/cities/{self.city.id}/dependency-graph/")
        self.assertEqual(len(graph.data["graph"]["nodes"]), 20)
        self.assertEqual(len(graph.data["graph"]["edges"]), 22)

        resources = self.client.get(f"/api/v1/cities/{self.city.id}/resources/")
        self.assertEqual(len(resources.data["resources"]), 3)

        types = self.client.get("/api/v1/infrastructure/types/")
        self.assertEqual(types.status_code, 200)
        self.assertEqual(len(types.data["types"]), 4)

        asset = self.client.get(f"/api/v1/infrastructure/{graph.data['graph']['nodes'][0]['id']}/")
        self.assertEqual(asset.status_code, 200)
        self.assertIn("dependencies", asset.data["infrastructure"])

    # --- Scenario lifecycle ------------------------------------------------
    def test_scenario_create_list_retrieve_delete(self):
        scenario_id = self._create_scenario()
        listing = self.client.get("/api/v1/scenarios/")
        self.assertGreaterEqual(listing.data["count"], 1)
        detail = self.client.get(f"/api/v1/scenarios/{scenario_id}/")
        self.assertEqual(detail.data["scenario"]["id"], scenario_id)
        self.assertIsNone(detail.data["latest_result"])
        deleted = self.client.delete(f"/api/v1/scenarios/{scenario_id}/")
        self.assertEqual(deleted.status_code, 204)

    def test_scenario_validation_rejects_extreme_with_low_temperature(self):
        response = self.client.post(
            "/api/v1/scenarios/",
            {
                "city_id": self.city.id,
                "name": "Invalid",
                "temperature": 30,
                "duration_days": 2,
                "heat_severity": "EXTREME",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["success"])

    def test_run_simulation_and_results(self):
        scenario_id = self._create_scenario()
        run = self._run(scenario_id)
        self.assertEqual(run["simulation_status"], "COMPLETED")
        self.assertGreater(run["overall_severity"], 0)
        self.assertEqual(set(run["sector_impacts"]), {"electricity", "water", "healthcare", "heat"})
        self.assertTrue(run["assumptions"])
        self.assertTrue(run["cascading_pathways"])

        results = self.client.get(f"/api/v1/scenarios/{scenario_id}/results/")
        self.assertEqual(results.status_code, 200)
        payload = results.data["results"]
        self.assertEqual(len(payload["ward_impacts"]), 8)
        self.assertTrue(payload["synthetic_data"])

        impact = self.client.get(f"/api/v1/scenarios/{scenario_id}/impact-analysis/")
        self.assertEqual(impact.status_code, 200)
        self.assertIn("high_risk_wards_count", impact.data["impact_analysis"])

        wards = self.client.get(f"/api/v1/scenarios/{scenario_id}/ward-impacts/")
        self.assertEqual(wards.data["count"], 8)

        pathways = self.client.get(f"/api/v1/scenarios/{scenario_id}/cascading-pathways/")
        self.assertEqual(pathways.status_code, 200)
        self.assertTrue(pathways.data["cascading_pathways"])

    def test_results_before_run_returns_404(self):
        scenario_id = self._create_scenario()
        response = self.client.get(f"/api/v1/scenarios/{scenario_id}/results/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "result_not_found")

    def test_normal_temperature_does_not_produce_extreme_crisis(self):
        scenario_id = self._create_scenario(
            temperature=30,
            heat_severity="NORMAL",
            power_disruption_percentage=0,
            water_reduction_percentage=0,
            hospital_capacity_reduction_percentage=0,
        )
        run = self._run(scenario_id)
        self.assertLess(run["overall_severity"], 50)
        self.assertNotEqual(run["risk_classification"], "CRITICAL")

    def test_power_disruption_affects_dependent_water_pumps(self):
        calm_id = self._create_scenario(
            temperature=40,
            heat_severity="HIGH",
            power_disruption_percentage=0,
            water_reduction_percentage=0,
        )
        outage_id = self._create_scenario(
            temperature=40,
            heat_severity="HIGH",
            power_disruption_percentage=60,
            water_reduction_percentage=0,
        )
        calm = self._run(calm_id)
        outage = self._run(outage_id)

        def pump_score(response, name):
            results = self.client.get(
                f"/api/v1/scenarios/{response['scenario_id']}/results/"
            ).data["results"]
            node = next(
                n
                for n in results["dependency_graph"]["nodes"]
                if n["name"] == name
            )
            return node["disruption_score"]

        self.assertGreater(
            pump_score(outage, "Old Market Pump"),
            pump_score(calm, "Old Market Pump"),
        )

    # --- Optimisation ------------------------------------------------------
    def test_resource_optimisation_respects_inventory_and_is_idempotent(self):
        scenario_id = self._create_scenario()
        self._run(scenario_id)

        first = self.client.post(f"/api/v1/scenarios/{scenario_id}/optimise-resources/")
        self.assertEqual(first.status_code, 200, first.data)
        interventions = first.data["interventions"]
        self.assertTrue(interventions)
        totals = {}
        for item in interventions:
            totals[item["intervention_type"]] = (
                totals.get(item["intervention_type"], 0) + item["resource_quantity"]
            )
        self.assertLessEqual(totals.get("WATER_TANKER", 0), 10)
        self.assertLessEqual(totals.get("BACKUP_GENERATOR", 0), 5)
        self.assertLessEqual(totals.get("COOLING_CENTRE_SLOTS", 0), 500)

        second = self.client.post(f"/api/v1/scenarios/{scenario_id}/optimise-resources/")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            Intervention.objects.filter(scenario_id=scenario_id).count(),
            len(second.data["interventions"]),
        )
        listed = self.client.get(f"/api/v1/scenarios/{scenario_id}/interventions/")
        self.assertEqual(listed.data["count"], len(second.data["interventions"]))

    # --- AI responses ------------------------------------------------------
    def test_ai_response_fallback_when_gemini_not_configured(self):
        scenario_id = self._create_scenario()
        self._run(scenario_id)
        response = self.client.post(f"/api/v1/scenarios/{scenario_id}/generate-response/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["fallback_used"])
        self.assertEqual(response.data["source"], "FALLBACK")
        for key in (
            "executive_summary",
            "critical_findings",
            "recommendations",
            "priority_wards",
            "assumptions",
            "uncertainties",
        ):
            self.assertIn(key, response.data["ai_response"])

        latest = self.client.get(f"/api/v1/scenarios/{scenario_id}/ai-response/")
        self.assertEqual(latest.status_code, 200)
        self.assertEqual(latest.data["source"], "FALLBACK")

    def test_gemini_failure_does_not_break_simulation(self):
        scenario_id = self._create_scenario()
        self._run(scenario_id)
        with patch.object(
            GeminiClient, "is_configured", new_callable=PropertyMock, return_value=True
        ), patch.object(
            GeminiClient, "generate_json", side_effect=GeminiError("simulated outage")
        ):
            response = self.client.post(
                f"/api/v1/scenarios/{scenario_id}/generate-response/"
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["fallback_used"])
        self.assertEqual(
            self.client.get(f"/api/v1/scenarios/{scenario_id}/results/").status_code, 200
        )

    # --- Comparison --------------------------------------------------------
    def test_compare_baseline_and_intervention_scenarios(self):
        baseline_id = self._create_scenario(
            name="Compare Baseline",
            scenario_configuration={"apply_interventions": False},
        )
        intervention_id = self._create_scenario(
            name="Compare Intervention",
            scenario_configuration={"apply_interventions": True},
        )
        self._run(baseline_id)
        self._run(intervention_id)
        optimise = self.client.post(
            f"/api/v1/scenarios/{intervention_id}/optimise-resources/"
        )
        self.assertEqual(optimise.status_code, 200)
        self._run(intervention_id)

        response = self.client.post(
            "/api/v1/scenarios/compare/",
            {
                "baseline_scenario_id": baseline_id,
                "intervention_scenario_id": intervention_id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        comparison = response.data["comparison"]
        self.assertIn("modelled_impact_reduction_percentage", comparison)
        self.assertGreaterEqual(comparison["modelled_impact_reduction_points"], 0)
        self.assertIn("electricity", comparison["sector_comparison"])
        self.assertTrue(comparison["resource_utilisation"])
        self.assertIn("label", comparison)

    # --- Permissions -------------------------------------------------------
    def test_viewer_cannot_write(self):
        self.client.force_authenticate(self.viewer)
        response = self.client.post(
            "/api/v1/scenarios/",
            {
                "city_id": self.city.id,
                "name": "Viewer attempt",
                "temperature": 47,
                "duration_days": 3,
                "heat_severity": "EXTREME",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get("/api/v1/cities/").status_code, 200)

    def test_invalid_comparison_same_scenario_rejected(self):
        scenario_id = self._create_scenario()
        self._run(scenario_id)
        response = self.client.post(
            "/api/v1/scenarios/compare/",
            {
                "baseline_scenario_id": scenario_id,
                "intervention_scenario_id": scenario_id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "invalid_comparison")