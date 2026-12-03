
"""Run CAR-TE on exactly the saved Teal B4 candidate paths.

Original car_te_b4.py and its existing CAR_TE_RESULTS are left unchanged.
"""
import csv
import pickle
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import car_te_b4 as carte

ROOT = Path(__file__).resolve().parent
TEAL_PATHS = (ROOT / "teal/topologies/paths/path-form/"
              "B4.json-4-paths_edge-disjoint-True_dist-metric-min-hop-dict.pkl")
TEAL_RESULTS = ROOT / "teal/run/teal-total_flow-all.csv"
OUTPUT = ROOT / "CAR_TE_CONTROLLED_RESULTS"

with TEAL_PATHS.open("rb") as handle:
    TEAL_CANDIDATES = pickle.load(handle)


def route_using_teal_paths(graph, matrix):
    """Greedy initial allocation, restricted to Teal's saved 4-path sets."""
    assignments = {}
    routed = 0.0
    for source in range(matrix.shape[0]):
        for destination in range(matrix.shape[1]):
            if source == destination:
                continue
            remaining = float(matrix[source, destination])
            if remaining <= carte.EPS:
                continue
            for path in TEAL_CANDIDATES.get((source, destination), []):
                route_edges = carte.edges(path)
                if not route_edges:
                    continue
                spare = min(
                    graph[u][v]["capacity"] - graph[u][v]["traffic"]
                    for u, v in route_edges
                )
                amount = min(remaining, max(0.0, spare))
                if amount <= carte.EPS:
                    continue
                for u, v in route_edges:
                    graph[u][v]["traffic"] += amount
                assignments.setdefault((source, destination), []).append(
                    (tuple(path), amount)
                )
                routed += amount
                remaining -= amount
                if remaining <= carte.EPS:
                    break
    return routed, assignments


def alternatives_using_teal_paths(graph, source, destination, blocked_link):
    """Rerouting can use only other paths from the same Teal candidate set."""
    for path in TEAL_CANDIDATES.get((source, destination), []):
        if blocked_link not in carte.edges(path):
            yield path


def make_comparison():
    with TEAL_RESULTS.open(newline="") as f:
        teal_rows = {
            int(row["traffic_seed"]): row
            for row in csv.DictReader(f)
            if row["problem"] == "B4.json"
            and row["algo"] == "Teal"
            and row["tm_model"] == "real"
            and row["scale_factor"] == "1.0"
            and row["objective"] == "total_flow"
            and row["edge_disjoint"] == "True"
            and row["num_paths"] == "4"
        }
    with (OUTPUT / "car_te_b4_results.csv").open(newline="") as f:
        car_rows = list(csv.DictReader(f))

    comparison = []
    for car in car_rows:
        scenario = int(car["scenario"])
        teal = teal_rows[scenario]
        teal_demand = float(teal["total_demand"])
        car_demand = float(car["demand"])
        if abs(teal_demand - car_demand) > 0.02:
            raise ValueError(f"Traffic demand differs for scenario {scenario}")
        teal_routed = float(teal["obj_val"])
        car_routed = float(car["routed"])
        comparison.append({
            "scenario": scenario,
            "demand": car_demand,
            "teal_routed": teal_routed,
            "teal_allocated_pct": 100 * teal_routed / teal_demand,
            "car_te_routed": car_routed,
            "car_te_allocated_pct": 100 * car_routed / car_demand,
            "car_te_congestion_before": float(car["baseline_congestion_score"]),
            "car_te_congestion_after": float(car["car_te_congestion_score"]),
            "car_te_accepted_path_moves": int(car["accepted_path_moves"]),
        })

    csv_path = OUTPUT / "car_te_vs_teal.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(comparison[0]))
        writer.writeheader()
        writer.writerows(comparison)

    scenarios = [r["scenario"] for r in comparison]
    plt.figure(figsize=(9, 5))
    plt.plot(scenarios, [r["teal_allocated_pct"] for r in comparison],
             "o-", label="Teal")
    plt.plot(scenarios, [r["car_te_allocated_pct"] for r in comparison],
             "s-", label="CAR-TE (same Teal path sets)")
    plt.xlabel("Scenario")
    plt.ylabel("Traffic allocated (%)")
    plt.title("B4: Allocation Using the Same Candidate Path Sets")
    plt.ylim(0, 105)
    plt.grid(True)
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUTPUT / "teal_vs_car_te_allocation.png", dpi=150)
    plt.close()

    total_demand = sum(r["demand"] for r in comparison)
    teal_pct = 100 * sum(r["teal_routed"] for r in comparison) / total_demand
    car_pct = 100 * sum(r["car_te_routed"] for r in comparison) / total_demand
    print("\n--- Controlled comparison (identical candidate paths) ---")
    print(f"Teal overall allocated:   {teal_pct:.2f}%")
    print(f"CAR-TE overall allocated: {car_pct:.2f}%")
    print("Comparison CSV:", csv_path)
    print("Comparison graph:", OUTPUT / "teal_vs_car_te_allocation.png")
    print("NOTE: Same candidate paths, different traffic allocation algorithms.")
    print("NOTE: Teal's CSV does not report link congestion scores or comparable full runtimes.")


if __name__ == "__main__":
    if len(TEAL_CANDIDATES) != 132:
        raise ValueError("Unexpected number of Teal source-destination pairs")
    print("Loaded Teal candidate paths:",
          sum(len(p) for p in TEAL_CANDIDATES.values()))
    carte.RESULTS_DIR = OUTPUT
    carte.route_traffic = route_using_teal_paths
    carte.alternative_paths = alternatives_using_teal_paths
    carte.main()
    make_comparison()
