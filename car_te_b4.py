
"""CAR-TE evaluation on Teal's B4 topology and scenarios 28-35.

Scenarios are independently routed; only congestion streak counters carry over.
The baseline is greedy shortest-simple-path allocation, NOT the Teal algorithm.
"""
import csv
import json
import pickle
from copy import deepcopy
from itertools import islice
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np


# Research files and settings
PROJECT_DIR = Path(__file__).resolve().parent
TEAL_DIR = PROJECT_DIR / "teal"
TOPOLOGY_FILE = TEAL_DIR / "topologies" / "B4.json"
TRAFFIC_DIR = TEAL_DIR / "traffic-matrices" / "real"
RESULTS_DIR = PROJECT_DIR / "CAR_TE_RESULTS"

CONGESTION_THRESHOLD = 90.0
MINIMUM_IMPROVEMENT = 10.0

BASELINE_PATHS = 4
ALTERNATIVE_PATHS = 8
MAX_MOVES_PER_LINK = 60

SCENARIOS = range(28, 36)
EPS = 1e-7


def load_network():
    # Load the B4 network topology used by Teal
    with open(TOPOLOGY_FILE, "r") as file:
        graph = nx.node_link_graph(json.load(file))

    for _, _, data in graph.edges(data=True):
        data["traffic"] = 0.0

        if data["capacity"] <= 0:
            raise ValueError(
                "All B4 links must have positive capacity"
            )

    return graph


def load_traffic_matrix(scenario):
    # Load the traffic matrix for the selected scenario
    filename = f"B4.json_real_{scenario}_1.0_traffic-matrix.pkl"

    with open(TRAFFIC_DIR / filename, "rb") as file:
        return np.asarray(pickle.load(file), dtype=float)


def edges(path):
    # Convert a path into individual network links
    return list(zip(path, path[1:]))


def utilization(graph, link):
    # Calculate utilization percentage for a link
    data = graph[link[0]][link[1]]

    return 100.0 * data["traffic"] / data["capacity"]


def max_utilization(graph):
    # Find the highest utilization in the network
    return max(
        utilization(graph, link)
        for link in graph.edges()
    )


def congested_links(graph):
    # Detect links operating at or above 90%
    return {
        link
        for link in graph.edges()
        if utilization(graph, link) >= CONGESTION_THRESHOLD - EPS
    }


def congestion_score(graph):
    # Measure congestion above 90% across all links
    # A lower score means less overall congestion
    return sum(
        max(
            0.0,
            utilization(graph, link) - CONGESTION_THRESHOLD
        ) ** 2
        for link in graph.edges()
    )


def route_traffic(graph, matrix):
    # Initial greedy routing using up to four shortest paths
    assignments = {}
    total_routed = 0.0

    for source in range(matrix.shape[0]):
        for destination in range(matrix.shape[1]):

            if source == destination:
                continue

            remaining = float(matrix[source, destination])

            if remaining <= EPS:
                continue

            try:
                paths = islice(
                    nx.shortest_simple_paths(
                        graph, source, destination
                    ),
                    BASELINE_PATHS
                )

                for path in paths:
                    room = min(
                        graph[u][v]["capacity"]
                        - graph[u][v]["traffic"]
                        for u, v in edges(path)
                    )

                    amount = min(
                        remaining,
                        max(0.0, room)
                    )

                    if amount > EPS:
                        for u, v in edges(path):
                            graph[u][v]["traffic"] += amount

                        assignments.setdefault(
                            (source, destination), []
                        ).append(
                            (tuple(path), amount)
                        )

                        total_routed += amount
                        remaining -= amount

                    if remaining <= EPS:
                        break

            except nx.NetworkXNoPath:
                continue

    return total_routed, assignments


def alternative_paths(
    graph, source, destination, blocked_link
):
    # Find alternative paths that avoid a congested link
    search = graph.copy()

    if search.has_edge(*blocked_link):
        search.remove_edge(*blocked_link)

    try:
        yield from islice(
            nx.shortest_simple_paths(
                search, source, destination
            ),
            ALTERNATIVE_PATHS
        )

    except nx.NetworkXNoPath:
        return


def feasible_amount(
    graph, old_path, new_path, amount, target_amount
):
    # Check available capacity on newly used links
    # Shared links do not require additional capacity
    additions = (
        set(edges(new_path))
        - set(edges(old_path))
    )

    if not additions:
        return 0.0

    spare = min(
        graph[u][v]["capacity"]
        - graph[u][v]["traffic"]
        for u, v in additions
    )

    return max(
        0.0,
        min(amount, target_amount, spare)
    )


