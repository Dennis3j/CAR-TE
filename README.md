# CAR-TE: Congestion-Aware Rerouting for Traffic Engineering in Wide Area Networks

## Author

**Dennis Ramirez**  
University of Missouri – St. Louis (UMSL)  
CMPSCI 6730 – Advances and Trends in Computer Networks  
Fall 2026

## Project Overview

CAR-TE (Congestion-Aware Rerouting for Traffic Engineering) is an original research project focused on reducing congestion in Wide Area Networks (WANs).

The main idea behind this project is that certain network links can become heavily utilized while alternative routes still have available capacity. CAR-TE identifies repeated congestion, searches for alternative routes, and evaluates whether moving existing traffic can improve the overall network.

Unlike learning-based traffic engineering approaches, CAR-TE uses a rule-based algorithm and does not require neural network training.

This project was inspired by previous research on WAN traffic engineering, particularly Teal, HARP, and Hattrick.

## Research Objective

The main objective is to determine whether selective, congestion-aware rerouting can reduce network congestion while preserving allocated traffic and respecting network link capacities.

The research also investigates how restricting available candidate paths affects rerouting performance and compares traffic demand allocation with Teal.

## System Architecture

```mermaid
flowchart TD
    A[B4 Network Topology] --> C[Network Graph]
    B[Traffic Demand Matrices] --> C
    C --> D[Initial Greedy Traffic Allocation]
    D --> E[Link Utilization Calculation]
    E --> F[Repeated Congestion Detection]
    F --> G[Alternative Path Search]
    G --> H[Congestion Score and Capacity Checks]
    H --> I{Acceptance Rules Satisfied?}
    I -->|Yes| J[Accept Rerouting]
    I -->|No| K[Preserve Existing Routing]
    J --> L[Validate Results]
    K --> L
    L --> M[CSV Results and Graphs]
```

## How CAR-TE Works

1. Load the Google B4 network topology and traffic demand matrix.
2. Represent the network as a directed graph using NetworkX.
3. Allocate traffic using an initial greedy routing algorithm.
4. Calculate utilization for every directed link.
5. Identify links with at least 90% utilization in two consecutive scenario numbers.
6. Search for alternative paths that avoid the targeted congested link.
7. Evaluate proposed rerouting changes on a copy of the network.
8. Accept changes only when all acceptance conditions are satisfied.
9. Validate link capacities, allocated traffic, and routing consistency.
10. Record the experimental results and generate graphs.

### Acceptance Conditions

A proposed rerouting batch is accepted only when:

- The targeted link improves by at least 10 percentage points.
- The overall network congestion score decreases.
- Maximum network link utilization does not increase.
- No link exceeds its capacity.
- The total amount of allocated traffic is preserved.

## Mathematical Functions

### Link Utilization

$$
U_e = \frac{L_e}{K_e} \times 100
$$

Where:

- U_e is the utilization percentage of link e.
- L_e is the current traffic load.
- K_e is the maximum link capacity.

### Congestion Score

$$
C(G) = \sum_{e \in E} [\max(0,U_e-90)]^2
$$

The congestion score measures utilization above the 90% threshold across all directed links. Squaring the excess utilization gives heavily congested links a larger penalty.

For example, a link with 98% utilization contributes:

$$
(98-90)^2 = 64
$$

If rerouting reduces utilization to 83%, the score becomes:

$$
[\max(0,83-90)]^2 = 0
$$

The link still carries traffic, but it no longer contributes to the congestion score.

### Congestion Reduction

$$
R = \frac{C_{before}-C_{after}}{C_{before}} \times 100
$$

### Traffic Demand Allocation

$$
A = \frac{D_{allocated}}{D_{requested}} \times 100
$$

Overall traffic allocation is calculated using the total allocated and requested demand across the eight test scenarios.

## Development Environment

The research experiments were conducted using Ubuntu through Windows Subsystem for Linux (WSL).

### Required Software

- Git
- Python 3.8.20 for the original experiment environment
- pip
- Conda or Miniconda for reproducing the Teal environment
- Ubuntu/Linux or WSL recommended

Visual Studio Code was used for development but is not required to execute the project.

### Core Python Dependencies

| Library | Version |
|---|---|
| NetworkX | 2.5.1 |
| NumPy | 1.24.4 |
| Matplotlib | 3.7.5 |
| SciPy | 1.10.1 |

Teal requires additional machine learning dependencies, including PyTorch, torch-scatter, and torch-sparse.

The complete package snapshot from the research environment is included in requirements-experiment.txt for reference.

## Installation

### Step 1: Clone this repository

Clone this repository using the URL displayed on GitHub, then open a terminal inside the cloned project directory.

### Step 2: Create the Python environment

Using Conda:

```bash
conda create -n carte python=3.8.20 -y
conda activate carte
python -m pip install -r requirements.txt
```

### Step 3: Verify the installation

```bash
python -c "import networkx, numpy, matplotlib, scipy; print('Dependencies installed successfully')"
```

### Step 4: Obtain the Teal benchmark

The CAR-TE experiments use the publicly available Google B4 benchmark distributed through the Teal research repository.

