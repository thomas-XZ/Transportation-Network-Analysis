# SI 608 Milestone 3: Time-Dependent Reachability

**Project:** Reachability, Vulnerability, and Neighborhood Differences in Five U.S. Transit Networks

**Milestone lead:** Xu Zhang

**Analysis run:** 2026-11-15T20:57:10.426344+00:00

**Status:** Baseline reachability, static comparisons, neighborhood comparisons, sensitivity analyses, and reusable routing code completed. External agency-timetable validation and team review remain outstanding. No commits or remote writes were made during the analysis run.

## Scope and Completed Work

- Prepared the shared schedule archive and extracted the normalized trips and Census geometries.
- Calculated 45-minute reachability for all **4,603 city tracts**, at weekday 08:00, weekday 12:00, and Sunday 00:00: **13,809 baseline tract-scenario observations**.
- Used every stop in each city's combined weekday/Sunday/overnight study network as a destination; no origin or destination sampling was needed.
- Compared scheduled routing with median adjusted-time static shortest paths and a minimum-time static bound.
- Compared household-weighted access across within-city income and no-vehicle-share quintiles.
- Repeated scheduled routing with a 400m access radius and a 100m transfer radius: **27,618 sensitivity observations**.
- Saved reusable routing functions, journey traces, maps, figures, input checksums, and environment versions for Milestone 4.

## Reachability Results

Values are household-weighted mean percentages of the city's study destination stops reachable within 45 minutes. The clock starts at the tract representative point and includes access walking, waiting, riding, and walking transfers.

| City | Weekday 08:00 | Weekday 12:00 | Sunday 00:00 |
| --- | --- | --- | --- |
| Boston | 15.82% | 12.44% | 11.91% |
| Chicago | 23.95% | 20.69% | 10.19% |
| Los Angeles | 8.18% | 7.41% | 2.74% |
| New York City | 15.35% | 13.26% | 9.49% |
| Seattle | 13.01% | 11.75% | 5.41% |

All five cities have lower modeled reachability at midnight than at weekday 08:00. Noon reachability is also lower than 08:00 in these schedules. These are comparisons for the selected service dates, not estimates of typical daily variation.

![Scheduled versus static reachability](../../outputs/milestone3/reachability_comparison.png)

## Static-Path Comparison

The primary static graph assigns each directed transit edge its median adjusted travel time across the relevant service day. It uses the same initial walking costs and walking transfer edges, but ignores departure times and waiting. For the midnight scenario, the static graph uses Sunday service plus the prepared Saturday overnight connections. The resulting household-weighted percentages are:

| City | Weekday 08:00 | Weekday 12:00 | Sunday 00:00 |
| --- | --- | --- | --- |
| Boston | 47.10% | 47.10% | 35.02% |
| Chicago | 48.07% | 48.07% | 44.96% |
| Los Angeles | 21.28% | 21.28% | 22.47% |
| New York City | 34.91% | 34.91% | 35.43% |
| Seattle | 39.22% | 39.22% | 38.51% |

City averages are higher for the static model in every scenario. This supports the proposal's concern that structural paths can overstate scheduled access. The gap also reflects travel-time aggregation and zero-duration adjustments, so it should not be interpreted as a pure measure of waiting time.

A second static graph uses the minimum original scheduled duration for each directed edge. This is an optimistic relaxation: every feasible scheduled journey has a static path at least as fast. Its destination-level bound was checked for every tract. Results are saved in `optimistic_static_reachability`. This bound can be very loose, especially where the source timetable has zero-duration segments.

## Neighborhood Comparisons

The table shows weekday 08:00 reachability in the highest quintile minus the lowest quintile, in percentage points. Quintiles are formed separately within each city and socioeconomic variable; averages within each quintile are weighted by total households.

| City | Income: highest minus lowest | No-vehicle share: highest minus lowest |
| --- | --- | --- |
| Boston | +0.66 | +15.02 |
| Chicago | +6.78 | +13.16 |
| Los Angeles | -11.35 | +12.75 |
| New York City | +4.74 | +14.13 |
| Seattle | -9.46 | +15.95 |