def move_score_reduction(
    graph, old_path, new_path, amount
):
    # Calculate whether moving traffic reduces congestion
    old_only = (
        set(edges(old_path))
        - set(edges(new_path))
    )

    new_only = (
        set(edges(new_path))
        - set(edges(old_path))
    )

    reduction = 0.0

    for link in old_only | new_only:
        data = graph[link[0]][link[1]]

        before = utilization(graph, link)

        change = (
            -amount if link in old_only
            else amount
        )

        after = (
            before
            + 100.0 * change / data["capacity"]
        )

        # Reject changes that violate capacity
        if after < -EPS or after > 100.0 + EPS:
            return None

        reduction += (
            max(
                0.0,
                before - CONGESTION_THRESHOLD
            ) ** 2
            -
            max(
                0.0,
                after - CONGESTION_THRESHOLD
            ) ** 2
        )

    return reduction


def apply_move(
    graph, assignments,
    source, destination,
    old_path, new_path, amount
):
    # Remove moved traffic from old links
    for u, v in (
        set(edges(old_path))
        - set(edges(new_path))
    ):
        graph[u][v]["traffic"] -= amount

    # Add moved traffic to new links
    for u, v in (
        set(edges(new_path))
        - set(edges(old_path))
    ):
        graph[u][v]["traffic"] += amount

    # Update saved route assignments
    paths = assignments[(source, destination)]

    for index, (path, existing) in enumerate(paths):

        if path == old_path and existing + EPS >= amount:
            remaining = existing - amount

            if remaining > EPS:
                paths[index] = (path, remaining)
            else:
                paths.pop(index)

            break

    else:
        raise ValueError(
            "Original routing assignment was not found"
        )

    # Save the new route assignment
    new_path = tuple(new_path)

    for index, (path, existing) in enumerate(paths):
        if path == new_path:
            paths[index] = (
                path,
                existing + amount
            )
            break

    else:
        paths.append((new_path, amount))


def improve_routes(graph, assignments, eligible_links):
    # Evaluate persistently congested links for rerouting
    accepted_batches = 0
    accepted_path_moves = 0
    feasible_candidates = 0
    move_details = []

    # Evaluate the most congested links first
    ordered_links = sorted(
        eligible_links,
        key=lambda link: -utilization(graph, link)
    )

    for target in ordered_links:

        before_target = utilization(graph, target)

        if before_target < CONGESTION_THRESHOLD:
            continue

        before_score = congestion_score(graph)
        before_max = max_utilization(graph)

        # Test changes on a copy before accepting them
        trial = graph.copy()
        trial_assignments = deepcopy(assignments)

        staged_moves = []

        target_amount = (
            trial[target[0]][target[1]]["capacity"]
            * MINIMUM_IMPROVEMENT / 100.0
        )

        for _ in range(MAX_MOVES_PER_LINK):

            improvement = (
                before_target - utilization(trial, target)
            )

            # Stop when target link improves by 10 points
            if improvement >= MINIMUM_IMPROVEMENT - EPS:
                break

            still_needed = target_amount - (
                graph[target[0]][target[1]]["traffic"]
                - trial[target[0]][target[1]]["traffic"]
            )

            best = None
            best_reduction = EPS

            # Search traffic assignments using the target link
            for (source, destination), paths in trial_assignments.items():

                for old_path, assigned in list(paths):

                    if target not in edges(old_path):
                        continue

                    for new_path in alternative_paths(
                        trial,
                        source,
                        destination,
                        target
                    ):

                        movable = feasible_amount(
                            trial,
                            old_path,
                            new_path,
                            assigned,
                            still_needed
                        )

                        if movable <= EPS:
                            continue

                        score_reduction = move_score_reduction(
                            trial,
                            old_path,
                            new_path,
                            movable
                        )

                        if score_reduction is None:
                            continue

                        feasible_candidates += 1

                        # Choose the move with the best congestion reduction.
                        if score_reduction > best_reduction:
                            best_reduction = score_reduction

                            best = (
                                source,
                                destination,
                                old_path,
                                tuple(new_path),
                                movable
                            )

            if best is None:
                break

            source, destination, old_path, new_path, movable = best

            apply_move(
                trial,
                trial_assignments,
                source,
                destination,
                old_path,
                new_path,
                movable
            )

            staged_moves.append(best)

        # Evaluate the proposed group of routing changes
        target_improvement = (
            before_target - utilization(trial, target)
        )

        after_score = congestion_score(trial)
        after_max = max_utilization(trial)

        # Accept only if the target link improves by at least
        # 10 percentage points and the network congestion decreases
        if (
            target_improvement >= MINIMUM_IMPROVEMENT - EPS
            and after_score < before_score - EPS
            and after_max <= before_max + EPS
        ):

            # Apply the approved routing changes
            for u, v in graph.edges():
                graph[u][v]["traffic"] = trial[u][v]["traffic"]

            assignments.clear()
            assignments.update(trial_assignments)

            accepted_batches += 1
            accepted_path_moves += len(staged_moves)

            # Save the accepted routing changes
            for source, destination, old_path, new_path, amount in staged_moves:

                move_details.append({
                    "target_link": (
                        f"{target[0]}->{target[1]}"
                    ),
                    "source": source,
                    "destination": destination,
                    "old_path": "-".join(
                        map(str, old_path)
                    ),
                    "new_path": "-".join(
                        map(str, new_path)
                    ),
                    "traffic_moved": round(amount, 6)
                })

    return (
        accepted_batches,
        accepted_path_moves,
        feasible_candidates,
        move_details
    )


