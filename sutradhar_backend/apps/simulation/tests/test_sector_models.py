from django.test import SimpleTestCase

from apps.simulation.engine import electricity_model, healthcare_model, water_model


class ElectricityModelTests(SimpleTestCase):
    def test_zero_heat_and_zero_disruption_has_no_impact(self):
        result = electricity_model.calculate(0, 1000, 0)
        self.assertAlmostEqual(result["score"], 0.0, places=1)

    def test_heat_increases_disruption(self):
        low = electricity_model.calculate(10, 1000, 0)["score"]
        high = electricity_model.calculate(80, 1000, 0)["score"]
        self.assertGreater(high, low)

    def test_direct_power_disruption_increases_impact(self):
        without = electricity_model.calculate(50, 1000, 0)["score"]
        with_outage = electricity_model.calculate(50, 1000, 40)["score"]
        self.assertGreater(with_outage, without)

    def test_without_capacity_uses_direct_disruption(self):
        result = electricity_model.calculate(50, 0, 25)
        self.assertAlmostEqual(result["score"], 25.0, places=1)


class WaterModelTests(SimpleTestCase):
    def test_no_disruption_means_full_availability(self):
        result = water_model.calculate(0, 0, 1000, 0)
        self.assertAlmostEqual(result["score"], 0.0, places=1)
        self.assertAlmostEqual(result["availability_score"], 100.0, places=1)

    def test_power_disruption_reduces_water_availability(self):
        healthy = water_model.calculate(0, 0, 1000, 0)["availability_score"]
        outage = water_model.calculate(50, 0, 1000, 0)["availability_score"]
        self.assertGreater(healthy, outage)

    def test_water_reduction_reduces_availability(self):
        base = water_model.calculate(20, 0, 1000, 30)["availability_score"]
        reduced = water_model.calculate(20, 30, 1000, 30)["availability_score"]
        self.assertGreater(base, reduced)

    def test_availability_never_negative(self):
        result = water_model.calculate(100, 100, 1000, 100)
        self.assertGreaterEqual(result["availability_score"], 0)


class HealthcareModelTests(SimpleTestCase):
    def test_backup_power_coverage_is_capacity_weighted(self):
        hospitals = [
            {"capacity": 1000, "backup_capacity": 40},
            {"capacity": 1000, "backup_capacity": 0},
        ]
        self.assertAlmostEqual(healthcare_model.backup_power_coverage(hospitals), 20.0, places=1)

    def test_backup_generators_reduce_power_outage_pressure(self):
        without_backup = healthcare_model.calculate(
            50, 60, 0, [{"capacity": 1000, "backup_capacity": 0}]
        )["score"]
        with_backup = healthcare_model.calculate(
            50, 60, 0, [{"capacity": 1000, "backup_capacity": 80}]
        )["score"]
        self.assertLess(with_backup, without_backup)

    def test_heat_increases_pressure(self):
        cool = healthcare_model.calculate(10, 20, 0, [{"capacity": 500, "backup_capacity": 30}])["score"]
        hot = healthcare_model.calculate(90, 20, 0, [{"capacity": 500, "backup_capacity": 30}])["score"]
        self.assertGreater(hot, cool)

    def test_pressure_bounded(self):
        result = healthcare_model.calculate(100, 100, 90, [{"capacity": 100, "backup_capacity": 0}])
        self.assertLessEqual(result["score"], 100)