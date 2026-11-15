#!/usr/bin/env python3
"""Rerun the Milestone 3 timetable under reproducible Milestone 4 stop removals."""

import argparse
import gzip
import json
from pathlib import Path

from run_milestone3 import ROOT, load_schedules, origin_sets

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from numba import njit
from transit_access.routing import Timetable, _temporal


VARIANTS = ('baseline', 'access_400m', 'transfer_100m')
SCOPES = ('median_household_income', 'no_vehicle_pct')


@njit(cache=True)
def count_tracts(n, offsets, targets, departures, arrivals, walk_offsets,
                 walk_targets, walk_seconds, tract_offsets, seeds, seed_times,
                 deadline, removed):
    counts = np.zeros(len(tract_offsets) - 1, dtype=np.int64)
    for tract in range(len(counts)):
        start, end = tract_offsets[tract], tract_offsets[tract + 1]
        if start != end:
            times, _, _ = _temporal(n, offsets, targets, departures, arrivals, walk_offsets,
                                    walk_targets, walk_seconds, seeds[start:end],
                                    seed_times[start:end], deadline, removed)
            counts[tract] = np.isfinite(times).sum()
    return counts


def packed_origins(origins, departure):
    offsets = np.r_[0, np.cumsum([len(seeds) for seeds, _ in origins])].astype(np.int64)
    return offsets, np.concatenate([s for s, _ in origins]), departure + np.concatenate([t for _, t in origins])


def route_counts(network, origins, deadline, removed):
    return count_tracts(
        len(network.nodes), network.offsets, network.targets, network.departures,
        network.arrivals, network.walk_offsets, network.walk_targets, network.walk_seconds,
        *origins, deadline, removed,
    )


def read_selections(path):
    by_city_date = {}
    seen = set()
    with gzip.open(path, 'rt', encoding='utf-8') as source:
        for line in source:
            row = json.loads(line)
            key = (row['city'], row['date'], row['removal_pct'], row['scenario'], row['trial'])
            if key in seen:
                raise ValueError(f'Duplicate removal scenario {key}')
            seen.add(key)
            by_city_date.setdefault(key[:2], []).append(row)
    return by_city_date


def read_geometry(processed):
    tracts = gpd.read_file(processed / 'census_tracts_2024.gpkg', columns=['GEOID', 'geometry'])
    tracts.geometry = tracts.geometry.representative_point()
    tracts = tracts.to_crs(5070)
    points = dict(zip(tracts.GEOID.astype(str), np.c_[tracts.geometry.x, tracts.geometry.y]))
    stops = pd.read_csv(processed / 'normalized_gtfs' / 'stops.csv',
                        usecols=['normalized_stop_id', 'stop_lon', 'stop_lat'], dtype={'normalized_stop_id': str})
    stops = gpd.GeoDataFrame(stops, geometry=gpd.points_from_xy(stops.stop_lon, stops.stop_lat), crs=4326).to_crs(5070)
    return points, dict(zip(stops.normalized_stop_id, np.c_[stops.geometry.x, stops.geometry.y]))


def city_schedules(city, directory, saved_inventory):
    inventory = []
    weekday = load_schedules(list(directory.glob(f'{city}_*_20261117_connections.csv')), '20261117', inventory)
    sunday = load_schedules(list(directory.glob(f'{city}_*_20261122_connections.csv')), '20261122', inventory)
    midnight = load_schedules(list((directory / 'sunday_midnight').glob(f'{city}_*_midnight_connections.csv')),
                              '20261122', inventory)
    for item in inventory:
        name = Path(item['file']).name
        if saved_inventory.get(name) != item['sha256']:
            raise ValueError(f'Schedule differs from the Milestone 3 run: {name}')
    return weekday, sunday, midnight


def city_groups(frame):
    """Use the same tract-count quintiles and GEOID tie break as Milestone 3."""
    weights = frame.total_households.fillna(0).to_numpy(float)
    valid = np.isfinite(weights) & (weights > 0)
    masks = {'all_tracts': valid}
    for variable in SCOPES:
        values = frame[variable]
        eligible = valid & values.notna().to_numpy()
        ranks = pd.qcut(values[eligible].rank(method='first'), 5, labels=False) + 1
        for quintile in (1, 5):
            masks[f'{variable}_q{quintile}'] = ranks.reindex(frame.index).eq(quintile).to_numpy()
    return {key: (mask, weights[mask]) for key, mask in masks.items()}