def validate_routing(
    graph, assignments, matrix, expected_routed
):
    # Recalculate link loads from saved assignments
    recomputed = {
        link: 0.0
        for link in graph.edges()
    }

    actual_total = 0.0

    for (source, destination), paths in assignments.items():

        od_total = 0.0

        for path, amount in paths:

            if (
                amount <= EPS
                or path[0] != source
                or path[-1] != destination
            ):
                raise ValueError(
                    "Invalid routing assignment"
                )

            for link in edges(path):
                recomputed[link] += amount

            od_total += amount
            actual_total += amount

        if od_total > matrix[source, destination] + 1e-4:
            raise ValueError(
                "Assigned more traffic than requested"
            )

    if abs(actual_total - expected_routed) > 1e-4:
        raise ValueError(
            "Total allocated traffic changed during rerouting"
        )

    # Confirm that every link respects capacity
    for link, value in recomputed.items():
        data = graph[link[0]][link[1]]

        if (
            value < -EPS
            or value > data["capacity"] + 1e-4
        ):
            raise ValueError(
                f"Capacity exceeded on link {link}"
            )

        if abs(value - data["traffic"]) > 1e-4:
            raise ValueError(
                f"Assignment/link load mismatch on {link}"
            )


def save_results(rows, moves):
    # Create results folder
    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save scenario results
    results_file = RESULTS_DIR / "car_te_b4_results.csv"

    with open(results_file, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0])
        )

        writer.writeheader()
        writer.writerows(rows)

    # Save actual accepted rerouting changes
    moves_file = RESULTS_DIR / "accepted_reroutes.csv"

    with open(moves_file, "w", newline="") as file:

        fields = [
            "scenario",
            "target_link",
            "source",
            "destination",
            "old_path",
            "new_path",
            "traffic_moved"
        ]

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(moves)

    scenarios = [
        row["scenario"]
        for row in rows
    ]

    # Graph 1: Maximum network utilization
    plt.figure(figsize=(9, 5))

    plt.plot(
        scenarios,
        [r["baseline_max_utilization"] for r in rows],
        "o-",
        label="Baseline"
    )

    plt.plot(
        scenarios,
        [r["car_te_max_utilization"] for r in rows],
        "s-",
        label="CAR-TE"
    )

    plt.xlabel("Scenario")
    plt.ylabel("Maximum link utilization (%)")
    plt.title("B4 Maximum Link Utilization")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(
        RESULTS_DIR / "maximum_utilization.png",
        dpi=150
    )

    plt.close()

    # Graph 2: Overall congestion score
    plt.figure(figsize=(9, 5))

    plt.plot(
        scenarios,
        [r["baseline_congestion_score"] for r in rows],
        "o-",
        label="Baseline"
    )

    plt.plot(
        scenarios,
        [r["car_te_congestion_score"] for r in rows],
        "s-",
        label="CAR-TE"
    )

    plt.xlabel("Scenario")
    plt.ylabel("Sum of squared utilization above 90%")
    plt.title("B4 Network Congestion Score (Lower is Better)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(
        RESULTS_DIR / "congestion_score.png",
        dpi=150
    )

    plt.close()

    # Graph 3: Traffic allocation percentage
    plt.figure(figsize=(9, 5))

    plt.plot(
        scenarios,
        [r["allocation_percent"] for r in rows],
        "o-"
    )

    plt.xlabel("Scenario")
    plt.ylabel("Allocated demand (%)")
    plt.title("B4 Traffic Allocation")
    plt.ylim(0, 105)
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(
        RESULTS_DIR / "traffic_allocation.png",
        dpi=150
    )

    plt.close()

    return results_file, moves_file


