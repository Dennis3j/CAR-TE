
"""Generate final CS 6730 B4 experiment figures and summary.

Reads existing CSVs only; never modifies CAR-TE or Teal code/results.
"""

import csv
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
TEAL = ROOT / "teal" / "run"

ORIGINAL = ROOT / "CAR_TE_RESULTS" / "car_te_b4_results.csv"
CONTROLLED = ROOT / "CAR_TE_CONTROLLED_RESULTS" / "car_te_b4_results.csv"

OUT = ROOT / "FINAL_RESEARCH_RESULTS"

SEEDS = (1, 2, 3)
SCENARIOS = list(range(28, 36))


def read_csv(path):
    if not path.is_file():
        raise FileNotFoundError(f"Missing required file: {path}")

    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def rows_by_scenario(path, key):
    rows = read_csv(path)

    result = {
        int(r[key]): r
        for r in rows
    }

    if len(rows) != 8 or sorted(result) != SCENARIOS:
        raise ValueError(
            f"Expected scenarios 28-35 exactly once in {path}"
        )

    return result


def pct(routed, demand):
    return (
        100.0 * routed / demand
        if demand else 100.0
    )


def save_plot(filename, title, ylabel, lines, ylim=None):
    plt.figure(figsize=(10, 5.5))

    for name, values in lines:
        plt.plot(
            SCENARIOS,
            values,
            marker="o",
            linewidth=2,
            label=name
        )

    plt.xlabel("B4 traffic scenario")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.xticks(SCENARIOS)

    if ylim is not None:
        plt.ylim(*ylim)

    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        OUT / filename,
        dpi=180
    )

    plt.close()