From the CAR-TE project root:

```bash
git clone https://github.com/harvard-cns/teal.git teal
git -C teal checkout 8076c9924bbfd37542b22717c20911c0d4419d00
```

The commit above identifies the upstream Teal revision used as the starting point for the experiments.

Follow Teal's installation and dataset preparation instructions:

https://github.com/harvard-cns/teal

The expected benchmark inputs include:

- Google B4 topology: B4.json
- B4 traffic matrices for scenarios 28 through 35
- Teal's cached edge-disjoint, minimum-hop candidate paths

The Teal folder must be located directly inside the CAR-TE project directory.

The original local Teal checkout contained modifications. Therefore, the upstream commit alone does not establish exact reproducibility. Local configuration differences must also be accounted for.

## Running CAR-TE

Run the following commands from the main CAR-TE project directory after preparing the required benchmark inputs.

### Experiment 1: Small Network Demonstration

```bash
python network_simulation.py
```

This demonstrates network representation, traffic allocation, link utilization, congestion detection, and alternative routing using a smaller network.

### Experiment 2: Original CAR-TE

```bash
python car_te_b4.py
```

This experiment uses the Google B4 benchmark with CAR-TE's original candidate-path selection.

Results are written to:

```text
CAR_TE_RESULTS/
```

### Experiment 3: Controlled CAR-TE

```bash
python car_te_controlled.py
```

This experiment restricts CAR-TE to the candidate paths saved by Teal.

The controlled script also references the Teal comparison CSV:

```text
teal/run/teal-total_flow-all.csv
```

Prepare this file through the Teal experiment workflow before running the comparison.

Results are written to:

```text
CAR_TE_CONTROLLED_RESULTS/
```

## Teal Comparison

Teal was evaluated using:

- Google B4 topology
- Traffic scenarios 28 through 35
- Total flow objective
- 10 and 50 training epochs
- Five ADMM steps
- Three random seeds per training configuration

The original research environment used:

- Python 3.8.20
- PyTorch 1.10.1+cpu
- torch-scatter 2.0.9
- torch-sparse 0.6.13

Install Teal's additional dependencies according to its documentation before running the following experiments.

From the project root:

```bash
cd teal/run
```

With the configured Teal environment activated:

```bash
for epochs in 10 50; do
    for seed in 1 2 3; do

        if [ -f teal-total_flow-all.csv ]; then
            mv teal-total_flow-all.csv \
                "teal-total_flow-backup-$(date +%s)-${epochs}-${seed}.csv"
        fi

        SEED="$seed" PYTHONPATH=.. python -c '
import os
import random
import runpy
import numpy as np
import torch

seed = int(os.environ["SEED"])
random.seed(seed)
np.random.seed(seed)
torch.manual_seed(seed)

runpy.run_path("teal.py", run_name="__main__")
' --obj total_flow --topo B4.json --epochs "$epochs" --admm-steps 5

        if [ $? -ne 0 ]; then
            echo "Teal experiment failed"
            break 2
        fi

        if [ ! -f teal-total_flow-all.csv ]; then
            echo "Expected output file was not generated"
            break 2
        fi

        if [ "$(wc -l < teal-total_flow-all.csv)" -ne 9 ]; then
            echo "Unexpected number of test results"
            break 2
        fi

        cp teal-total_flow-all.csv \
            "teal-total_flow-${epochs}epochs-seed-${seed}.csv"

    done
done
```

Verify that each seeded result contains eight test scenarios and corresponds to scenarios 28 through 35.

Return to the main CAR-TE directory:

```bash
cd ../..
```

The Teal environment, benchmark files, and local experiment configuration must be prepared before running this workflow.

## Generate Final Research Results

After the original CAR-TE, controlled CAR-TE, and Teal experiments have completed, run:

```bash
python final_research_analysis.py
```

This script combines the experimental results and generates the final comparison graphs and summary files.

Output directory:

```text
FINAL_RESEARCH_RESULTS/
```

View the research summary:

```bash
cat FINAL_RESEARCH_RESULTS/research_summary.txt
```

## Experimental Configuration

| Property | Configuration |
|---|---|
| Network benchmark | Google B4 |
| Network nodes | 12 |
| Directed links | 38 |
| Traffic scenarios | 28–35 |
| Number of scenarios | 8 |
| Congestion threshold | 90% |
| Repeated congestion | Two consecutive scenario numbers |
| Minimum targeted improvement | 10 percentage points |
| Original initial paths | Up to 4 shortest simple paths |
| Original alternative paths | Up to 8 |
| Controlled candidate paths | 310 cached Teal paths |
| Source-destination pairs | 132 |

## Experimental Results

### Original and Controlled CAR-TE

| Measurement | Original CAR-TE | Controlled CAR-TE |
|---|---:|---:|
| Initial congestion score | 2697.83 | 1365.14 |
| Final congestion score | 1428.26 | 1300.59 |
| Congestion reduction | 47.06% | 4.73% |
| Accepted rerouting batches | 13 | 1 |
| Individual path moves | 15 | 1 |
| Validated scenarios | 8/8 | 8/8 |

