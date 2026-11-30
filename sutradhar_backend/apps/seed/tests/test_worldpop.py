from django.test import SimpleTestCase

from apps.seed import worldpop


def dataset(name, *, iso3="IND", title="", files=None, size=1234):
    payload = {"alias": "pop", "name": name, "title": title or name, "iso3": iso3}
    if files is not None:
        payload["files"] = files
    if size is not None:
        payload["size"] = size
    return payload


def tif(url):
    return {"url": url, "name": url.rsplit("/", 1)[-1], "size": 42}


class PopulationAliasTests(SimpleTestCase):
    def test_finds_population_collection(self):
        collections = [
            {"alias": "births", "name": "Births", "title": "Live births"},
            {"alias": "pop", "name": "Population", "title": "WorldPop population counts"},
        ]
        self.assertEqual(worldpop.population_alias(collections), "pop")

    def test_defaults_to_pop_when_nothing_matches(self):
        self.assertEqual(worldpop.population_alias([{"alias": "ghsl", "name": "GHSL"}]), "pop")


class ChooseDatasetTests(SimpleTestCase):
    def test_picks_newest_india_ppp_tif(self):
        records = [
            dataset("ind_ppp_2015_1km_Aggregated_UNadj.tif", files=[tif("https://x/2015.tif")]),
            dataset("ind_ppp_2020_1km_Aggregated_UNadj.tif", files=[tif("https://x/2020.tif")]),
            dataset("ind_ppp_2018_1km_Aggregated_UNadj.tif", files=[tif("https://x/2018.tif")]),
        ]
        chosen = worldpop.choose_population_dataset(records)
        self.assertIsNotNone(chosen)
        self.assertIn("2020", chosen.name)
        self.assertEqual(chosen.download_url, "https://x/2020.tif")
        self.assertEqual(chosen.year, 2020)
        self.assertTrue(chosen.is_1km)

    def test_honours_explicit_year(self):
        records = [
            dataset("ind_ppp_2015_1km_UNadj.tif", files=[tif("https://x/2015.tif")]),
            dataset("ind_ppp_2020_1km_UNadj.tif", files=[tif("https://x/2020.tif")]),
        ]
        chosen = worldpop.choose_population_dataset(records, year=2015)
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.year, 2015)

    def test_skips_other_countries_and_non_ppp(self):
        records = [
            dataset("ken_ppp_2020_1km_UNadj.tif", iso3="KEN", files=[tif("https://x/ken.tif")]),
            dataset("ind_ppp_2020_1km_UNadj.tif", iso3="IND", files=[tif("https://x/ind.tif")]),
            dataset("ind_population_density_2020.csv", files=[tif("https://x/density.csv")]),
        ]
        chosen = worldpop.choose_population_dataset(records)
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.download_url, "https://x/ind.tif")

    def test_requires_geotiff_file(self):
        records = [dataset("ind_ppp_2020_1km_UNadj", files=[{"url": "https://x/readme.pdf"}])]
        self.assertIsNone(worldpop.choose_population_dataset(records))

    def test_constrained_selection_is_separate(self):
        records = [
            dataset("ind_ppp_2020_1km_UNadj.tif", files=[tif("https://x/u.tif")]),
            dataset("ind_ppp_2020_1km_Constrained.tif", files=[tif("https://x/c.tif")]),
        ]
        unconstrained = worldpop.choose_population_dataset(records)
        constrained = worldpop.choose_population_dataset(records, constrained=True)
        self.assertEqual(unconstrained.download_url, "https://x/u.tif")
        self.assertEqual(constrained.download_url, "https://x/c.tif")


class GeometryTests(SimpleTestCase):
    def test_polygon_area_of_degree_square_is_realistic(self):
        ring = [[80.0, 13.0], [80.01, 13.0], [80.01, 13.01], [80.0, 13.01], [80.0, 13.0]]
        area = worldpop.polygon_area_km2(ring)
        # ~1.1 km x ~1.08 km at Chennai's latitude.
        self.assertGreater(area, 1.1)
        self.assertLess(area, 1.3)

    def test_open_ring_is_closed_implicitly(self):
        closed = [[80.0, 13.0], [80.01, 13.0], [80.01, 13.01], [80.0, 13.01], [80.0, 13.0]]
        open_ring = closed[:-1]
        self.assertAlmostEqual(
            worldpop.polygon_area_km2(closed), worldpop.polygon_area_km2(open_ring), places=6
        )