def group_percent(counts, mask, weights, destinations):
    return float(100 * np.average(counts[mask], weights=weights) / destinations) if len(weights) else np.nan


def summarize(rows, group_cols, measures):
    result = []
    disrupted = rows.loc[rows.removal_pct > 0]
    for keys, group in disrupted.groupby(group_cols, sort=True):
        target = group.loc[group.removal_type == 'targeted'].iloc[0]
        random = group.loc[group.removal_type == 'random']
        row = dict(zip(group_cols, keys), random_trials=len(random), removed_stops=target.removed_stops)
        for measure in measures:
            row[f'targeted_{measure}'] = target[measure]
            row[f'random_mean_{measure}'] = random[measure].mean()
            row[f'random_p025_{measure}'] = random[measure].quantile(.025)
            row[f'random_p975_{measure}'] = random[measure].quantile(.975)
        result.append(row)
    return pd.DataFrame(result)


def write_outputs(records, output):
    output.mkdir(parents=True, exist_ok=True)
    trials = pd.DataFrame(records)
    scopes = ['city', 'departure', 'date', 'variant', 'removal_pct']
    city = trials.loc[trials.group == 'all_tracts']
    measures = ['baseline_pct', 'loss_pp', 'relative_loss_pct']
    groups = summarize(trials, scopes + ['group'], measures)
    pairs = []
    trial_keys = scopes + ['removal_type', 'trial']
    for variable in SCOPES:
        low = trials.loc[trials.group == f'{variable}_q1']
        high = trials.loc[trials.group == f'{variable}_q5']
        gap = low.merge(high, on=trial_keys, suffixes=('_low', '_high'), validate='one_to_one')
        gap['variable'] = variable
        gap['removed_stops'] = gap['removed_stops_low']
        gap['high_minus_low_loss_pp'] = gap.loss_pp_high - gap.loss_pp_low
        gap['high_minus_low_relative_loss_pp'] = gap.relative_loss_pct_high - gap.relative_loss_pct_low
        pairs.append(gap)
    gap_summary = summarize(pd.concat(pairs, ignore_index=True), scopes + ['variable'],
                            ['high_minus_low_loss_pp', 'high_minus_low_relative_loss_pp'])
    city_summary = summarize(city, scopes, measures)
    for name, table in [('scheduled_trials', trials), ('scheduled_summary', city_summary),
                        ('equity_quintiles', groups.loc[groups.group != 'all_tracts']), ('equity_gaps', gap_summary)]:
        target = output / f'{name}.csv'
        tmp = target.with_suffix('.tmp')
        table.to_csv(tmp, index=False, float_format='%.10g')
        tmp.replace(target)
    for variant in city_summary.variant.unique():
        suffix = '' if variant == 'baseline' else f'_{variant}'
        city_variant = city_summary.loc[city_summary.variant == variant]
        chart(city_variant, output / f'scheduled_vulnerability{suffix}.png', 'targeted_loss_pp',
              'random_mean_loss_pp', 'Household-weighted reachability loss (percentage points)')
        equity = gap_summary.loc[(gap_summary.variable == 'no_vehicle_pct') & (gap_summary.variant == variant)]
        chart(equity, output / f'equity_vulnerability{suffix}.png', 'targeted_high_minus_low_loss_pp',
              'random_mean_high_minus_low_loss_pp', 'Highest minus lowest no-vehicle quintile loss (percentage points)')


def chart(frame, path, targeted, random, ylabel):
    pct = 3 if 3 in frame.removal_pct.to_list() else int(frame.removal_pct.min())
    variant = frame.variant.iloc[0]
    selected = frame.loc[frame.removal_pct == pct]
    departures = selected.departure.unique()
    fig, axes = plt.subplots(1, len(departures), figsize=(4.7 * len(departures), 4),
                             sharey=True, squeeze=False, layout='constrained')
    for ax, dep in zip(axes[0], departures):
        data = selected.loc[selected.departure == dep].sort_values('city')
        x = np.arange(len(data))
        ax.bar(x - .18, data[targeted], .36, label='Targeted', color='#156b8a')
        ax.bar(x + .18, data[random], .36, label='Random mean', color='#e2a34a')
        ax.set_xticks(x, [name.replace('_', ' ').title() for name in data.city], rotation=25, ha='right')
        ax.set_title(dep.replace('_', ' '))
        ax.axhline(0, color='#666666', linewidth=.7)
    axes[0, 0].set_ylabel(ylabel)
    axes[0, -1].legend()
    fig.suptitle(f'{pct}% stop removal · {variant.replace("_", " ")}')
    fig.savefig(path, dpi=180)
    plt.close(fig)


