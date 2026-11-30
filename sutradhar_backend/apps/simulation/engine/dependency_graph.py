"""Infrastructure dependency graph and cascading impact propagation.

Propagation uses a bounded, damped noisy-OR aggregation:

    combined_incoming = 100 * (1 - product(1 - c_i / 100))
    c_i = source_disruption/100 * dependency_strength * impact_multiplier * damping * 100

A node's score never decreases during propagation (max with the combined
incoming value), scores are clamped to 0-100, and iteration stops when no
node changes by more than the convergence threshold or the iteration cap is hit.
"""
from itertools import islice

import networkx as nx
from django.conf import settings

from apps.common.utils import clamp, rounded

AGGREGATION_METHOD = "damped_noisy_or_max"
HOSPITAL = "HOSPITAL"
POWER_SUBSTATION = "POWER_SUBSTATION"
WATER_PUMP = "WATER_PUMP"
COOLING_CENTRE = "COOLING_CENTRE"


def build_graph(infrastructure: list[dict], dependencies: list[dict]) -> nx.DiGraph:
    graph = nx.DiGraph()
    for node in infrastructure:
        graph.add_node(
            node["id"],
            name=node["name"],
            infrastructure_type=node["type"],
            ward_id=node.get("ward_id"),
            ward_code=node.get("ward_code", ""),
            capacity=node.get("capacity", 0),
            criticality_score=node.get("criticality_score", 0),
            backup_capacity=node.get("backup_capacity", 0),
            current_status=node.get("current_status", "OPERATIONAL"),
            latitude=node.get("latitude"),
            longitude=node.get("longitude"),
        )
    for edge in dependencies:
        source, target = edge["source"], edge["target"]
        if source not in graph or target not in graph:
            continue
        graph.add_edge(
            source,
            target,
            dependency_type=edge.get("dependency_type", "OTHER"),
            strength=clamp(float(edge.get("strength", 0.5)), 0.0, 1.0),
            multiplier=clamp(float(edge.get("multiplier", 1.0)), 0.0, 3.0),
            description=edge.get("description", ""),
        )
    return graph


def initial_disruption(infrastructure: list[dict], sector_scores: dict) -> dict[int, float]:
    scores: dict[int, float] = {}
    for node in infrastructure:
        node_type = node["type"]
        if node_type == POWER_SUBSTATION:
            base = sector_scores["electricity"]
        elif node_type == WATER_PUMP:
            base = sector_scores["water"]
        elif node_type == HOSPITAL:
            base = sector_scores["healthcare"]
        else:
            base = sector_scores["heat"] * 0.6

        status = node.get("current_status", "OPERATIONAL")
        if status == "OFFLINE":
            base += 20.0
        elif status == "DEGRADED":
            base += 8.0
        scores[node["id"]] = clamp(base)
    return scores


def propagate(
    graph: nx.DiGraph,
    initial_scores: dict[int, float],
    config: dict | None = None,
) -> dict:
    cfg = (config or settings.SIMULATION_CONFIG)["propagation"]
    damping = cfg["damping"]
    backup_weight = cfg["backup_mitigation_weight"]
    threshold = cfg["convergence_threshold"]
    max_iterations = cfg["max_iterations"]

    scores = {node: clamp(initial_scores.get(node, 0.0)) for node in graph.nodes}
    iterations = 0
    converged = False

    for iteration in range(max_iterations):
        incoming: dict[int, list[float]] = {node: [] for node in graph.nodes}
        for source, target, data in graph.edges(data=True):
            source_score = scores[source]
            if source_score <= 0:
                continue
            contribution = (
                (source_score / 100.0)
                * data["strength"]
                * data["multiplier"]
                * damping
                * 100.0
            )
            target_type = graph.nodes[target].get("infrastructure_type")
            if target_type == HOSPITAL and data["dependency_type"] == "ELECTRICITY":
                backup = clamp(graph.nodes[target].get("backup_capacity", 0.0))
                contribution *= 1.0 - (backup / 100.0) * backup_weight
            if contribution > 0.01:
                incoming[target].append(contribution)

        updated = dict(scores)
        max_change = 0.0
        for node, contributions in incoming.items():
            if not contributions:
                continue
            remaining = 1.0
            for contribution in contributions:
                remaining *= 1.0 - min(100.0, contribution) / 100.0
            combined = clamp(100.0 * (1.0 - remaining))
            candidate = max(scores[node], combined)
            max_change = max(max_change, candidate - scores[node])
            updated[node] = candidate

        scores = updated
        iterations = iteration + 1
        if max_change < threshold:
            converged = True
            break

    edge_contributions = []
    for source, target, data in graph.edges(data=True):
        edge_contributions.append(
            {
                "source": source,
                "target": target,
                "dependency_type": data["dependency_type"],
                "contribution": rounded(
                    (scores[source] / 100.0)
                    * data["strength"]
                    * data["multiplier"]
                    * damping
                    * 100.0
                ),
                "strength": data["strength"],
                "impact_multiplier": data["multiplier"],
            }
        )
    edge_contributions.sort(key=lambda item: item["contribution"], reverse=True)

    return {
        "scores": {node: rounded(score) for node, score in scores.items()},
        "iterations": iterations,
        "converged": converged,
        "max_iterations": max_iterations,
        "aggregation": AGGREGATION_METHOD,
        "edge_contributions": edge_contributions,
    }


