# Transportation-Network-Analysis

Transportation Network Analysis project for SI608, 2026 FA, UMSI.

## Milestone 3: Time-Dependent Reachability

Milestone 3 adds 45-minute scheduled reachability for all **4,603 city tracts** at
weekday 08:00, weekday 12:00, and Sunday 00:00. It includes initial walking,
waiting, riding, walking transfers, static-path comparisons, household-weighted
socioeconomic comparisons, and walking-radius sensitivity checks.

- [Results, methods, limitations, and Milestone 4 handoff](report/milestone3/milestone3_report.md)
- [Executed analysis notebook](notebooks/08_time_dependent_reachability.ipynb)
- [Configuration](config/milestone3.json)
- [Results and figures](outputs/milestone3/)
- [Reusable routing code](src/transit_access/routing.py)

Run from the repository root, using the project's virtual environment:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
# The archive has already been downloaded locally. On another machine, pass
# --schedules-zip /path/to/schedules.zip after downloading from the Drive link.
python scripts/prepare_milestone3.py
python scripts/run_milestone3.py
python scripts/build_milestone3_report.py
python -m pytest -q tests
```

`requirements-milestone3.lock.txt` records the exact Python 3.14 environment used
for the saved run. Pyogrio provides the GeoPandas/GDAL engine on Python 3.14.
The `.venv/` directory, extracted data, and schedule archive under
`data/processed/schedules/` are ignored by Git. Generated Milestone 3 tables and
figures are available for version control; no commit is required to run them.

The schedule files are inputs. The completed reachability results are in
`outputs/milestone3/tract_reachability.csv`. Read the report's transfer,
zero-duration, destination-count, and external-validation limitations before
interpreting results or reusing the router for disruption experiments.

## Milestones 1 & 2: Data Preparation, Network Construction, and Geographic Mapping

This branch contains the completed work for Milestones 1 and 2 of the SI608 Final Project.

The project examines public transit networks in five U.S. cities: **Boston, Chicago, Los Angeles, New York City, and Seattle**.

Milestones 1 and 2 focus on preparing the datasets and network structures required for subsequent time-dependent reachability, network vulnerability, and neighborhood equity analyses.

The completed work includes:

- Validating and normalizing GTFS data from 13 transit feeds.
- Preparing scheduled transit connections for weekday and weekend service.
- Constructing stop-level transit networks and transfer-augmented networks.
- Constructing route-transfer and time-weighted network representations.
- Calculating structural network metrics and centrality measures.
- Preparing 2024 ACS socioeconomic data and Census tract boundaries.
- Mapping transit stops to Census tracts using an 800-meter distance threshold.
- Validating the generated artifacts and documenting handoff requirements.

The processed datasets and outputs are provided to support Milestones 3 and 4 without requiring the full preprocessing workflow to be repeated.

## 1. Repository Structure

```text
Transportation-Network-Analysis/
├── README.md
├── requirements.txt
├── .gitignore
│
├── notebooks/
│   ├── 01_gtfs_validation.ipynb
│   ├── 02_network_construction.ipynb
│   ├── 03_route_transfer_graphs.ipynb
│   ├── 04_structural_analysis.ipynb
│   ├── 05_acs_data_preparation.ipynb
│   ├── 06_census_tract_boundaries.ipynb
│   ├── 07_census_tract_stop_mapping.ipynb
│   └── milestone1&2_audit_and_handoff.ipynb
│
├── data/
│   └── processed/
│       ├── normalized_gtfs/
│       │   ├── feed_manifest.csv
│       │   ├── stops.csv
│       │   ├── routes.csv
│       │   ├── trips.csv.zip
│       │   └── sample_route_timetable_validation.csv
│       │
│       ├── schedules/
│       │   ├── *_connections.csv
│       │   └── sunday_midnight/
│       │       └── *_midnight_connections.csv
│       │
│       ├── networks/
│       │   └── *.graphml
│       │
│       ├── acs_2024_tracts.csv
│       ├── census_tracts_2024.gpkg.zip
│       ├── census_tract_stop_mapping.csv
│       ├── census_tract_stop_800m.csv
│       ├── census_tract_stop_800m_summary.csv
│       ├── census_tract_accessibility_coverage.csv
│       └── census_tract_accessibility_coverage_summary.csv
│
└── outputs/
    ├── tables/
    ├── route_transfer_graphs/
    └── time_weighted_graphs/