def compare_one(city, scenario, config, selections, destination_nodes, cohort, reference_sensitivity,
                processed, mapping, points, node_xy, weekday, sunday, midnight, variants):
    name, date, departure = (scenario[key] for key in ('name', 'date', 'departure_seconds'))
    deadline = departure + config['budget_seconds']
    graph = nx.read_graphml(processed / 'networks' / f'{city}_{date}_transfer_augmented.graphml')
    is_midnight = name == 'sunday_0000'
    active = set(graph)
    extra = (set(midnight.source) | set(midnight.target)) - active if is_midnight else set()
    source = midnight if is_midnight else weekday
    static_source = pd.concat([sunday, midnight], ignore_index=True) if is_midnight else weekday
    connections = source.loc[(source.departure_seconds >= departure) & (source.departure_seconds <= deadline)
                             & (source.arrival_seconds <= deadline)]
    supplied = mapping.loc[(mapping.city == city) & (mapping.date == date) & mapping.GEOID.isin(cohort.GEOID)]
    given = set(zip(supplied.GEOID, supplied.stop_node))
    origin_stops = origin_sets(cohort.GEOID, points, destination_nodes, node_xy, active | extra,
                               config['access_radius_m'], config['walking_speed_mps'])
    base_origins = []
    for geoid, (seeds, costs) in zip(cohort.GEOID, origin_stops):
        keep = np.array([(geoid, destination_nodes[i]) in given or destination_nodes[i] in extra for i in seeds], dtype=bool)
        base_origins.append((seeds[keep], costs[keep]))
    if not np.array_equal([len(seeds) for seeds, _ in base_origins], cohort.nearby_stop_count):
        raise ValueError(f'Origin counts do not reproduce Milestone 3: {city}/{name}')
    node_index = {node: i for i, node in enumerate(destination_nodes)}
    destinations = len(destination_nodes)
    groups = city_groups(cohort)
    records = []
    for variant in variants:
        radius = config['transfer_radius_m']
        origins = base_origins
        expected = cohort.reachable_stops.to_numpy()
        if variant == 'access_400m':
            keep = [costs * config['walking_speed_mps'] <= config['sensitivity_access_radius_m']
                    for _, costs in origins]
            origins = [(seeds[k], costs[k]) for (seeds, costs), k in zip(origins, keep)]
        if variant == 'transfer_100m':
            radius = config['sensitivity_transfer_radius_m']
        if variant != 'baseline':
            ref = reference_sensitivity.loc[(reference_sensitivity.city == city)
                                            & (reference_sensitivity.scenario == name)
                                            & (reference_sensitivity.variant == variant)].set_index('GEOID')
            reference = ref.loc[cohort.GEOID, 'reachability'].to_numpy(float)
            if not np.isfinite(reference).all():
                raise ValueError(f'Missing sensitivity baseline: {city}/{name}/{variant}')
            expected = np.rint(reference * destinations).astype(int)
        network = Timetable.build(destination_nodes, connections, static_source, node_xy, active | extra,
                                  radius, config['walking_speed_mps'])
        packed = packed_origins(origins, departure)
        no_removal = np.zeros(destinations, dtype=np.bool_)
        baseline = route_counts(network, packed, deadline, no_removal)
        if not np.array_equal(baseline, expected):
            different = np.flatnonzero(baseline != expected)
            i = different[0]
            raise ValueError(f'{city}/{name}/{variant}: {len(different)} baseline mismatches. '
                             f'First tract {cohort.GEOID.iloc[i]}: computed {baseline[i]}, saved {expected[i]}')
        before = {key: group_percent(baseline, *value, destinations) for key, value in groups.items()}
        print(f'{city} {name} {variant}: baseline matched for {len(cohort)} tracts; running {len(selections)-1} disruptions', flush=True)
        for selection in selections:
            stop_ids = selection['blocked_stop_ids']
            removed = no_removal.copy()
            removed[np.array([node_index[stop] for stop in stop_ids], dtype=int)] = True
            counts = route_counts(network, packed, deadline, removed) if stop_ids else baseline
            if np.any(counts > baseline):
                raise AssertionError(f'Reachability increased after removal: {city}/{name}/{variant}, {selection["trial"]}')
            for group, value in groups.items():
                after = group_percent(counts, *value, destinations)
                loss = before[group] - after
                records.append(dict(city=city, departure=name, date=date, variant=variant, group=group,
                                    removal_pct=selection['removal_pct'], removal_type=selection['scenario'],
                                    trial=selection['trial'], removed_stops=len(stop_ids), destination_count=destinations,
                                    tracts=int(value[0].sum()), households=float(value[1].sum()), baseline_pct=before[group],
                                    post_pct=after, loss_pp=loss, relative_loss_pct=100*loss/before[group] if before[group]>0 else np.nan))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    config = json.loads((ROOT / 'config' / 'milestone3.json').read_text())
    parser.add_argument('--scenarios', type=Path, required=True, help='stop-removal .jsonl.gz from 04_stop_removal.py')
    parser.add_argument('--cities', nargs='+', choices=config['cities'], default=config['cities'])
    parser.add_argument('--departures', nargs='+', choices=[item['name'] for item in config['scenarios']])
    parser.add_argument('--levels', nargs='+', type=int, choices=(1, 3, 5), default=[1, 3, 5])
    parser.add_argument('--trials', type=int, default=30, help='random trials per level from the scenario file')
    parser.add_argument('--variants', nargs='+', choices=VARIANTS, default=['baseline'])
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs' / 'milestone4')
    args = parser.parse_args()
    if not 1 <= args.trials <= 30:
        parser.error('--trials must be between 1 and 30')
    selection_groups = read_selections(args.scenarios)
    processed = ROOT / 'data' / 'processed'
    schedules = processed / 'schedules'
    if not list(schedules.glob('*_connections.csv')) or not (processed / 'census_tracts_2024.gpkg').exists():
        parser.error('Run scripts/prepare_milestone3.py --schedules-zip PATH first')
    reference = ROOT / 'outputs' / 'milestone3'
    saved_tracts = pd.read_csv(reference / 'tract_reachability.csv', dtype={'GEOID': str, 'date': str})
    saved_nodes = pd.read_csv(reference / 'destination_stops.csv', dtype={'stop_node': str})
    sensitivity = pd.read_csv(reference / 'sensitivity_tracts.csv', dtype={'GEOID': str})
    inventory = pd.read_csv(reference / 'schedule_inventory.csv')
    inventory_hashes = {Path(str(row.file).replace('\\', '/')).name: row.sha256 for row in inventory.itertuples()}
    mapping = pd.read_csv(processed / 'census_tract_stop_800m.csv', dtype={'GEOID': str, 'date': str})
    points, coords = read_geometry(processed)
    records = []
    for city in dict.fromkeys(args.cities):
        weekday, sunday, midnight = city_schedules(city, schedules, inventory_hashes)
        nodes = saved_nodes.loc[saved_nodes.city == city, 'stop_node'].to_list()
        scheduled_nodes = set(weekday.source) | set(weekday.target) | set(sunday.source) | set(sunday.target) | set(midnight.source) | set(midnight.target)
        if nodes != sorted(scheduled_nodes):
            raise ValueError(f'Destination universe differs from Milestone 3: {city}')
        node_xy = np.array([coords[node] for node in nodes])
        for scenario in config['scenarios']:
            if args.departures and scenario['name'] not in args.departures:
                continue
            key = (city, scenario['date'])
            selections = [row for row in selection_groups.get(key, [])
                          if row['removal_pct'] in [0, *args.levels] and row['trial'] <= args.trials]
            expected = {(0, 'baseline', 0)} | {(pct, 'targeted', 0) for pct in args.levels} | {
                (pct, 'random', i) for pct in args.levels for i in range(1, args.trials + 1)}
            if {(r['removal_pct'], r['scenario'], r['trial']) for r in selections} != expected:
                raise ValueError(f'Incomplete stop selections for {key}. Rerun 04_stop_removal.py with all required dates and trials.')
            cohort = saved_tracts.loc[(saved_tracts.city == city) & (saved_tracts.scenario == scenario['name'])]
            cohort = cohort.sort_values('GEOID').reset_index(drop=True)
            if cohort.empty or cohort.GEOID.duplicated().any() or not cohort.date.eq(scenario['date']).all() or not cohort.destination_count.eq(len(nodes)).all():
                raise ValueError(f'Invalid saved Milestone 3 tract baseline for {key}/{scenario["name"]}')
            records.extend(compare_one(city, scenario, config, selections, nodes, cohort, sensitivity,
                                       processed, mapping, points, node_xy, weekday, sunday, midnight,
                                       dict.fromkeys(args.variants)))
    write_outputs(records, args.output)
    print(f'Wrote {len(records)} trial/group rows to {args.output}', flush=True)


if __name__ == '__main__':
    main()
