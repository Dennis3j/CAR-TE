import networkx as nx

# CAR-TE: Simple WAN traffic engineering prototype
# This version tests routing decisions using the same traffic conditions.

CONNECTIONS = [
    ("A", "B", 100),
    ("A", "C", 80),
    ("B", "C", 60),
    ("B", "D", 100),
    ("C", "D", 80),
    ("C", "E", 100),
    ("D", "E", 100),
]

# These values are starting points for our research, not final settings.
CONGESTION_THRESHOLD = 90
SEVERE_CONGESTION_THRESHOLD = 120
MINIMUM_IMPROVEMENT = 10  # Percentage points
TRAFFIC_TO_MOVE = 30       # Mbps

# A-to-E traffic changes over five simulated time steps.
TRAFFIC_OVER_TIME = [40, 60, 90, 50, 95]
OTHER_DEMANDS = [("A", "D", 70), ("B", "E", 50)]
OLD_PATH = ["A", "C", "E"]


def create_network():
    # Create five routers and add the capacity for each connection.
    graph = nx.Graph()
    for source, destination, capacity in CONNECTIONS:
        graph.add_edge(source, destination, capacity=capacity, traffic=0)
    return graph


def add_traffic(graph, path, amount):
    # Add or remove traffic along a selected route.
    for source, destination in zip(path, path[1:]):
        graph[source][destination]["traffic"] += amount



def build_traffic_snapshot(a_to_e_demand, reroute_path=None):
    # Build the network using the route selected in the previous step.
    graph = create_network()

    # Keep 30 Mbps on the alternate route if one was selected.
    rerouted_traffic = 0

    if reroute_path is not None:
        rerouted_traffic = min(TRAFFIC_TO_MOVE, a_to_e_demand)

        add_traffic(graph, reroute_path, rerouted_traffic)

    # Send the remaining traffic through the original route.
    add_traffic(graph, OLD_PATH, a_to_e_demand - rerouted_traffic)

    # Add the other network traffic.
    for source, destination, demand in OTHER_DEMANDS:
        path = nx.shortest_path(graph, source, destination)
        add_traffic(graph, path, demand)

    return graph

def max_utilization(graph):
    # Find the busiest link in the network, as a percentage.
    return max(
        data["traffic"] / data["capacity"] * 100
        for _, _, data in graph.edges(data=True)
    )


def print_utilization(graph):
    # Display the traffic and utilization for every connection.
    for source, destination, data in graph.edges(data=True):
        utilization = data["traffic"] / data["capacity"] * 100
        print(
            f"{source} -> {destination}: "
            f"{data['traffic']}/{data['capacity']} Mbps ({utilization:.1f}%)"
        )
        if utilization > 100:
            print("  WARNING: Assigned traffic is over link capacity!")



def find_best_reroute(graph, demand, current_path=None, amount=TRAFFIC_TO_MOVE):
    # Find the best route without counting traffic twice.
    if amount <= 0 or amount > demand:
        return None, None, 0.0

    original_max = max_utilization(graph)
    best_path = None
    best_graph = None
    best_improvement = 0.0

    # Check where the 30 Mbps is currently going.
    existing_path = current_path if current_path is not None else OLD_PATH

    for path in nx.all_simple_paths(graph, source="A", target="E"):
        if path == existing_path:
            continue

        trial = graph.copy()

        # Remove traffic from its current route before testing another one.
        add_traffic(trial, existing_path, -amount)
        add_traffic(trial, path, amount)

        # Skip routes that would overload their connections.
        if any(
            trial[u][v]["traffic"] > trial[u][v]["capacity"]
            for u, v in zip(path, path[1:])
        ):
            continue

        improvement = original_max - max_utilization(trial)

        if improvement > best_improvement:
            best_path = path
            best_graph = trial
            best_improvement = improvement

    return best_path, best_graph, best_improvement


def main():
    print("--- CAR-TE WAN Simulation ---")
    print("Routers: A, B, C, D, E")
    print(f"Connections: {len(CONNECTIONS)}")

    # Track the original C-E link load for our basic congestion rule.
    previous_utilization = None
    last_snapshot = None
    last_result = None
    
    # Count actual changes to the selected traffic route.
    route_change_count = 0

    # Keep track of the route selected in the previous time step.
    current_reroute_path = None

    print("\n--- Traffic and CAR-TE Decisions Over Time ---")
    for time_step, demand in enumerate(TRAFFIC_OVER_TIME, start=1):
        
        # Use the route selected during the previous time step.
        snapshot = build_traffic_snapshot(demand, current_reroute_path)
        c_e = snapshot["C"]["E"]
        utilization = c_e["traffic"] / c_e["capacity"] * 100

        persistent = (
            previous_utilization is not None
            and previous_utilization >= CONGESTION_THRESHOLD
            and utilization >= CONGESTION_THRESHOLD
        )
        severe = utilization >= SEVERE_CONGESTION_THRESHOLD
        
        # Check alternative routes based on the route we're currently using.
        best_path, trial, improvement = find_best_reroute(
            snapshot, demand, current_reroute_path
        )
        should_reroute = (
            (persistent or severe)
            and best_path is not None
            and improvement >= MINIMUM_IMPROVEMENT
        )

        decision = "Reroute" if should_reroute else "Keep current route"
        print(
            f"Time {time_step}: A-E demand {demand} Mbps | "
            f"C-E {utilization:.1f}% | "
            f"Max {max_utilization(snapshot):.1f}% | {decision}"
        )

        
        if should_reroute:            
            route_change_count += 1

            # Save the new route so we can use it in the next time step.
            current_reroute_path = best_path

            print(
                f"  Move {TRAFFIC_TO_MOVE} Mbps via {' -> '.join(best_path)} "
                f"(expected improvement: {improvement:.1f} percentage points)"
            )

        previous_utilization = utilization
        last_snapshot = snapshot
        last_result = (should_reroute, best_path, trial, improvement)


    print(f"\nTotal CAR-TE rerouting recommendations: {route_change_count}")


    # Show the before-and-after comparison for the final time step.
    should_reroute, best_path, trial, improvement = last_result
    final_network = trial if should_reroute else last_snapshot


    print("\n--- Final Network Results ---")

    if should_reroute:
        print("CAR-TE Decision: Rerouting applied.")
        print("Selected route:", " -> ".join(best_path))
    else:
        print("CAR-TE Decision: Keeping current routes.")

    print(f"\nMaximum utilization before: {max_utilization(last_snapshot):.1f}%")
    print(f"Maximum utilization after: {max_utilization(final_network):.1f}%")
    print(f"Improvement: {improvement if should_reroute else 0:.1f} percentage points")

    print("\nFinal Network Link Utilization:")
    print_utilization(final_network)


if __name__ == "__main__":
    main()
