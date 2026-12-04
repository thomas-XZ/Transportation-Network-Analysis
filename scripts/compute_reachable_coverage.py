#!/usr/bin/env python3
"""Compare stop-share reachability with convex-hull and 400 m buffer land coverage."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from shapely.geometry import MultiPoint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))

from transit_access.routing import _static
from run_milestone3 import mean_weighted

NAMES = {
    'boston': 'Boston',
    'chicago': 'Chicago',
    'los_angeles': 'Los Angeles',
    'nyc': 'New York City',
    'seattle': 'Seattle',
}
DATE = '20261117'
SCENARIO = 'weekday_0800'
BUFFER_M = 400.0


def graph_csr(graph):
    nodes = sorted(graph)
    index = {node: i for i, node in enumerate(nodes)}
    edges = []
    for u, v, data in graph.edges(data=True):
        cost = float(data['median_travel_time_seconds'])
        if not np.isfinite(cost) or cost < 0:
            raise ValueError(f'Invalid median travel time for {u}->{v}')
        edges.append((index[u], index[v], cost))
    edges.sort()
    source = np.array([u for u, v, c in edges], dtype=np.int64)
    target = np.array([v for u, v, c in edges], dtype=np.int64)
    cost = np.array([c for u, v, c in edges], dtype=float)
    offsets = np.r_[0, np.cumsum(np.bincount(source, minlength=len(nodes)))].astype(np.int64)
    return nodes, offsets, target, cost


def land_metrics(xy, mask, dest_hull, dest_buffer):
    pts = xy[mask]
    reachable = int(mask.sum())
    if reachable == 0:
        hull = buffer = 0.0
    else:
        geom = MultiPoint(pts)
        hull = float(geom.convex_hull.area) if reachable >= 3 else 0.0
        buffer = float(geom.buffer(BUFFER_M).area)
    return dict(
        reachable_stops=reachable,
        stop_share=reachable / len(xy),
        hull_km2=hull / 1e6,
        buffer_km2=buffer / 1e6,
        hull_share=hull / dest_hull if dest_hull else np.nan,
        buffer_share=buffer / dest_buffer if dest_buffer else np.nan,
    )


def universe_areas(xy):
    geom = MultiPoint(xy)
    return float(geom.convex_hull.area), float(geom.buffer(BUFFER_M).area)


def save_comparison(tracts, out):
    summary = []
    for city, group in tracts.groupby('city', sort=True):
        summary.append(dict(
            city=city, scenario=SCENARIO, mode='static', tracts=len(group),
            household_weighted_stop_share=mean_weighted(group, 'stop_share'),
            household_weighted_hull_share=mean_weighted(group, 'hull_share'),
            household_weighted_buffer_share=mean_weighted(group, 'buffer_share'),
            spearman_stop_vs_hull=float(group[['stop_share', 'hull_share']].corr(method='spearman').iloc[0, 1]),
            spearman_stop_vs_buffer=float(group[['stop_share', 'buffer_share']].corr(method='spearman').iloc[0, 1]),
        ))
    summary = pd.DataFrame(summary)
    tracts.to_csv(out / 'static_coverage_tracts.csv', index=False, float_format='%.10g')
    summary.to_csv(out / 'static_coverage_summary.csv', index=False, float_format='%.10g')
    fig, axes = plt.subplots(1, 5, figsize=(15.5, 3.5), layout='constrained', sharey=True)
    for ax, city in zip(axes, NAMES):
        g = tracts[tracts.city == city]
        ax.scatter(100 * g.stop_share, 100 * g.hull_share, s=8, alpha=0.45, c='#156b8a', linewidths=0, label='Hull')
        ax.scatter(100 * g.stop_share, 100 * g.buffer_share, s=8, alpha=0.35, c='#e2a34a', linewidths=0, label='400 m buffer')
        ax.plot([0, 100], [0, 100], color='#888888', linewidth=0.8)
        ax.set_title(NAMES[city])
        ax.grid(alpha=0.2)
        ax.set_xlabel('Stop share (%)')
    axes[0].set_ylabel('Land-coverage share (%)')
    axes[-1].legend(fontsize=8)
    fig.suptitle('Weekday 08:00 stop share versus land coverage')
    fig.savefig(out / 'static_coverage_scatter.png', dpi=180)
    fig.savefig(out / 'static_coverage_scatter.pdf')
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.4, 4.0), layout='constrained')
    x = np.arange(len(summary))
    ax.bar(x - 0.26, 100 * summary.household_weighted_stop_share, 0.24, label='Stop share', color='#156b8a')
    ax.bar(x, 100 * summary.household_weighted_hull_share, 0.24, label='Convex-hull share', color='#e2a34a')
    ax.bar(x + 0.26, 100 * summary.household_weighted_buffer_share, 0.24, label='400 m buffer share', color='#6b8f71')
    ax.set_xticks(x, [NAMES[c] for c in summary.city], rotation=25, ha='right')
    ax.set_ylabel('Household-weighted coverage (%)')
    ax.grid(axis='y', alpha=0.2)
    ax.legend()
    fig.suptitle('Stop share versus land coverage')
    fig.savefig(out / 'static_coverage_city.png', dpi=180)
    fig.savefig(out / 'static_coverage_city.pdf')
    plt.close(fig)
    return summary


def static_coverage(root, cities, out):
    processed = root / 'data' / 'processed'
    weekday = pd.read_csv(root / 'outputs' / 'milestone3' / 'tract_reachability.csv', dtype={'GEOID': str, 'date': str})
    weekday = weekday[weekday.scenario == SCENARIO]
    mapping = pd.read_csv(processed / 'census_tract_stop_800m.csv', dtype={'GEOID': str, 'date': str})
    geo = gpd.read_file(processed / 'census_tracts_2024.gpkg', columns=['GEOID', 'geometry'])
    geo['GEOID'] = geo.GEOID.astype(str)
    points = geo.copy()
    points.geometry = points.geometry.representative_point()
    points = points.to_crs(5070)
    point_xy = dict(zip(points.GEOID, np.c_[points.geometry.x, points.geometry.y]))
    stops = pd.read_csv(processed / 'normalized_gtfs' / 'stops.csv',
                        usecols=['normalized_stop_id', 'stop_lon', 'stop_lat'], dtype={'normalized_stop_id': str})
    stops = gpd.GeoDataFrame(stops, geometry=gpd.points_from_xy(stops.stop_lon, stops.stop_lat), crs=4326).to_crs(5070)
    coords = dict(zip(stops.normalized_stop_id, np.c_[stops.geometry.x, stops.geometry.y]))
    records = []
    for city in cities:
        print(f'Static land coverage: {city}', flush=True)
        graph = nx.read_graphml(root / 'outputs' / 'time_weighted_graphs' / f'{city}_{DATE}_time_weighted.graphml')
        nodes, offsets, targets, costs = graph_csr(graph)
        ids = {node: i for i, node in enumerate(nodes)}
        xy = np.array([coords[n] for n in nodes])
        dest_hull, dest_buffer = universe_areas(xy)
        cohort = weekday[weekday.city == city].sort_values('GEOID')
        origins = mapping[(mapping.city == city) & (mapping.date == DATE)]
        nearby_by_tract = origins.groupby('GEOID')['stop_node'].apply(list)
        removed = np.zeros(len(nodes), dtype=np.bool_)
        for rec in cohort.itertuples():
            nearby = nearby_by_tract.get(rec.GEOID, [])
            seed_ids, seed_times = [], []
            origin_xy = point_xy[rec.GEOID]
            for stop in nearby:
                if stop not in ids:
                    continue
                walk = float(np.linalg.norm(coords[stop] - origin_xy) / 1.4)
                seed_ids.append(ids[stop])
                seed_times.append(walk)
            if seed_ids:
                times = _static(len(nodes), offsets, targets, costs,
                                np.array(seed_ids, dtype=np.int64), np.array(seed_times, dtype=float),
                                2700.0, removed)
                mask = np.isfinite(times)
            else:
                mask = np.zeros(len(nodes), dtype=bool)
            metrics = land_metrics(xy, mask, dest_hull, dest_buffer)
            records.append(dict(
                city=city, GEOID=rec.GEOID, nearby_stop_count=int(rec.nearby_stop_count),
                destination_count=len(nodes), total_households=rec.total_households,
                median_household_income=rec.median_household_income, no_vehicle_pct=rec.no_vehicle_pct,
                scheduled_stop_share=rec.reachability, static_stop_share=rec.static_reachability,
                dest_hull_km2=dest_hull / 1e6, dest_buffer_km2=dest_buffer / 1e6, **metrics,
            ))
    return save_comparison(pd.DataFrame(records), out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--cities', nargs='+', choices=list(NAMES))
    parser.add_argument('--from-csv', action='store_true')
    args = parser.parse_args()
    out = args.output or args.root / 'outputs' / 'feedback'
    out.mkdir(parents=True, exist_ok=True)
    cities = args.cities or list(NAMES)
    if args.from_csv:
        tracts = pd.read_csv(out / 'static_coverage_tracts.csv', dtype={'GEOID': str})
        print(save_comparison(tracts, out).to_string(index=False), flush=True)
        return
    print(static_coverage(args.root, cities, out).to_string(index=False), flush=True)


if __name__ == '__main__':
    main()
