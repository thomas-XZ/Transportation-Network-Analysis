"""Run the Milestone 4 structural stop-removal experiments on Milestone 2 outputs."""

import argparse
import csv
import gzip
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

import networkx as nx


CITIES = ("boston", "chicago", "los_angeles", "nyc", "seattle")
DATES = ("20261117", "20261122")
REMOVAL_PCTS = (1, 3, 5)
METRICS = ("largest_wcc_pct", "largest_scc_pct", "tracts_with_stop_pct")
RANK_BY = ("betweenness", "degree", "pagerank")


def rank_score(row, rank_by):
    if rank_by == "betweenness":
        return float(row["betweenness"])
    if rank_by == "pagerank":
        return float(row["pagerank"])
    return float(row["in_degree"]) + float(row["out_degree"])


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def load_inputs(root, scenarios, rank_by):
    tables = root / "outputs" / "tables"
    data = root / "data" / "processed"
    rankings = defaultdict(dict)
    coverage = defaultdict(dict)
    tract_stops = defaultdict(lambda: defaultdict(set))
    for row in read_rows(tables / "stop_centrality_full.csv"):
        key = (row["city"], row["date"])
        if key in scenarios:
            node, score = row["stop_node"], rank_score(row, rank_by)
            if node in rankings[key] or not math.isfinite(score):
                raise ValueError(f"{key}: invalid or duplicate ranking for {node}")
            rankings[key][node] = score
    for row in read_rows(data / "census_tract_accessibility_coverage.csv"):
        key = (row["city"], row["date"])
        if key in scenarios:
            geoid = row["GEOID"]
            if geoid in coverage[key]:
                raise ValueError(f"{key}: duplicate tract {geoid}")
            coverage[key][geoid] = int(row["nearby_stop_count"])
    for row in read_rows(data / "census_tract_stop_800m.csv"):
        key = (row["city"], row["date"])
        geoid = row["GEOID"]
        if geoid in coverage.get(key, {}):
            tract_stops[key][geoid].add(row["stop_node"])
    baselines = {
        (row["city"], row["date"]): row
        for row in read_rows(tables / "stop_structural_metrics.csv")
    }
    return rankings, coverage, tract_stops, baselines


def measure(graph, graph_nodes, tracts, removed):
    remaining = graph_nodes.difference(removed)
    active_graph = graph.subgraph(remaining) if removed else graph
    wcc = max(map(len, nx.weakly_connected_components(active_graph)), default=0)
    scc = max(map(len, nx.strongly_connected_components(active_graph)), default=0)
    covered_tracts = sum(not nearby_stops.isdisjoint(remaining) for nearby_stops in tracts)
    return {
        "largest_wcc": wcc,
        "largest_scc": scc,
        "tracts_with_stop": covered_tracts,
        "largest_wcc_pct": 100 * wcc / len(graph_nodes),
        "largest_scc_pct": 100 * scc / len(graph_nodes),
        "tracts_with_stop_pct": 100 * covered_tracts / len(tracts),
    }


