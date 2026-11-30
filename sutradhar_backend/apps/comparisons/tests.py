from django.test import SimpleTestCase

from apps.comparisons.services import _change


class ComparisonMathTests(SimpleTestCase):
    def test_zero_baseline_is_handled_safely(self):
        result = _change(0, 0)
        self.assertEqual(result["relative_reduction_percentage"], 0.0)
        self.assertEqual(result["change_percentage"], 0.0)

    def test_reduction_percentage(self):
        result = _change(100, 50)
        self.assertEqual(result["relative_reduction_percentage"], 50.0)

    def test_increase_is_reported(self):
        result = _change(50, 75)
        self.assertGreater(result["absolute_change"], 0)
        self.assertLess(result["relative_reduction_percentage"], 0)