Income differences have different directions across cities. Higher-income tracts have higher average access in Boston, Chicago, and New York City, while lower-income tracts have higher access in Los Angeles and Seattle. Tracts with higher no-vehicle shares have higher access in all five cities. These are descriptive tract-level associations. They do not establish causation or measure the travel choices of individual residents.

All three scenarios and all five quintiles are available in `equity_quintiles.csv` and `equity_gaps.csv`.

![Socioeconomic reachability gaps](../../outputs/milestone3/equity_gaps.png)

## Geographic Coverage

| City | Origin tracts | Destination stops | Zero-stop tracts, weekday | Zero-stop tracts, midnight |
| --- | --- | --- | --- | --- |
| Boston | 207 | 7289 | 2 | 6 |
| Chicago | 783 | 10937 | 6 | 8 |
| Los Angeles | 1108 | 11999 | 99 | 105 |
| New York City | 2327 | 15418 | 30 | 34 |
| Seattle | 178 | 6390 | 5 | 8 |

All tracts from `census_tract_accessibility_coverage.csv` are retained. Tracts without a qualifying nearby stop receive zero reachability. Destination counts are fixed within a city across all three scenarios. Destinations include suburban stops in the selected agency feeds, and separate platform/feed IDs count separately. These percentages describe access to study stops, not access to people, jobs, or all locations in a city. Differences in agency coverage and stop density limit direct city rankings.

![Weekday 08:00 tract reachability maps](../../outputs/milestone3/weekday_0800_tract_maps.png)

The maps use Census tract polygons with a common color scale. The five panels have separate geographic extents; polygon shapes can include water and other areas outside the representative-point origin.

## Routing and Geographic Assumptions

1. **Service dates:** November 17, 2026 for the weekday scenarios; November 22, 2026 at 00:00 for Saturday-night/Sunday-morning service. All times are local service-clock seconds within each city. No cross-city timezone arithmetic is needed.
2. **Access walking:** Preserve the handoff's 800m tract-to-stop membership. Compute walking costs from the same representative tract points and EPSG:5070 stop coordinates at 1.4 meters per second. This adds up to about 9.5 minutes before boarding. Nearby destination stops reachable entirely on foot also count.
3. **Transfers:** Permit walking between any active stops within 50m, within or across feeds, in both directions. Cost is projected straight-line distance divided by 1.4 m/s, with a one-second minimum between distinct IDs. Chains of these walking edges are allowed within the overall budget. This extends the earlier graphs' cross-feed-only walking links and charges walking time rather than treating transfers as free.
4. **Boarding:** A connection is feasible if the passenger reaches its source no later than its departure. There is no additional boarding buffer, transfer limit, fare constraint, station barrier, accessibility restriction, or pickup/drop-off restriction. The prepared files do not preserve all agency transfer/pathway rules. Zero-buffer transfers can be optimistic.
5. **Timetable durations:** Preserve original GTFS departure and arrival times, including zero-duration segments. Independently adding estimated time to zero-duration edges would make downstream segments of the same trip infeasible unless the whole trip were retimed. The provided adjusted durations are used in the primary static baseline only. Zero-duration chains are resolved correctly regardless of CSV row order; their physical travel time remains uncertain.
6. **Midnight:** Use the combined Sunday-relative files, not only Sunday's service-day files. Trip keys combine feed, service date, and original trip ID. Add origins for Saturday-night boarding nodes absent from Sunday's all-day graph: 214 additional tract-stop pairs across New York City and Seattle, with no change to the zero-stop tract counts. All prepared midnight rows were reconstructed exactly from the regular Saturday and Sunday files.
7. **Origins and destinations:** Keep all 4,603 city tracts and all study destination stop IDs. The 45-minute endpoint is inclusive. Inactive destination stops remain in the fixed denominator and can only be reached if a valid walking/transit path exists.
8. **ACS:** Preserve leading-zero GEOIDs. Use 2020–2024 ACS estimates supplied by the teammate. Missing or nonpositive household counts receive no household weight; missing/suppressed income and invalid vehicle estimates are excluded only from the affected group comparison. Unweighted tract results retain those rows. Equal tract-count quintiles are ranked by the socioeconomic value, with GEOID breaking ties. `city_summary.csv` and `equity_gaps.csv` report exclusions. The supplied ACS file does not contain margins of error, so uncertainty from those estimates is not quantified.