def run_scenario(root, city, date, rankings, coverage, tract_stops, baseline_row, args):
    graph_path = root / "outputs" / "time_weighted_graphs" / f"{city}_{date}_time_weighted.graphml"
    graph = nx.read_graphml(graph_path)
    nodes = set(graph)
    if not graph.is_directed() or not nodes or nodes != rankings.keys():
        raise ValueError(f"{city} {date}: graph and centrality rankings do not match")
    if not coverage:
        raise ValueError(f"{city} {date}: missing Census tract coverage")
    tracts = [tract_stops.get(geoid, set()) for geoid in coverage]
    for (geoid, expected_count), nearby_stops in zip(coverage.items(), tracts):
        if len(nearby_stops) != expected_count or not nearby_stops.issubset(nodes):
            raise ValueError(f"{city} {date}: tract {geoid} has inconsistent stop mapping")

    baseline = measure(graph, nodes, tracts, set())
    for column in ("largest_wcc", "largest_scc"):
        if baseline[column] != int(baseline_row[column]):
            raise ValueError(f"{city} {date}: {column} differs from Milestone 2")

    context = {"city": city, "date": date, "rank_by": args.rank_by,
               "original_stops": len(nodes), "total_tracts": len(tracts)}
    trials = [dict(context, removal_pct=0, removed_stops=0, scenario="baseline", trial=0, **baseline)]
    selections = [dict(city=city, date=date, rank_by=args.rank_by, removal_pct=0, scenario="baseline",
                       trial=0, blocked_stop_ids=[])]
    summary = []
    ranked_nodes = sorted(nodes, key=lambda node: (-rankings[node], node))
    candidates = sorted(nodes)
    for pct in REMOVAL_PCTS:
        count = math.ceil(len(nodes) * pct / 100)
        rng = random.Random(f"{args.seed}:{city}:{date}:{pct}")
        group = dict(context, removal_pct=pct, removed_stops=count)
        blocked = set(ranked_nodes[:count])
        targeted = measure(graph, nodes, tracts, blocked)
        trials.append(dict(group, scenario="targeted", trial=0, **targeted))
        if args.scenario_file:
            selections.append(dict(city=city, date=date, rank_by=args.rank_by, removal_pct=pct,
                                   scenario="targeted", trial=0, blocked_stop_ids=sorted(blocked)))
        random_results = []
        for trial in range(1, args.trials + 1):
            blocked = set(rng.sample(candidates, count))
            result = measure(graph, nodes, tracts, blocked)
            random_results.append(result)
            trials.append(dict(group, scenario="random", trial=trial, **result))
            if args.scenario_file:
                selections.append(dict(city=city, date=date, rank_by=args.rank_by, removal_pct=pct,
                                       scenario="random", trial=trial, blocked_stop_ids=sorted(blocked)))

        for metric in METRICS:
            random_losses = [baseline[metric] - result[metric] for result in random_results]
            targeted_loss = baseline[metric] - targeted[metric]
            summary.append(dict(
                group,
                metric=metric,
                baseline_pct=baseline[metric],
                targeted_loss_pp=targeted_loss,
                random_mean_loss_pp=mean(random_losses),
                random_min_loss_pp=min(random_losses),
                random_max_loss_pp=max(random_losses),
                random_trials=args.trials,
                seed=args.seed,
            ))
    return trials, summary, selections


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--city", choices=CITIES, help="limit the run to one city")
    parser.add_argument("--date", choices=DATES, help="limit the run to one service date")
    parser.add_argument("--trials", type=int, default=30, help="random trials per removal level")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, help="defaults to outputs/vulnerability under the repository root")
    parser.add_argument("--scenario-file", type=Path, help="optional .jsonl.gz of stop IDs removed in each trial")
    parser.add_argument("--rank-by", choices=RANK_BY, default="betweenness")
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be at least 1")
    if args.scenario_file and not args.scenario_file.name.endswith(".jsonl.gz"):
        parser.error("--scenario-file must end in .jsonl.gz")

    cities = (args.city,) if args.city else CITIES
    dates = (args.date,) if args.date else DATES
    scenarios = [(city, date) for city in cities for date in dates]
    rankings, coverage, tract_stops, baselines = load_inputs(args.root, scenarios, args.rank_by)
    all_trials, all_summary, all_selections = [], [], []
    for city, date in scenarios:
        print(f"Running {city} {date} ({args.trials} random trials per removal level)...", flush=True)
        key = (city, date)
        trials, summary, selections = run_scenario(
            args.root, city, date, rankings[key], coverage[key], tract_stops[key], baselines[key], args
        )
        all_trials.extend(trials)
        all_summary.extend(summary)
        all_selections.extend(selections)

    output_dir = args.output_dir or args.root / "outputs" / "vulnerability"
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "structural_trials.csv", all_trials)
    write_csv(output_dir / "structural_summary.csv", all_summary)
    print(f"Wrote {len(all_trials)} trial rows and {len(all_summary)} summary rows to {output_dir}")
    if args.scenario_file:
        args.scenario_file.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(args.scenario_file, "wt", encoding="utf-8", newline="\n") as output:
            for selection in all_selections:
                output.write(json.dumps(selection, separators=(",", ":")) + "\n")
        print(f"Wrote {len(all_selections)} stop-removal scenarios to {args.scenario_file}")


if __name__ == "__main__":
    main()
