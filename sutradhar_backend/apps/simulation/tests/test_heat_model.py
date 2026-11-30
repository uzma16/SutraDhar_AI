from django.test import SimpleTestCase

from apps.simulation.engine import heat_model


class HeatStressTests(SimpleTestCase):
    def test_normal_temperature_stays_low(self):
        result = heat_model.calculate(30, 3, 50)
        self.assertLess(result["score"], 30)
        self.assertEqual(result["category"], "BASELINE")

    def test_extreme_temperature_is_high_but_bounded(self):
        result = heat_model.calculate(47, 3, 75)
        self.assertGreaterEqual(result["score"], 60)
        self.assertLessEqual(result["score"], 100)
        self.assertEqual(result["category"], "EXTREME")

    def test_monotonic_in_temperature_duration_and_vulnerability(self):
        base = heat_model.calculate(40, 3, 50)["score"]
        self.assertGreater(heat_model.calculate(43, 3, 50)["score"], base)
        self.assertGreater(heat_model.calculate(40, 5, 50)["score"], base)
        self.assertGreater(heat_model.calculate(40, 3, 90)["score"], base)

    def test_score_is_clamped_for_extreme_inputs(self):
        result = heat_model.calculate(60, 14, 100)
        self.assertLessEqual(result["score"], 100)
        self.assertGreaterEqual(result["score"], 0)

    def test_category_boundaries(self):
        self.assertEqual(heat_model.heat_category(34.9), "BASELINE")
        self.assertEqual(heat_model.heat_category(37), "ELEVATED")
        self.assertEqual(heat_model.heat_category(42), "HIGH")
        self.assertEqual(heat_model.heat_category(46), "EXTREME")