def main():
    print("--- CAR-TE B4 Congestion-Aware Rerouting ---")

    print(
        "Minimum improvement: 10 percentage points "
        "on a congested link"
    )

    print(
        "Safety: capacity respected, "
        "maximum utilization not increased"
    )

    print(
        "Acceptance: total squared congestion "
        "above 90% must decrease"
    )

    print(
        "Scenarios rerouted independently; "
        "only congestion streaks are shared"
    )

    streak = {}
    rows = []
    move_log = []

    # Evaluate all eight B4 scenarios
    for scenario in SCENARIOS:

        graph = load_network()
        matrix = load_traffic_matrix(scenario)

        routed, assignments = route_traffic(
            graph, matrix
        )

        demand = float(np.sum(matrix))

        baseline_max = max_utilization(graph)
        baseline_score = congestion_score(graph)
        baseline_congested = congested_links(graph)

        # Check congestion persistence
        for link in graph.edges():

            if link in baseline_congested:
                streak[link] = streak.get(link, 0) + 1
            else:
                streak[link] = 0

        eligible = {
            link
            for link, count in streak.items()
            if count >= 2
        }

        # Evaluate and perform qualifying reroutes
        batches, path_moves, feasible, details = improve_routes(
            graph,
            assignments,
            eligible
        )

        # Validate the results
        validate_routing(
            graph,
            assignments,
            matrix,
            routed
        )

        for detail in details:
            move_log.append({
                "scenario": scenario,
                **detail
            })

        after_max = max_utilization(graph)
        after_score = congestion_score(graph)

        row = {
            "scenario": scenario,
            "demand": round(demand, 4),
            "routed": round(routed, 4),
            "allocation_percent": (
                round(100 * routed / demand, 4)
                if demand else 100.0
            ),
            "baseline_max_utilization": round(
                baseline_max, 4
            ),
            "car_te_max_utilization": round(
                after_max, 4
            ),
            "baseline_congestion_score": round(
                baseline_score, 4
            ),
            "car_te_congestion_score": round(
                after_score, 4
            ),
            "congested_links_before": len(
                baseline_congested
            ),
            "congested_links_after": len(
                congested_links(graph)
            ),
            "persistent_links": len(eligible),
            "feasible_candidate_moves_checked": feasible,
            "accepted_link_batches": batches,
            "accepted_path_moves": path_moves,
            "valid": True
        }

        rows.append(row)

        print(
            f"Scenario {scenario}: "
            f"allocated {row['allocation_percent']:.2f}%, "
            f"score {baseline_score:.2f} -> {after_score:.2f}, "
            f"max {baseline_max:.2f}% -> {after_max:.2f}%, "
            f"persistent {len(eligible)}, "
            f"accepted batches {batches}, "
            f"path moves {path_moves}"
        )

    # Save all results and graphs
    results_file, moves_file = save_results(
        rows, move_log
    )

    print("\n--- Final Summary ---")

    print("Scenarios:", len(rows))

    print(
        "Accepted link batches:",
        sum(
            r["accepted_link_batches"]
            for r in rows
        )
    )

    print(
        "Accepted path moves:",
        sum(
            r["accepted_path_moves"]
            for r in rows
        )
    )

    print(
        "All allocations validated:",
        all(r["valid"] for r in rows)
    )

    print("Results:", results_file)
    print("Reroute details:", moves_file)

    print(
        "Graphs: maximum_utilization.png, "
        "congestion_score.png, traffic_allocation.png"
    )

    print(
        "NOTE: Baseline = greedy shortest paths; "
        "NOT the Teal algorithm."
    )

    print(
        "No claim of reduced control-plane churn "
        "across scenarios: routes reset each scenario."
    )


if __name__ == "__main__":
    main()