```

**Note:** The `schedules/` directory is not included in the GitHub repository and must be downloaded separately. The structure above shows its expected location after extraction.

The original `data/raw/` datasets are excluded from the repository.

## 2. Setup Instructions

### 2.1 Clone the Repository

Clone the repository using GitHub Desktop or Git.

Switch to the `milestone-1-2` branch to access the completed Milestones 1 and 2.

### 2.2 Install Python Dependencies

Python 3.10 or later is recommended.

Create a virtual environment:

```bash
python3 -m venv .venv
```

Activate the environment on macOS or Linux:

```bash
source .venv/bin/activate
```

Install the required packages:

```bash
python -m pip install -r requirements.txt
```

The dependency list may be updated as additional milestones introduce new libraries.

### 2.3 Download Scheduled Transit Connections

The processed scheduled connection files are stored separately because of their size.

**Google Drive:**

[Download schedules.zip](https://drive.google.com/file/d/11Z_OXUJvcFKXZd7qO7IKpzSizE3KMO0J/view?usp=share_link)

Download and extract `schedules.zip`.

Place the extracted `schedules/` directory under:

```text
data/processed/schedules/
```

The directory should contain:

- **39 regular connection CSV files**, covering 13 GTFS feeds across three service dates.
- **13 Sunday-midnight connection CSV files**, stored in `sunday_midnight/`.

The service dates are:

| Date | Purpose |
|---|---|
| November 17, 2026 | Weekday service |
| November 21, 2026 | Saturday service, including overnight carryover |
| November 22, 2026 | Sunday service |

The files in `sunday_midnight/` combine relevant Saturday overnight service and Sunday early-morning service on a common Sunday-relative time scale.

**Important:** These files contain scheduled stop-to-stop connections, not completed reachability results.

Ensure that extraction does not create an additional nested `schedules/schedules/` directory.

### 2.4 Extract Additional Processed Data

Two large processed datasets were compressed into ZIP archives to reduce file sizes for GitHub storage. These files must be extracted before use.

Extract them into their existing directories:

| ZIP archive | Expected extracted file |
|---|---|
| `data/processed/normalized_gtfs/trips.csv.zip` | `data/processed/normalized_gtfs/trips.csv` |
| `data/processed/census_tracts_2024.gpkg.zip` | `data/processed/census_tracts_2024.gpkg` |

The original ZIP archives may be retained after extraction.

The extracted files are excluded from Git tracking through `.gitignore`.

### 2.5 Working Directory

The notebooks use project-relative paths such as:

```text
data/processed/
outputs/
```

Run the notebooks with the repository root as the working directory, or adjust their path configuration accordingly.

The processed datasets are provided so that subsequent milestones can use existing results without repeating the full GTFS preprocessing workflow.

Reproducing the entire preprocessing process from scratch may require downloading the original GTFS, ACS, and Census geographic source files.

## 3. Notebook Overview

The notebooks document the Milestones 1 and 2 workflow.

| Notebook | Description |
|---|---|
| `01_gtfs_validation.ipynb` | Validates and normalizes GTFS data from the selected transit feeds. |
| `02_network_construction.ipynb` | Constructs stop-level transit networks and incorporates transfer connections. |
| `03_route_transfer_graphs.ipynb` | Constructs route-transfer networks for structural analysis. |
| `04_structural_analysis.ipynb` | Calculates network metrics, centrality measures, and structural comparisons. |
| `05_acs_data_preparation.ipynb` | Prepares 2024 ACS socioeconomic variables at the Census tract level. |
| `06_census_tract_boundaries.ipynb` | Processes Census tract geographic boundaries. |
| `07_census_tract_stop_mapping.ipynb` | Maps transit stops to Census tracts and identifies stops within 800 meters of tract representative points. |
| `milestone1&2_audit_and_handoff.ipynb` | Validates generated artifacts and documents important considerations for subsequent milestones. |

The numbered notebooks follow the general preparation and analysis sequence.

The audit and handoff notebook provides additional validation results and guidance for using the generated datasets.

## 4. Generated Data and Outputs

### 4.1 Normalized GTFS Data

**Directory:** `data/processed/normalized_gtfs/`

Contains normalized GTFS tables and feed-level metadata used during network construction and schedule preparation.

### 4.2 Scheduled Transit Connections

**Directory:** `data/processed/schedules/`

Contains scheduled stop-to-stop connections for the selected service dates.

The directory includes 39 regular connection files and 13 additional Sunday-midnight connection files.

These files are the primary timetable inputs for Milestone 3.

### 4.3 Stop-Level Networks

**Directory:** `data/processed/networks/`

Contains base and transfer-augmented stop-level GraphML networks for five cities and two analysis dates.

These networks support structural analysis and subsequent vulnerability experiments.

### 4.4 Structural Analysis Outputs

**Directory:** `outputs/tables/`

| File | Description |
|---|---|
| `average_shortest_paths.csv` | Average shortest-path measurements |
| `clustering_coefficients.csv` | Network clustering measurements |
| `network_efficiency.csv` | Baseline network efficiency |
| `route_centrality_rankings.csv` | Route centrality rankings |
| `route_structural_metrics.csv` | Route-level structural measurements |
| `stop_centrality_full.csv` | Full stop-level centrality results |
| `stop_centrality_rankings.csv` | Ranked stop centrality results |
| `stop_structural_metrics.csv` | Stop-level structural measurements |

Stop betweenness centrality was estimated using an approximate method rather than an exact all-pairs calculation.

Additional network representations are available in:

```text
outputs/time_weighted_graphs/
outputs/route_transfer_graphs/
```

### 4.5 Census and Socioeconomic Data

**Directory:** `data/processed/`

The geographic and socioeconomic datasets include:

| File | Description |
|---|---|
| `acs_2024_tracts.csv` | 2024 ACS socioeconomic attributes |
| `census_tracts_2024.gpkg` | Census tract geometries |
| `census_tract_stop_mapping.csv` | Census tract-to-stop mapping |
| `census_tract_stop_800m.csv` | Stops within 800 meters of tract representative points |
| `census_tract_stop_800m_summary.csv` | Summary of the 800-meter mapping |
| `census_tract_accessibility_coverage.csv` | Complete selected-city tract coverage, including zero-stop tracts |
| `census_tract_accessibility_coverage_summary.csv` | Summary of geographic coverage |

The GeoPackage file must be extracted from its ZIP archive before use.

These datasets support neighborhood-level accessibility and equity analysis.

## 5. Handoff to Milestones 3 & 4

The following notes summarize the main inputs and implementation considerations for subsequent milestones.

For detailed validation results and handoff guidance, see:

`notebooks/milestone1&2_audit_and_handoff.ipynb`

### 5.1 Milestone 3: Time-Dependent Reachability

**Primary inputs:**

| File or directory | Purpose |
|---|---|
| `data/processed/schedules/*_20261117_connections.csv` | Weekday scheduled transit connections |
| `data/processed/schedules/*_20261122_connections.csv` | Sunday scheduled transit connections |
| `data/processed/schedules/sunday_midnight/` | Combined Saturday overnight and Sunday early-morning connections |
| `data/processed/networks/` | Stop-level network structures and transfer connections |
| `data/processed/census_tract_stop_800m.csv` | Qualifying origin stops within 800 meters of tract representative points |
| `data/processed/census_tract_accessibility_coverage.csv` | Complete city tract coverage, including zero-stop tracts |
| `data/processed/acs_2024_tracts.csv` | Socioeconomic attributes |

**Important considerations:**

- Calculate earliest arrival times under the 45-minute travel-time budget, accounting for waiting times and feasible transfers.
- Use `census_tract_accessibility_coverage.csv` as the reference population for tract-level accessibility analysis.
- Join the 800-meter stop mapping using `city`, `date`, and `GEOID`.
- Retain tracts without qualifying nearby stops and assign zero reachability rather than excluding them.
- For the Sunday 00:00 departure scenario, use the prepared `sunday_midnight/` files rather than relying exclusively on the November 22 service-day files.
- Validate representative journeys to confirm correct handling of departure times, arrival times, transfers, and journeys crossing midnight.

### 5.2 Milestone 4: Network Vulnerability

**Primary inputs:**

| File or directory | Purpose |
|---|---|
| `outputs/tables/stop_centrality_full.csv` | Stop centrality rankings for targeted removal |
| `outputs/tables/network_efficiency.csv` | Baseline structural efficiency |
| `data/processed/networks/` | Baseline stop-level networks |
| `data/processed/schedules/` | Scheduled transit connections |
| Milestone 3 reachability outputs | Baseline accessibility for disruption comparisons |
| `data/processed/census_tract_accessibility_coverage.csv` | Complete geographic coverage |
| `data/processed/acs_2024_tracts.csv` | Socioeconomic attributes |

The planned vulnerability experiments compare targeted removal of the top **1%, 3%, and 5%** of stops against random removal baselines, using **30 random trials per removal level**.

To fill the remaining RQ2 scheduled comparison (degree and PageRank, weekday 08:00, 3% only), see [report/milestone4/README.md](report/milestone4/README.md#alternative-centrality-weekday-0800-3-scheduled-removals) and run `python scripts/run_feedback_scheduled.py` after extracting `schedules.zip`. This run is CPU-only.

## 6. Additional Notes

- This branch contains the completed Milestones 1 and 2 materials and supporting outputs.
- Large scheduled connection files are available separately through Google Drive.
- The original raw GTFS and Census source files are not included in the repository.
- The prepared schedule files are routing inputs, not completed reachability results.
- The extracted large files are excluded from Git tracking through `.gitignore`.
- The audit and handoff notebook provides additional validation results and implementation guidance.
