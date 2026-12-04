#!/usr/bin/env python3
"""Neighborhood maps, scatters, leverage, quintile robustness, and destination density."""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import MultiPoint
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
NAMES = {
    'boston': 'Boston',
    'chicago': 'Chicago',
    'los_angeles': 'Los Angeles',
    'nyc': 'New York City',
    'seattle': 'Seattle',
}
CITY_ORDER = list(NAMES)
FOCUS = ('seattle', 'los_angeles')
SCENARIO = 'weekday_0800'
DATE = '20261117'


def mean_weighted(frame, column):
    valid = (frame.total_households > 0) & np.isfinite(frame.total_households) & frame[column].notna()
    if not valid.any():
        return np.nan
    return float(np.average(frame.loc[valid, column], weights=frame.loc[valid, 'total_households']))


def tract_count_bins(valid, variable, n_bins):
    ranks = valid[variable].rank(method='first')
    return pd.qcut(ranks, n_bins, labels=False).astype(int) + 1


def household_bins(valid, variable, n_bins):
    ordered = valid.sort_values([variable, 'GEOID'])
    total = float(ordered.total_households.sum())
    if total <= 0:
        return pd.Series(np.nan, index=valid.index)
    cum = ordered.total_households.cumsum()
    assigned = np.ceil(cum.to_numpy(float) / total * n_bins).clip(1, n_bins).astype(int)
    return pd.Series(assigned, index=ordered.index).reindex(valid.index)


def gap_row(city, variable, method, valid, bins, n_bins):
    frame = valid.copy()
    frame['bin'] = bins
    low = frame[frame.bin == 1]
    high = frame[frame.bin == n_bins]
    lo, hi = mean_weighted(low, 'reachability'), mean_weighted(high, 'reachability')
    return dict(
        city=city, scenario=SCENARIO, variable=variable, method=method, n_bins=n_bins,
        low_reachability=lo, high_reachability=hi, high_minus_low_pp=100 * (hi - lo),
        low_tracts=int(len(low)), high_tracts=int(len(high)),
        low_households=float(low.total_households.sum()), high_households=float(high.total_households.sum()),
        valid_tracts=int(len(frame)),
    )


def ols_diagnostics(y, X):
    n, p = X.shape
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    fitted = X @ beta
    resid = y - fitted
    df = n - p
    mse = float(resid @ resid / df) if df > 0 else np.nan
    q, _ = np.linalg.qr(X)
    hat = (q ** 2).sum(axis=1)
    cooks = (resid ** 2 / (p * mse)) * (hat / np.clip(1 - hat, 1e-12, None) ** 2)
    return beta, fitted, resid, hat, cooks


def hull_area(xy):
    pts = np.asarray(xy, float)
    pts = pts[np.isfinite(pts).all(axis=1)]
    if len(pts) < 3:
        return np.nan
    return float(MultiPoint(pts).convex_hull.area)


def buffer_area(xy, radius):
    pts = np.asarray(xy, float)
    pts = pts[np.isfinite(pts).all(axis=1)]
    if len(pts) == 0:
        return np.nan
    return float(MultiPoint(pts).buffer(radius).area)


def load_inputs(root):
    tracts = pd.read_csv(root / 'outputs' / 'milestone3' / 'tract_reachability.csv', dtype={'GEOID': str, 'date': str})
    dest = pd.read_csv(root / 'outputs' / 'milestone3' / 'destination_stops.csv', dtype={'stop_node': str})
    coverage = pd.read_csv(root / 'data' / 'processed' / 'census_tract_accessibility_coverage.csv', dtype={'GEOID': str, 'date': str})
    stops = pd.read_csv(
        root / 'data' / 'processed' / 'normalized_gtfs' / 'stops.csv',
        usecols=['normalized_stop_id', 'stop_lon', 'stop_lat'], dtype={'normalized_stop_id': str},
    )
    geo = gpd.read_file(root / 'data' / 'processed' / 'census_tracts_2024.gpkg', columns=['GEOID', 'geometry'])
    geo['GEOID'] = geo.GEOID.astype(str)
    weekday = tracts[tracts.scenario == SCENARIO].copy()
    weekday.loc[weekday.median_household_income <= 0, 'median_household_income'] = np.nan
    return weekday, dest, coverage, stops, geo