def main():
    original = rows_by_scenario(
        ORIGINAL, "scenario"
    )

    controlled = rows_by_scenario(
        CONTROLLED, "scenario"
    )

    # Load Teal's saved experiments
    runs = {}

    for epochs in (10, 50):
        for seed in SEEDS:

            path = (
                TEAL /
                f"teal-total_flow-{epochs}epochs-seed-{seed}.csv"
            )

            runs[(epochs, seed)] = rows_by_scenario(
                path,
                "traffic_seed"
            )

    OUT.mkdir(exist_ok=True)

    comparison = []

    # Compare the same B4 scenario in each experiment
    for scenario in SCENARIOS:

        car = controlled[scenario]
        original_row = original[scenario]

        demand = float(car["demand"])

        if abs(
            float(original_row["demand"]) - demand
        ) > 0.05:
            raise ValueError(
                f"CAR-TE demand mismatch in scenario {scenario}"
            )

        def teal_values(epochs):
            values = []

            for seed in SEEDS:
                item = runs[(epochs, seed)][scenario]

                if abs(
                    float(item["total_demand"]) - demand
                ) > 0.05:
                    raise ValueError(
                        f"Teal demand mismatch at scenario "
                        f"{scenario}, seed {seed}"
                    )

                values.append(
                    pct(
                        float(item["obj_val"]),
                        float(item["total_demand"])
                    )
                )

            return values

        ten = teal_values(10)
        fifty = teal_values(50)

        comparison.append({
            "scenario": scenario,
            "demand": round(demand, 4),

            "car_te_controlled_alloc_pct": round(
                float(car["allocation_percent"]), 4
            ),

            "teal_10epoch_mean_alloc_pct": round(
                statistics.mean(ten), 4
            ),

            "teal_10epoch_sd_pp": round(
                statistics.stdev(ten), 4
            ),

            "teal_50epoch_mean_alloc_pct": round(
                statistics.mean(fifty), 4
            ),

            "teal_50epoch_sd_pp": round(
                statistics.stdev(fifty), 4
            ),

            "original_carte_congestion_before":
                original_row["baseline_congestion_score"],

            "original_carte_congestion_after":
                original_row["car_te_congestion_score"],

            "controlled_carte_congestion_before":
                car["baseline_congestion_score"],

            "controlled_carte_congestion_after":
                car["car_te_congestion_score"],
        })

    # Save the combined scenario comparison
    comparison_file = OUT / "scenario_comparison.csv"

    with comparison_file.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(comparison[0])
        )

        writer.writeheader()
        writer.writerows(comparison)

    # Graph 1: CAR-TE vs. Teal traffic allocation
    save_plot(
        "01_traffic_allocation.png",

        "B4 traffic allocation: shared candidate paths",

        "Traffic demand allocated (%)",

        [
            (
                "CAR-TE (controlled)",
                [
                    r["car_te_controlled_alloc_pct"]
                    for r in comparison
                ]
            ),

            (
                "Teal (10 epochs, 3-seed mean)",
                [
                    r["teal_10epoch_mean_alloc_pct"]
                    for r in comparison
                ]
            ),

            (
                "Teal (50 epochs, 3-seed mean)",
                [
                    r["teal_50epoch_mean_alloc_pct"]
                    for r in comparison
                ]
            ),
        ],

        (80, 101)
    )

    # Graph 2: Original CAR-TE congestion reduction
    save_plot(
        "02_original_carte_congestion.png",

        "Original CAR-TE: congestion reduction against greedy baseline",

        "Squared utilization above 90% (lower is better)",

        [
            (
                "Greedy baseline",
                [
                    float(
                        original[s]["baseline_congestion_score"]
                    )
                    for s in SCENARIOS
                ]
            ),

            (
                "CAR-TE after rerouting",
                [
                    float(
                        original[s]["car_te_congestion_score"]
                    )
                    for s in SCENARIOS
                ]
            ),
        ]
    )

    # Graph 3: Controlled CAR-TE congestion reduction
    save_plot(
        "03_controlled_carte_congestion.png",

        "Controlled CAR-TE: congestion reduction on Teal path sets",

        "Squared utilization above 90% (lower is better)",

        [
            (
                "Greedy baseline on Teal paths",
                [
                    float(
                        controlled[s]["baseline_congestion_score"]
                    )
                    for s in SCENARIOS
                ]
            ),

            (
                "CAR-TE after rerouting",
                [
                    float(
                        controlled[s]["car_te_congestion_score"]
                    )
                    for s in SCENARIOS
                ]
            ),
        ]
    )

    # Calculate Teal's overall allocation for every seed
    seed_lines = []

    for epochs in (10, 50):
        for seed in SEEDS:

            group = runs[(epochs, seed)]

            total_demand = sum(
                float(group[s]["total_demand"])
                for s in SCENARIOS
            )

            total_routed = sum(
                float(group[s]["obj_val"])
                for s in SCENARIOS
            )

            seed_lines.append({
                "epochs": epochs,
                "seed": seed,
                "allocation_pct": pct(
                    total_routed,
                    total_demand
                )
            })

    # Save Teal seed comparisons
    with (
        OUT / "teal_seed_results.csv"
    ).open("w", newline="") as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(seed_lines[0])
        )

        writer.writeheader()
        writer.writerows(seed_lines)

    # Calculate demand-weighted CAR-TE allocation
    demand = sum(
        float(controlled[s]["demand"])
        for s in SCENARIOS
    )

    car_routed = sum(
        float(controlled[s]["routed"])
        for s in SCENARIOS
    )

    car_pct = pct(car_routed, demand)

    mean10 = statistics.mean(
        r["allocation_pct"]
        for r in seed_lines
        if r["epochs"] == 10
    )

    mean50 = statistics.mean(
        r["allocation_pct"]
        for r in seed_lines
        if r["epochs"] == 50
    )

    # Calculate overall congestion improvements
    def congestion_change(rows):
        before = sum(
            float(
                rows[s]["baseline_congestion_score"]
            )
            for s in SCENARIOS
        )

        after = sum(
            float(
                rows[s]["car_te_congestion_score"]
            )
            for s in SCENARIOS
        )

        return (
            before,
            after,
            pct(before - after, before)
        )

    ob, oa, op = congestion_change(original)
    cb, ca, cp = congestion_change(controlled)

    # Create final research summary
    notes = (
        "CS 6730 | Google B4 scenarios 28-35\n"
        "===================================\n"

        f"Controlled CAR-TE demand-weighted allocation: "
        f"{car_pct:.2f}%\n"

        f"Teal 10 epochs / 5 ADMM, 3-seed mean: "
        f"{mean10:.2f}%\n"

        f"Teal 50 epochs / 5 ADMM, 3-seed mean: "
        f"{mean50:.2f}%\n"

        f"Original CAR-TE congestion: "
        f"{ob:.2f} -> {oa:.2f} "
        f"({op:.2f}% reduction)\n"

        f"Controlled CAR-TE congestion: "
        f"{cb:.2f} -> {ca:.2f} "
        f"({cp:.2f}% reduction)\n"

        "Original CAR-TE rerouting: "
        "13 accepted batches, 15 path moves "
        "(previous validated run).\n"

        "Controlled CAR-TE rerouting: "
        "1 accepted batch, 1 path move "
        "(previous validated run).\n\n"

        "LIMITATIONS\n"

        "- CAR-TE and Teal share candidate path sets, "
        "but differ in allocation methods.\n"

        "- CAR-TE's congestion score is compared to "
        "its own greedy baseline, NOT Teal.\n"

        "- Rerouting does not increase CAR-TE's "
        "already allocated traffic.\n"

        "- Teal statistics use only 3 random seeds; "
        "convergence is not established.\n"

        "- Teal's runtime does not include training; "
        "no direct runtime claim is made.\n"

        "- Each CAR-TE scenario is independently "
        "initialized; no control-plane churn claim.\n"
    )

    (OUT / "research_summary.txt").write_text(notes)

    print(notes)

    print("Saved all analysis files to:", OUT)

    print(
        "Files: scenario_comparison.csv, "
        "teal_seed_results.csv, research_summary.txt"
    )

    print(
        "Graphs: 01_traffic_allocation.png, "
        "02_original_carte_congestion.png, "
        "03_controlled_carte_congestion.png"
    )


if __name__ == "__main__":
    main()