### Figure 1: Original CAR-TE Congestion Reduction

![Original CAR-TE Congestion](FINAL_RESEARCH_RESULTS/02_original_carte_congestion.png)

CAR-TE reduced its aggregate congestion score by 47.06% compared with its own initial greedy routing baseline.

### Figure 2: Controlled CAR-TE Congestion Reduction

![Controlled CAR-TE Congestion](FINAL_RESEARCH_RESULTS/03_controlled_carte_congestion.png)

When restricted to Teal's saved candidate paths, CAR-TE reduced its congestion score by 4.73%.

The only accepted rerouting change occurred in scenario 33, where the congestion score decreased from 165.73 to 101.18.

### Figure 3: Traffic Allocation Comparison

![Traffic Allocation Comparison](FINAL_RESEARCH_RESULTS/01_traffic_allocation.png)

| System | Overall Demand Allocated |
|---|---:|
| Controlled CAR-TE | 99.74% |
| Teal – 10 epochs, three-seed mean | 93.63% |
| Teal – 50 epochs, three-seed mean | 93.84% |

The allocation percentage for CAR-TE comes from its initial greedy allocator. The rerouting stage redistributes existing traffic without increasing the allocated total.

These results do not establish that CAR-TE is generally superior to Teal.

## Project Structure

```text
CAR-TE/
├── README.md
├── .gitignore
├── requirements.txt
├── requirements-experiment.txt
├── network_simulation.py
├── car_te_b4.py
├── car_te_controlled.py
├── final_research_analysis.py
├── CAR_TE_RESULTS/
├── CAR_TE_CONTROLLED_RESULTS/
└── FINAL_RESEARCH_RESULTS/
    ├── 01_traffic_allocation.png
    ├── 02_original_carte_congestion.png
    ├── 03_controlled_carte_congestion.png
    ├── scenario_comparison.csv
    ├── teal_seed_results.csv
    └── research_summary.txt
```

The external Teal repository and Python virtual environments are not included in version control.

## Research Limitations

- The experiments use one WAN topology and eight traffic scenarios.
- Scenarios are processed in order but are independently routed.
- The project does not measure live network routing overhead.
- Packet latency and packet loss were not evaluated.
- Teal was evaluated using three random seeds per configuration.
- A direct runtime comparison was not performed.
- Teal's congestion score was not measured using the CAR-TE congestion function.
- Exact reproduction of the Teal experiments requires verification of local configuration changes.

## Future Work

- Evaluate additional WAN topologies.
- Test larger traffic datasets with real timestamps.
- Investigate different congestion thresholds.
- Evaluate routing update overhead.
- Compare CAR-TE with additional optimization-based approaches.
- Compare congestion and runtime under equivalent experimental conditions.

## References

1. Jain et al. B4: Experience with a Globally-Deployed Software Defined WAN. ACM SIGCOMM, 2013.
2. Hong et al. Achieving High Utilization with Software-Driven WAN. ACM SIGCOMM, 2013.
3. Xu et al. Teal: Learning-Accelerated Optimization of WAN Traffic Engineering. ACM SIGCOMM, 2023.
4. AlQiam et al. Transferable Neural WAN TE for Changing Topologies. ACM SIGCOMM, 2024.
5. AlQiam et al. Hattrick: Solving Multi-Class TE using Neural Models. ACM SIGCOMM, 2025.

## Acknowledgments

The Teal research project provided the benchmark network topology, traffic matrices, and cached candidate paths used during the experimental evaluation.

Teal repository:
https://github.com/harvard-cns/teal

CAR-TE was developed as an original graduate research project for CMPSCI 6730 at the University of Missouri – St. Louis.

## Reusing the Original Teal Experiment Results

The TEAL_EXPERIMENT_RESULTS directory contains the six original
Teal experiment CSV files used in this research.

To reproduce the analysis without retraining Teal, first obtain
the external Teal repository as described in the installation
instructions. Then, from the CAR-TE project root, run:

```bash
cp TEAL_EXPERIMENT_RESULTS/*.csv teal/run/
cp TEAL_EXPERIMENT_RESULTS/teal-total_flow-50epochs-seed-3.csv teal/run/teal-total_flow-all.csv
python final_research_analysis.py
```

To rerun the CAR-TE experiments themselves, the following
benchmark files must also be available:

- teal/topologies/B4.json
- teal/traffic-matrices/real/B4.json_real_28_1.0_traffic-matrix.pkl
- Corresponding traffic matrices for scenarios 29 through 35
- teal/topologies/paths/path-form/B4.json-4-paths_edge-disjoint-True_dist-metric-min-hop-dict.pkl

Once the benchmark files are available and the Python
environment is configured, run:

```bash
python car_te_b4.py
python car_te_controlled.py
python final_research_analysis.py
```

The controlled script's preliminary comparison uses the
selected single Teal run. The final research analysis uses
all six seeded runs to produce the reported averages.

The upstream Teal checkout was inspected using Git while
ignoring Windows line-ending and file-permission differences.
No substantive unstaged tracked-source differences were found.

The repository includes the original experimental outputs
so readers can inspect the reported results even without
retraining Teal.