def save_maps(weekday, geo, out):
    fig, axes = plt.subplots(2, 3, figsize=(12.6, 8.4), layout='constrained')
    columns = [
        ('reachability', 'Reachable study stops (%)', 'YlGnBu', True),
        ('median_household_income', 'Median household income ($)', 'YlOrRd', False),
        ('no_vehicle_pct', 'Households with no vehicle (%)', 'Purples', False),
    ]
    reach_max = 100 * float(weekday[weekday.city.isin(FOCUS)].reachability.max())
    for row, city in enumerate(FOCUS):
        frame = weekday[weekday.city == city]
        g = geo.merge(frame[['GEOID', 'reachability', 'median_household_income', 'no_vehicle_pct']],
                      on='GEOID', how='inner', validate='one_to_one')
        for ax, (column, label, cmap, share_reach) in zip(axes[row], columns):
            values = 100 * g[column] if column == 'reachability' else g[column]
            plotted = g.copy()
            plotted['_value'] = values
            vmax = reach_max if share_reach else float(np.nanmax(values))
            plotted.plot(column='_value', ax=ax, cmap=cmap, linewidth=0.05, edgecolor='#ffffff',
                         vmin=0 if column != 'median_household_income' else None,
                         vmax=vmax if np.isfinite(vmax) else None,
                         legend=True, legend_kwds={'label': label, 'shrink': 0.72},
                         missing_kwds={'color': '#dddddd'})
            ax.set_axis_off()
            ax.set_title(NAMES[city] if column == 'reachability' else '')
    fig.suptitle('Weekday 08:00: Seattle and Los Angeles')
    fig.savefig(out / 'seattle_la_maps.png', dpi=180)
    fig.savefig(out / 'seattle_la_maps.pdf')
    plt.close(fig)


def save_scatters(weekday, out):
    fig, axes = plt.subplots(2, 5, figsize=(16.5, 6.8), layout='constrained')
    specs = [
        ('median_household_income', 'Median household income ($)', True),
        ('no_vehicle_pct', 'No-vehicle household share (%)', False),
    ]
    for row, (column, xlabel, log_x) in enumerate(specs):
        for ax, city in zip(axes[row], CITY_ORDER):
            g = weekday[(weekday.city == city) & weekday[column].notna() & (weekday.total_households > 0)]
            color = g.nearby_stop_count.to_numpy(float)
            sizes = 12 + 28 * np.sqrt(g.total_households / g.total_households.max())
            sc = ax.scatter(g[column], 100 * g.reachability, c=color, s=sizes, cmap='viridis',
                            alpha=0.75, linewidths=0, vmin=0)
            if log_x:
                ax.set_xscale('log')
                ax.set_xticks([2e4, 5e4, 1e5, 2e5])
                ax.set_xticklabels(['20k', '50k', '100k', '200k'], fontsize=7)
            ax.grid(alpha=0.2)
            if row == 0:
                ax.set_title(NAMES[city])
            if city == 'boston':
                ax.set_ylabel('Reachable study stops (%)')
            ax.set_xlabel(xlabel, fontsize=8)
            rho = g[['reachability', column]].corr(method='spearman').iloc[0, 1]
            ax.text(0.04, 0.96, f'ρ = {rho:.2f}', transform=ax.transAxes, va='top', fontsize=8)
        fig.colorbar(sc, ax=axes[row, -1], shrink=0.85, label='Nearby stops within 800 m')
    fig.suptitle('Weekday 08:00 tract reachability')
    fig.savefig(out / 'reachability_scatters.png', dpi=180)
    fig.savefig(out / 'reachability_scatters.pdf')
    plt.close(fig)


