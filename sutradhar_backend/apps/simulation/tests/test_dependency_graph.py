from django.test import SimpleTestCase

from apps.simulation.engine import dependency_graph


def _node(node_id, name, node_type, backup=0):
    return {
        "id": node_id,
        "name": name,
        "type": node_type,
        "ward_id": 1,
        "ward_code": "W-01",
        "capacity": 100,
        "criticality_score": 80,
        "backup_capacity": backup,
        "current_status": "OPERATIONAL",
        "latitude": 0,
        "longitude": 0,
    }


def _edge(source, target, dep_type="ELECTRICITY", strength=0.9, multiplier=1.0):
    return {
        "source": source,
        "target": target,
        "dependency_type": dep_type,
        "strength": strength,
        "multiplier": multiplier,
        "description": "",
    }


class DependencyPropagationTests(SimpleTestCase):
    def setUp(self):
        self.infrastructure = [
            _node(1, "Substation", "POWER_SUBSTATION"),
            _node(2, "Pump", "WATER_PUMP"),
            _node(3, "Hospital", "HOSPITAL"),
            _node(4, "Unrelated", "HOSPITAL"),
        ]
        self.dependencies = [
            _edge(1, 2),
            _edge(2, 3, "WATER", 0.6, 1.0),
        ]
        self.graph = dependency_graph.build_graph(self.infrastructure, self.dependencies)

    def test_power_disruption_propagates_to_dependent_pump(self):
        result = dependency_graph.propagate(self.graph, {1: 80.0, 2: 0.0, 3: 0.0, 4: 0.0})
        self.assertGreater(result["scores"][2], 0.0)
        self.assertGreater(result["scores"][3], 0.0)

    def test_unrelated_infrastructure_is_untouched(self):
        result = dependency_graph.propagate(self.graph, {1: 80.0, 2: 0.0, 3: 0.0, 4: 0.0})
        self.assertEqual(result["scores"][4], 0.0)

    def test_pump_disruption_does_not_affect_unrelated_asset(self):
        graph = dependency_graph.build_graph(
            [_node(2, "Pump", "WATER_PUMP"), _node(4, "Unrelated", "HOSPITAL")],
            [],
        )
        result = dependency_graph.propagate(graph, {2: 70.0, 4: 0.0})
        self.assertEqual(result["scores"][4], 0.0)

    def test_backup_capacity_reduces_propagated_hospital_impact(self):
        no_backup_infra = [
            _node(1, "Substation", "POWER_SUBSTATION"),
            _node(3, "Hospital", "HOSPITAL", backup=0),
        ]
        backup_infra = [
            _node(1, "Substation", "POWER_SUBSTATION"),
            _node(3, "Hospital", "HOSPITAL", backup=80),
        ]
        edges = [_edge(1, 3, "ELECTRICITY", 1.0, 1.0)]
        no_backup = dependency_graph.propagate(
            dependency_graph.build_graph(no_backup_infra, edges), {1: 90.0, 3: 0.0}
        )
        with_backup = dependency_graph.propagate(
            dependency_graph.build_graph(backup_infra, edges), {1: 90.0, 3: 0.0}
        )
        self.assertLess(with_backup["scores"][3], no_backup["scores"][3])

    def test_propagation_is_bounded_and_converges(self):
        result = dependency_graph.propagate(self.graph, {1: 100.0, 2: 100.0, 3: 100.0, 4: 0.0})
        for score in result["scores"].values():
            self.assertGreaterEqual(score, 0)
            self.assertLessEqual(score, 100)
        self.assertTrue(result["converged"])
        self.assertLessEqual(result["iterations"], result["max_iterations"])

    def test_pathways_end_at_hospitals(self):
        graph = dependency_graph.build_graph(self.infrastructure, self.dependencies)
        pathways = dependency_graph.extract_pathways(graph, {1: 80.0, 2: 40.0, 3: 50.0})
        self.assertTrue(pathways)
        for pathway in pathways:
            self.assertEqual(pathway["path"][-1]["id"], 3)