def simulated_status(score: float) -> str:
    if score >= 85:
        return "OFFLINE"
    if score >= 55:
        return "DEGRADED"
    return "OPERATIONAL"


def graph_payload(graph: nx.DiGraph, scores: dict[int, float]) -> dict:
    nodes = []
    for node_id, data in graph.nodes(data=True):
        score = scores.get(node_id, 0.0)
        nodes.append(
            {
                "id": node_id,
                "name": data.get("name"),
                "infrastructure_type": data.get("infrastructure_type"),
                "ward_id": data.get("ward_id"),
                "ward_code": data.get("ward_code"),
                "criticality_score": data.get("criticality_score"),
                "current_status": data.get("current_status"),
                "simulated_status": simulated_status(score),
                "disruption_score": rounded(score),
                "latitude": data.get("latitude"),
                "longitude": data.get("longitude"),
            }
        )
    edges = [
        {
            "source": source,
            "target": target,
            "dependency_type": data["dependency_type"],
            "dependency_strength": data["strength"],
            "impact_multiplier": data["multiplier"],
            "description": data.get("description", ""),
        }
        for source, target, data in graph.edges(data=True)
    ]
    return {"directed": True, "nodes": nodes, "edges": edges}


def extract_pathways(
    graph: nx.DiGraph,
    scores: dict[int, float],
    limit: int = 8,
    max_paths_per_pair: int = 10,
) -> list[dict]:
    """Return the highest-impact simple dependency paths ending in hospitals."""
    sources = [
        node
        for node in graph.nodes
        if graph.out_degree(node) > 0 and scores.get(node, 0.0) >= 20.0
    ]
    targets = [
        node
        for node in graph.nodes
        if graph.nodes[node].get("infrastructure_type") == HOSPITAL
    ]

    results: dict[tuple, dict] = {}
    for source in sources:
        for target in targets:
            if source == target:
                continue
            try:
                paths = islice(
                    nx.all_simple_paths(graph, source, target, cutoff=3),
                    max_paths_per_pair,
                )
                for path in paths:
                    coupling = 1.0
                    for first, second in zip(path, path[1:]):
                        edge = graph.edges[first, second]
                        coupling *= min(1.0, edge["strength"] * edge["multiplier"])
                    pathway_score = clamp(scores.get(source, 0.0) * coupling)
                    key = tuple(path)
                    if key in results:
                        continue
                    results[key] = {
                        "path": [
                            {
                                "id": node,
                                "name": graph.nodes[node].get("name"),
                                "infrastructure_type": graph.nodes[node].get(
                                    "infrastructure_type"
                                ),
                            }
                            for node in path
                        ],
                        "source": source,
                        "target": target,
                        "pathway_score": rounded(pathway_score),
                        "coupling": rounded(coupling, 3),
                        "description": " -> ".join(
                            graph.nodes[node].get("name", str(node)) for node in path
                        ),
                    }
            except nx.NetworkXError:
                continue

    pathways = sorted(
        results.values(), key=lambda item: item["pathway_score"], reverse=True
    )
    return pathways[:limit]