def leverage_table(weekday, out):
    rows = []
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4), layout='constrained', sharey=True)
    for ax, city in zip(axes, FOCUS):
        g = weekday[(weekday.city == city) & weekday.median_household_income.notna()
                    & weekday.no_vehicle_pct.notna() & (weekday.total_households > 0)].copy()
        y = g.reachability.to_numpy(float)
        X = np.column_stack([
            np.ones(len(g)),
            np.log(g.median_household_income.to_numpy(float)),
            g.no_vehicle_pct.to_numpy(float),
            g.nearby_stop_count.to_numpy(float),
        ])
        _, _, resid, hat, cooks = ols_diagnostics(y, X)
        g['residual'] = resid
        g['hat'] = hat
        g['cooks_d'] = cooks
        threshold = 4 / len(g)
        g['high_leverage'] = g.cooks_d > threshold
        for rec in g.sort_values('cooks_d', ascending=False).head(15).itertuples():
            rows.append(dict(
                city=city, GEOID=rec.GEOID, cooks_d=float(rec.cooks_d), hat=float(rec.hat),
                residual=float(rec.residual), reachability=float(rec.reachability),
                median_household_income=float(rec.median_household_income),
                no_vehicle_pct=float(rec.no_vehicle_pct), nearby_stop_count=int(rec.nearby_stop_count),
                total_households=float(rec.total_households), flagged=bool(rec.high_leverage),
            ))
        flagged = g[g.high_leverage]
        ax.scatter(g.median_household_income, 100 * g.reachability, s=18, c='#8aa8b8', alpha=0.7, linewidths=0)
        ax.scatter(flagged.median_household_income, 100 * flagged.reachability, s=42, c='#b23a3a', linewidths=0,
                   label=f"Cook's D > 4/n ({len(flagged)})")
        ax.set_xscale('log')
        ax.set_title(NAMES[city])
        ax.set_xlabel('Median household income ($)')
        ax.grid(alpha=0.2)
        ax.legend(loc='upper right', fontsize=8)
    axes[0].set_ylabel('Reachable study stops (%)')
    fig.suptitle('Weekday 08:00 high-leverage tracts')
    fig.savefig(out / 'leverage_scatter.png', dpi=180)
    fig.savefig(out / 'leverage_scatter.pdf')
    plt.close(fig)
    pd.DataFrame(rows).to_csv(out / 'leverage_tracts.csv', index=False, float_format='%.10g')


def quintile_robustness(weekday, out):
    rows = []
    for city, group in weekday.groupby('city', sort=True):
        for variable in ['median_household_income', 'no_vehicle_pct']:
            valid = group[group[variable].notna() & (group.total_households > 0)].sort_values('GEOID').copy()
            rows.append(gap_row(city, variable, 'tract_count_quintile', valid, tract_count_bins(valid, variable, 5), 5))
            rows.append(gap_row(city, variable, 'household_mass_quintile', valid, household_bins(valid, variable, 5), 5))
            rows.append(gap_row(city, variable, 'tract_count_tertile', valid, tract_count_bins(valid, variable, 3), 3))
            served = valid[valid.nearby_stop_count > 0]
            rows.append(gap_row(city, variable, 'tract_count_quintile_drop_zero_stop', served,
                                tract_count_bins(served, variable, 5), 5))
    frame = pd.DataFrame(rows)
    frame.to_csv(out / 'quintile_robustness.csv', index=False, float_format='%.10g')
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2), sharey=True, layout='constrained')
    methods = [
        ('tract_count_quintile', 'Tract-count quintile'),
        ('household_mass_quintile', 'Household-mass quintile'),
        ('tract_count_quintile_drop_zero_stop', 'Drop zero-stop tracts'),
    ]
    colors = ['#156b8a', '#e2a34a', '#6b8f71']
    x = np.arange(len(CITY_ORDER))
    for ax, variable, title in zip(axes, ['median_household_income', 'no_vehicle_pct'],
                                   ['Income', 'No-vehicle share']):
        for i, ((method, label), color) in enumerate(zip(methods, colors)):
            vals = [
                frame[(frame.city == city) & (frame.variable == variable) & (frame.method == method)].iloc[0].high_minus_low_pp
                for city in CITY_ORDER
            ]
            ax.bar(x + (i - 1) * 0.26, vals, 0.24, label=label, color=color)
        ax.axhline(0, color='#666666', linewidth=0.8)
        ax.set_xticks(x, [NAMES[c] for c in CITY_ORDER], rotation=25, ha='right')
        ax.set_title(title)
        ax.grid(axis='y', alpha=0.2)
    axes[0].set_ylabel('Highest minus lowest reachability (percentage points)')
    axes[-1].legend(fontsize=8)
    fig.suptitle('Weekday 08:00 equity-gap robustness')
    fig.savefig(out / 'quintile_robustness.png', dpi=180)
    fig.savefig(out / 'quintile_robustness.pdf')
    plt.close(fig)