## Sensitivity Checks

The table shows changes in household-weighted weekday 08:00 access, in percentage points, relative to the 800m access / 50m transfer baseline. Each change is applied separately.

| City | Access radius reduced to 400m | Transfer radius increased to 100m |
| --- | --- | --- |
| Boston | -3.51 | +5.79 |
| Chicago | -3.49 | +3.36 |
| Los Angeles | -1.57 | +1.71 |
| New York City | -1.93 | +5.94 |
| Seattle | -2.74 | +5.81 |

Reducing the origin access radius lowers access in every city. Increasing transfer radius raises access in every city. Transfer assumptions materially affect the magnitude of the results. Destination-level monotonicity was checked for every tract and scenario, rather than only comparing city averages. Full results are in `sensitivity_summary.csv` and `sensitivity_tracts.csv`.

## Validation and Input Audit

- The test suite checks waiting, overtaking services, missed transfers, walking costs, zero-duration chains, midnight-relative times, stop removals, invalid inputs, and deadline handling. Twelve randomized timetable cases match independent time-expanded NetworkX graphs exactly.
- Across **45 real tract-scenario routing cases**, all stop arrival labels match an independently implemented queue-based repeated-relaxation router. The saved traces include waiting, transfer walks, and changes of trip.
- Checked **126,715 reached-stop predecessor records** for timetable feasibility and arrival-time consistency. Saved complete example journeys in `sample_journeys.json`.
- Checked the optimistic static bound for every baseline tract; checked both sensitivity monotonicity conditions at destination level.
- Checked complete origin coverage, unique output keys, fixed city destination sets, zero-stop handling, and exact midnight reconstruction.
- Verified **39 regular schedule files** with **11,869,675 connections**, plus **13 midnight files** with **65,004 connections**. The handoff's 8,174,223 count covers weekday and Sunday regular files; adding Saturday service brings the regular-file total to 11,869,675. This is a documentation count difference, not missing data.
- Saved SHA256 hashes for all consumed schedule files and key inputs, along with package versions and configuration. The full run took **72.6 seconds** on this machine, including figures and validation.

**Validation limit:** These checks establish consistency with the provided data and the stated routing rules. They do not independently confirm agency feed completeness, real pedestrian access, or travel times against an agency timetable/route planner. A team member should inspect the saved example journeys against source timetables before submission. No observed travel or real-time service validation is claimed.

## Reproduction

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/prepare_milestone3.py --schedules-zip /path/to/schedules.zip
python scripts/run_milestone3.py
python scripts/build_milestone3_report.py
python -m pytest -q tests
```

The current environment uses Python 3.14.4. `requirements-milestone3.lock.txt` records its exact installed package versions. On Python 3.14, GeoPandas uses Pyogrio's bundled GDAL wheels; Fiona is conditional on earlier Python versions to avoid an unsupported source build. All Python work was performed in `.venv`.

Open `notebooks/08_time_dependent_reachability.ipynb` for an executed analysis walkthrough. It reads the saved results by default; set `RERUN_ANALYSIS = True` in its setup cell to rebuild them. `config/milestone3.json` controls cities, departure times, walking assumptions, and sensitivity settings.

## Handoff to Milestone 4

- `src/transit_access/routing.py`: reusable earliest-arrival and static shortest-path functions. Both accept removed stop indices. Removal disables boarding, alighting, walking, and traversal through that stop; it does not model a vehicle bypassing a closed platform.
- `outputs/milestone3/tract_reachability.csv`: baseline access keyed by `city`, `scenario`, and `GEOID`.
- `outputs/milestone3/destination_stops.csv`: fixed destination denominator. Keep this denominator when measuring disruption losses.
- `outputs/milestone3/equity_quintiles.csv` and `equity_gaps.csv`: baseline neighborhood comparisons. Hold the baseline socioeconomic grouping fixed for removal experiments.
- `outputs/milestone3/run_manifest.json` and `schedule_inventory.csv`: configuration, environment, and input provenance.

Use the existing stop centrality rankings for the top 1%, 3%, and 5% targeted removals and compare with 30 random trials per level. Report absolute and baseline-adjusted losses using the same tract population, destination denominator, and routing assumptions. These disruption simulations are Milestone 4 and have not been run here.
