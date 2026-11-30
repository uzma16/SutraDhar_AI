import io
import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from apps.cities.models import City
from apps.seed import city_builder


SQUARE = [[75.80, 22.70], [75.82, 22.70], [75.82, 22.72], [75.80, 22.72], [75.80, 22.70]]


class GeometryTests(SimpleTestCase):
    def test_largest_ring_picks_biggest_multipolygon_part(self):
        small = [[0, 0], [0.001, 0], [0.001, 0.001], [0, 0.001], [0, 0]]
        geometry = {"type": "MultiPolygon", "coordinates": [[SQUARE], [small]]}
        ring = city_builder.largest_ring(geometry)
        self.assertEqual(len(ring), 4)
        self.assertIn([75.82, 22.72], ring)

    def test_centroid_and_area(self):
        lon, lat = city_builder.centroid(SQUARE)
        self.assertAlmostEqual(lon, 75.81, places=4)
        self.assertAlmostEqual(lat, 22.71, places=4)
        self.assertAlmostEqual(city_builder.polygon_area_km2(SQUARE), 4.55, places=1)

    def test_simplify_ring_keeps_corners_and_cap(self):
        dense = []
        for step in range(50):
            dense.append([75.80 + step * 0.0004, 22.70])
        for step in range(50):
            dense.append([75.82, 22.70 + step * 0.0004])
        for step in range(50):
            dense.append([75.82 - step * 0.0004, 22.72])
        for step in range(50):
            dense.append([75.80, 22.72 - step * 0.0004])
        simplified = city_builder.simplify_ring(dense + [dense[0]], tolerance=0.0005, max_points=24)
        self.assertLessEqual(len(simplified), 24)
        self.assertGreaterEqual(len(simplified), 4)

    def test_point_in_ring(self):
        self.assertTrue(city_builder.point_in_ring(75.81, 22.71, SQUARE))
        self.assertFalse(city_builder.point_in_ring(75.90, 22.71, SQUARE))

    def test_ward_for_point_falls_back_to_nearest(self):
        wards = [
            {"ward_code": "W-001", "ring": SQUARE, "centroid": (75.81, 22.71)},
            {
                "ward_code": "W-002",
                "ring": [[76.0, 22.9], [76.02, 22.9], [76.02, 22.92], [76.0, 22.92]],
                "centroid": (76.01, 22.91),
            },
        ]
        self.assertEqual(city_builder.ward_for_point(75.81, 22.71, wards), "W-001")
        self.assertEqual(city_builder.ward_for_point(76.01, 22.91, wards), "W-002")
        self.assertEqual(city_builder.ward_for_point(76.3, 23.2, wards), "W-002")


class WardNormalizationTests(SimpleTestCase):
    def test_normalize_wards_uses_lgd_properties(self):
        payload = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"sourcewardcode": "76", "ward_lgd_name": "Mundlaa Naayta"},
                    "geometry": {"type": "Polygon", "coordinates": [SQUARE]},
                }
            ],
        }
        wards = city_builder.normalize_wards(payload, "Indore Municipal Corporation", "IMC")
        self.assertEqual(len(wards), 1)
        self.assertEqual(wards[0]["ward_code"], "W-076")
        self.assertEqual(wards[0]["name"], "Mundlaa Naayta")
        self.assertEqual(wards[0]["zone_code"], "IMC")
        self.assertGreater(wards[0]["area_km2"], 4.0)

    def test_duplicate_ward_numbers_are_dropped(self):
        feature = {
            "type": "Feature",
            "properties": {"sourcewardcode": "7"},
            "geometry": {"type": "Polygon", "coordinates": [SQUARE]},
        }
        wards = city_builder.normalize_wards({"features": [feature, feature]}, "IMC", "IMC")
        self.assertEqual(len(wards), 1)