def density_table(weekday, dest, coverage, stops, geo, out):
    stop_gdf = gpd.GeoDataFrame(
        stops, geometry=gpd.points_from_xy(stops.stop_lon, stops.stop_lat), crs=4326,
    ).to_crs(5070)
    coords = dict(zip(stop_gdf.normalized_stop_id, np.c_[stop_gdf.geometry.x, stop_gdf.geometry.y]))
    geo_proj = geo.to_crs(5070)
    rows = []
    for city in CITY_ORDER:
        frame = weekday[weekday.city == city]
        geoids = set(frame.GEOID)
        tracts = geo_proj[geo_proj.GEOID.isin(geoids)]
        study_area = float(unary_union(tracts.geometry).area)
        nodes = dest.loc[dest.city == city, 'stop_node']
        xy = np.array([coords[n] for n in nodes])
        cov = coverage[(coverage.city == city) & (coverage.date == DATE)]
        households = float(frame.loc[frame.total_households > 0, 'total_households'].sum())
        hull = hull_area(xy)
        buf = buffer_area(xy, 400)
        rows.append(dict(
            city=city, scenario=SCENARIO, tracts=int(len(frame)),
            zero_stop_tracts=int((frame.nearby_stop_count == 0).sum()),
            destination_stops=int(len(nodes)),
            study_area_km2=study_area / 1e6,
            destination_hull_km2=hull / 1e6,
            destination_400m_buffer_km2=buf / 1e6,
            hull_share_of_study_area=hull / study_area,
            buffer_share_of_study_area=buf / study_area,
            destinations_per_study_km2=len(nodes) / (study_area / 1e6),
            destinations_per_1000_households=1000 * len(nodes) / households if households else np.nan,
            mean_nearby_stops=float(frame.nearby_stop_count.mean()),
            household_weighted_nearby_stops=mean_weighted(frame, 'nearby_stop_count'),
            household_weighted_reachability=mean_weighted(frame, 'reachability'),
            household_weighted_static_reachability=mean_weighted(frame, 'static_reachability'),
            missing_income_tracts=int(frame.median_household_income.isna().sum()),
            missing_no_vehicle_tracts=int(frame.no_vehicle_pct.isna().sum()),
            coverage_zero_stop_tracts=int((cov.nearby_stop_count == 0).sum()),
        ))
    table = pd.DataFrame(rows)
    table.to_csv(out / 'destination_universe_density.csv', index=False, float_format='%.10g')
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 3.8), layout='constrained')
    x = np.arange(len(table))
    labels = [NAMES[c] for c in table.city]
    axes[0].bar(x, table.destinations_per_study_km2, color='#156b8a')
    axes[0].set_ylabel('Destination stops per km² of study tracts')
    axes[1].bar(x, 100 * table.buffer_share_of_study_area, color='#e2a34a')
    axes[1].set_ylabel('400 m destination buffer as % of study area')
    axes[2].bar(x, table.destinations_per_1000_households, color='#6b8f71')
    axes[2].set_ylabel('Destination stops per 1,000 households')
    for ax in axes:
        ax.set_xticks(x, labels, rotation=25, ha='right')
        ax.grid(axis='y', alpha=0.2)
    fig.suptitle('Destination stops relative to study area and households')
    fig.savefig(out / 'destination_universe_density.png', dpi=180)
    fig.savefig(out / 'destination_universe_density.pdf')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    out = args.output or args.root / 'outputs' / 'feedback'
    out.mkdir(parents=True, exist_ok=True)
    weekday, dest, coverage, stops, geo = load_inputs(args.root)
    save_maps(weekday, geo, out)
    save_scatters(weekday, out)
    leverage_table(weekday, out)
    quintile_robustness(weekday, out)
    density_table(weekday, dest, coverage, stops, geo, out)
    print(f'Wrote neighborhood diagnostics to {out}', flush=True)


if __name__ == '__main__':
    main()
