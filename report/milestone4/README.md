# Milestone 4 — Transit network vulnerability

Run this milestone on a new branch based on `milestone-3`. Its configuration, destination lists, tract results, and timetable code provide the reproducible baseline. Run the commands below from the root of the cloned repository in Windows PowerShell.

## Environment and structural results

```powershell
py -3.14 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
$m4temp = Join-Path $env:TEMP 'si608-m4'
New-Item -ItemType Directory -Path $m4temp -Force | Out-Null
$scenarios = Join-Path $m4temp 'removal_scenarios.jsonl.gz'
& .\.venv\Scripts\python.exe .\scripts\04_stop_removal.py --scenario-file $scenarios
```

This produces `outputs/vulnerability/structural_trials.csv` and `structural_summary.csv` with 940 and 90 data rows. The temporary scenarios file records which stops were removed in each trial. Its choices are reproducible with seed `42`.

Across the 30 city, date, and removal-level combinations, targeted removal caused a larger decline than the random-trial mean in 3 cases for the largest weakly connected component and 8 cases for the largest strongly connected component. At 3% weekday removal in Boston, the latter fell by 59.30 percentage points in the targeted trial and by 44.99 percentage points on average in the random trials. The corresponding Chicago losses were 38.69 and 67.41 percentage points. These are graph connectivity results. The scheduled analysis estimates changes in 45-minute access.

## Scheduled reachability and neighborhood effects

Download the team’s [schedules.zip](https://drive.google.com/file/d/11Z_OXUJvcFKXZd7qO7IKpzSizE3KMO0J/view?usp=share_link). The setup script extracts the schedules and the two tracked supporting archives. The first scheduled experiment uses Boston, weekday 08:00 and two random trials. The five-city experiment uses all three departure times and all 30 random trials. The sensitivity run repeats those experiments using the 400 m access radius and the 100 m transfer radius variants from Milestone 3.

```powershell
$scheduleZip = Join-Path $env:USERPROFILE 'Downloads\schedules.zip'
& .\.venv\Scripts\python.exe .\scripts\prepare_milestone3.py --schedules-zip $scheduleZip
& .\.venv\Scripts\python.exe .\scripts\run_milestone4.py --scenarios $scenarios --cities boston --departures weekday_0800 --levels 1 --trials 2 --output (Join-Path $m4temp 'smoke')
& .\.venv\Scripts\python.exe .\scripts\run_milestone4.py --scenarios $scenarios
& .\.venv\Scripts\python.exe .\scripts\run_milestone4.py --scenarios $scenarios --variants access_400m transfer_100m --output .\outputs\milestone4\sensitivity
& .\.venv\Scripts\python.exe -m pytest -q tests
```

One run writes `scheduled_trials.csv`, `scheduled_summary.csv`, `equity_quintiles.csv`, `equity_gaps.csv`, and comparison figures. The main run produces 7,050 trial/group rows, 45 city summary rows, 180 quintile rows and 90 equity gap rows. The sensitivity run doubles those row counts. Both runs use the original case-specific tract and destination sets.

## Methods and interpretation

- **Structural network.** Rank the stops in each city's Milestone 2 date-specific graph by the provided approximate betweenness scores. Remove the top 1%, 3%, and 5% of stops, rounding the count up and breaking ties by normalized stop ID. Compare each removal with 30 samples of the same size drawn without replacement from that graph. Report weak and strong component shares of the original stop count and the fraction of city tracts still served by at least one stop within 800 m. Tracts with no original qualifying stop remain in the coverage denominator.
- **Scheduled network.** Reuse the Milestone 3 timetable, source files, initial walking and transfer rules, departure times, destination universe, and temporal routing kernel. Reconstruct and compare the undisrupted reachable-stop count for every tract against Milestone 3 before proceeding. A removed stop is unavailable for boarding, alighting, walking or traversal. Additional Saturday-night stops outside the Sunday ranking remain outside the removal pool. Keep closed destinations in the denominator and count them as unreachable.
- **Neighborhood comparison.** Use fixed city- and departure-specific tract quintiles defined from the saved ACS attributes, with GEOID as the tie break. Report household-weighted absolute losses in percentage points and relative losses as a percentage of the group's baseline reachability. Relative loss is undefined when baseline access is zero. The gap is the loss in quintile 5 minus loss in quintile 1. A positive income gap indicates larger losses for higher-income tracts. A positive no-vehicle gap indicates larger losses where a higher share of households have no vehicle.
- **Random baseline.** The reported percentiles summarize the distribution of simulated random-removal losses. Chart panels show the 3% comparison when that level is available.

## Alternative centrality: weekday 08:00, 3% scheduled removals

Structural degree and PageRank removals are already in `outputs/feedback/structural_{degree,pagerank}/`. Betweenness scheduled 45-minute results are already in `outputs/milestone4/`. What is still missing is the **same 45-minute experiment** for degree and PageRank.

The runner is CPU-only. The Numba earliest-arrival search does not use a GPU. On an Apple M3 Pro this took an estimated 20–40 minutes; budget 30–90 minutes on another laptop.

### What it runs

| Setting | Value |
|---|---|
| Departure | weekday 08:00 only (`20261117`) |
| Removal level | 3% |
| Rankings | degree, then PageRank |
| Trials | 1 targeted + 30 random per ranking |
| Walking rules | Milestone 3 baseline (800 m access, 50 m transfers) |
| Cities | Boston, Chicago, Los Angeles, NYC, Seattle; all city tracts |

Do not add extra departure times or 1%/5% levels unless the report question changes. Those would multiply runtime by about 9.

### Commands

From the repository root, after creating the virtual environment in [Environment and structural results](#environment-and-structural-results):

```bash
# macOS / Linux
source .venv/bin/activate
python scripts/prepare_milestone3.py --schedules-zip /path/to/schedules.zip
python scripts/run_feedback_scheduled.py
```

```powershell
# Windows PowerShell
$scheduleZip = Join-Path $env:USERPROFILE 'Downloads\schedules.zip'
& .\.venv\Scripts\python.exe .\scripts\prepare_milestone3.py --schedules-zip $scheduleZip
& .\.venv\Scripts\python.exe .\scripts\run_feedback_scheduled.py
```

`schedules.zip` is the same Drive archive used for Milestones 3 and 4. The extracted CSVs stay gitignored. If `outputs/feedback/structural_{degree,pagerank}/scenarios.jsonl.gz` are missing, the runner regenerates them with `scripts/04_stop_removal.py` before routing.

### Outputs to commit after a successful run

- `outputs/feedback/scheduled_degree/` (`scheduled_summary.csv`, `scheduled_trials.csv`, equity tables, figures)
- `outputs/feedback/scheduled_pagerank/` (same files)
- `outputs/feedback/scheduled_alt_centrality_3pct.csv`
- `outputs/feedback/scheduled_alt_centrality_3pct.png`

Do not commit `data/processed/schedules/` or `schedules.zip`. The comparison figure overlays the new degree/PageRank losses on the existing betweenness results in `outputs/milestone4/scheduled_summary.csv`.