class AssetTests(SimpleTestCase):
    def _wards(self):
        return [
            {"ward_code": "W-001", "ring": SQUARE, "centroid": (75.81, 22.71)},
            {
                "ward_code": "W-002",
                "ring": [[75.84, 22.70], [75.86, 22.70], [75.86, 22.72], [75.84, 22.72]],
                "centroid": (75.85, 22.71),
            },
        ]

    def test_assets_from_overpass_classifies_and_assigns_wards(self):
        payload = {
            "elements": [
                {
                    "type": "node",
                    "id": 1,
                    "lat": 22.71,
                    "lon": 75.81,
                    "tags": {"amenity": "hospital", "name": "City Hospital", "beds": "450"},
                },
                {
                    "type": "way",
                    "id": 2,
                    "center": {"lat": 22.71, "lon": 75.85},
                    "tags": {"power": "substation", "voltage": "132000"},
                },
                {
                    "type": "node",
                    "id": 3,
                    "lat": 22.71,
                    "lon": 75.85,
                    "tags": {"amenity": "community_centre", "capacity": "300"},
                },
                {
                    "type": "node",
                    "id": 4,
                    "lat": 22.71,
                    "lon": 75.85,
                    "tags": {"amenity": "school"},
                },
            ]
        }
        assets = city_builder.assets_from_overpass(payload, self._wards())
        self.assertEqual(len(assets), 3)
        by_type = {asset["type"]: asset for asset in assets}
        self.assertEqual(by_type["HOSPITAL"]["ward_code"], "W-001")
        self.assertEqual(by_type["HOSPITAL"]["capacity"], 450)
        self.assertEqual(by_type["HOSPITAL"]["criticality"], 92)
        self.assertEqual(by_type["POWER_SUBSTATION"]["ward_code"], "W-002")
        self.assertEqual(by_type["COOLING_CENTRE"]["capacity"], 300)
        self.assertEqual(by_type["POWER_SUBSTATION"]["metadata"]["osm_id"], 2)

    def test_assets_from_overpass_dedupes_name_and_type(self):
        element = {
            "type": "node",
            "id": 9,
            "lat": 22.71,
            "lon": 75.81,
            "tags": {"amenity": "hospital", "name": "City Hospital"},
        }
        assets = city_builder.assets_from_overpass({"elements": [element, element]}, self._wards())
        self.assertEqual(len(assets), 1)


class ClimateTests(SimpleTestCase):
    def test_summer_mean_filters_months_and_nulls(self):
        dates = ["2020-01-15", "2020-03-01", "2020-04-10", "2020-06-30", "2020-07-01"]
        values = [40.0, 38.0, 41.0, None, 35.0]
        self.assertAlmostEqual(city_builder.summer_mean_tmax(dates, values), 39.5)

    def test_heat_from_climate_uses_rural_median_and_clamps(self):
        wards = [{"ward_code": "W-001"}, {"ward_code": "W-002"}, {"ward_code": "W-003"}]
        heat = city_builder.heat_from_climate(wards, [40.0, 36.0, 60.0], [37.0, 39.0, 39.0])
        self.assertEqual(heat["W-001"], 1.0)
        self.assertEqual(heat["W-002"], 0.3)
        self.assertEqual(heat["W-003"], 6.0)


class AssemblyTests(SimpleTestCase):
    def _ward(self, code, lon, lat):
        ring = [
            [lon, lat],
            [lon + 0.02, lat],
            [lon + 0.02, lat + 0.02],
            [lon, lat + 0.02],
        ]
        return {
            "ward_code": code,
            "name": f"Ward {code[-3:]}",
            "zone_name": "IMC",
            "zone_code": "IMC",
            "ring": ring,
            "centroid": (lon + 0.01, lat + 0.01),
            "area_km2": 4.5,
        }

    def test_allocate_by_area_sums_to_total(self):
        wards = [self._ward("W-001", 75.8, 22.7), self._ward("W-002", 75.9, 22.7)]
        split = city_builder.allocate_by_area(wards, 100000)
        self.assertAlmostEqual(sum(split.values()), 100000)
        self.assertAlmostEqual(split["W-001"], 50000)

    def test_build_metrics_fills_bounded_demographics(self):
        wards = [self._ward("W-001", 75.8, 22.7), self._ward("W-002", 75.9, 22.7)]
        assets = [
            {"name": "City Hospital", "type": "HOSPITAL", "lat": 22.71, "lon": 75.81},
            {"name": "Grid", "type": "POWER_SUBSTATION", "lat": 22.72, "lon": 75.82},
            {"name": "Works", "type": "WATER_PUMP", "lat": 22.73, "lon": 75.83},
        ]
        populations = {"W-001": 60000, "W-002": 40000}
        city_builder.build_metrics(wards, assets, {"W-001": 2.1, "W-002": 1.4}, populations)
        first = wards[0]
        self.assertEqual(first["population"], 60000)
        self.assertEqual(first["heat_island"], 2.1)
        self.assertGreater(first["population_density"], wards[1]["population_density"])
        self.assertTrue(0 <= first["vulnerability_score"] <= 100)
        self.assertTrue(5 <= first["elderly_population_percentage"] <= 18)
        self.assertTrue(10 <= first["outdoor_worker_percentage"] <= 40)
        self.assertTrue(20 <= first["cooling_access_percentage"] <= 70)

    def test_build_dependencies_links_lifeline_assets(self):
        assets = [
            {"name": "City Hospital", "type": "HOSPITAL", "lat": 22.71, "lon": 75.81},
            {"name": "Far Grid", "type": "POWER_SUBSTATION", "lat": 22.9, "lon": 76.1},
            {"name": "Near Grid", "type": "POWER_SUBSTATION", "lat": 22.72, "lon": 75.82},
            {"name": "Works", "type": "WATER_PUMP", "lat": 22.73, "lon": 75.83},
        ]
        edges = city_builder.build_dependencies(assets)
        targets = {(edge["source"], edge["type"]): edge["target"] for edge in edges}
        self.assertEqual(targets[("City Hospital", "ELECTRICITY")], "Near Grid")
        self.assertEqual(targets[("City Hospital", "WATER")], "Works")


class SeederRoundTripTests(TestCase):
    def test_assembled_fixture_round_trips_through_seeder(self):
        payload = {
            "features": [
                {
                    "properties": {"sourcewardcode": "1", "ward_lgd_name": "Central"},
                    "geometry": {"type": "Polygon", "coordinates": [SQUARE]},
                },
                {
                    "properties": {"sourcewardcode": "2", "ward_lgd_name": "East"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[75.84, 22.70], [75.86, 22.70], [75.86, 22.72], [75.84, 22.72]]
                        ],
                    },
                },
            ]
        }
        wards = city_builder.normalize_wards(payload, "Test Municipal Corporation", "TMC")
        overpass = {
            "elements": [
                {
                    "type": "node",
                    "id": 1,
                    "lat": 22.71,
                    "lon": 75.81,
                    "tags": {"amenity": "hospital", "name": "Test Hospital", "beds": "200"},
                },
                {
                    "type": "node",
                    "id": 2,
                    "lat": 22.71,
                    "lon": 75.85,
                    "tags": {"power": "substation", "name": "Test Substation"},
                },
            ]
        }
        assets = city_builder.assets_from_overpass(overpass, wards)
        populations = city_builder.allocate_by_area(wards, 100000)
        city_builder.build_metrics(wards, assets, {"W-001": 2.0, "W-002": 1.5}, populations)
        fixture = city_builder.assemble_fixture(
            city={
                "name": "Testpur",
                "state": "Test Pradesh",
                "country": "India",
                "latitude": 22.71,
                "longitude": 75.83,
                "population": 100000,
                "description": "test",
                "is_synthetic": False,
            },
            wards=city_builder.fixture_wards(wards),
            assets=assets,
            dependencies=city_builder.build_dependencies(assets),
            resources=city_builder.build_resources(len(wards)),
            provenance={
                "generated": "2026-01-01",
                "boundaries": {"source": "test", "url": "", "license": "test"},
                "heat_vulnerability_population": {"source": "test", "url": "", "method": "test"},
                "assets": {"source": "test", "url": "", "license": "test"},
                "notes": [],
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            path.write_text(json.dumps(fixture), encoding="utf-8")
            call_command("seed_real_data", data=str(path), stdout=io.StringIO())

        city = City.objects.get(name="Testpur", state="Test Pradesh")
        self.assertFalse(city.is_synthetic)
        self.assertEqual(city.wards.count(), 2)
        self.assertEqual(city.infrastructure.count(), 2)
        self.assertEqual(city.wards.get(ward_code="W-001").population, 50000)
        self.assertTrue(city.infrastructure.filter(name="Test Hospital", infrastructure_type="HOSPITAL").exists())
