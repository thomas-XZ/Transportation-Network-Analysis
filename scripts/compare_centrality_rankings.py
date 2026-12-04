#!/usr/bin/env python3
"""Jaccard overlap of top betweenness, degree, and PageRank stops."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NAMES = {
    'boston': 'Boston',
    'chicago': 'Chicago',
    'los_angeles': 'Los Angeles',
    'nyc': 'New York City',
    'seattle': 'Seattle',
}
METRICS = ('betweenness', 'degree', 'pagerank')
PCTS = (1, 3, 5)


def top_set(frame, column, pct):
    ranked = frame.sort_values([column, 'stop_node'], ascending=[False, True])
    count = int(np.ceil(len(frame) * pct / 100))
    return set(ranked.stop_node.iloc[:count]), count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    out = args.output or args.root / 'outputs' / 'feedback'
    out.mkdir(parents=True, exist_ok=True)
    ranks = pd.read_csv(args.root / 'outputs' / 'tables' / 'stop_centrality_full.csv', dtype={'stop_node': str, 'date': str})
    ranks['degree'] = ranks.in_degree + ranks.out_degree
    rows = []
    for (city, date), group in ranks.groupby(['city', 'date'], sort=True):
        for pct in PCTS:
            chosen = {}
            for metric in METRICS:
                nodes, count = top_set(group, metric, pct)
                chosen[metric] = nodes
                rows.append(dict(city=city, date=date, removal_pct=pct, metric=metric, selected_stops=count))
            for a in METRICS:
                for b in METRICS:
                    inter = len(chosen[a] & chosen[b])
                    union = len(chosen[a] | chosen[b])
                    rows.append(dict(
                        city=city, date=date, removal_pct=pct, metric=f'jaccard_{a}_{b}',
                        selected_stops=inter, jaccard=inter / union if union else np.nan,
                    ))
    overlap = pd.DataFrame(rows)
    overlap = overlap[overlap.metric.str.startswith('jaccard_')].copy()
    overlap.to_csv(out / 'centrality_jaccard.csv', index=False, float_format='%.10g')

    weekday = overlap[overlap.date == '20261117']
    fig, axes = plt.subplots(len(PCTS), 5, figsize=(14.5, 8.6), layout='constrained')
    for row, pct in enumerate(PCTS):
        for ax, city in zip(axes[row], NAMES):
            matrix = np.zeros((3, 3))
            for i, a in enumerate(METRICS):
                for j, b in enumerate(METRICS):
                    rec = weekday[(weekday.city == city) & (weekday.removal_pct == pct)
                                  & (weekday.metric == f'jaccard_{a}_{b}')].iloc[0]
                    matrix[i, j] = rec.jaccard
            im = ax.imshow(matrix, vmin=0, vmax=1, cmap='YlGnBu')
            ax.set_xticks(range(3), ['Betw.', 'Deg.', 'PR'], fontsize=8)
            ax.set_yticks(range(3), ['Betw.', 'Deg.', 'PR'] if city == 'boston' else [], fontsize=8)
            for i in range(3):
                for j in range(3):
                    ax.text(j, i, f'{100 * matrix[i, j]:.0f}', ha='center', va='center', fontsize=8)
            if row == 0:
                ax.set_title(NAMES[city])
            if city == 'boston':
                ax.set_ylabel(f'Top {pct}%')
    fig.colorbar(im, ax=axes, shrink=0.6, label='Jaccard overlap')
    fig.suptitle('Weekday stop-ranking overlap')
    fig.savefig(out / 'centrality_overlap_heatmap.png', dpi=180)
    fig.savefig(out / 'centrality_overlap_heatmap.pdf')
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.0), sharey=True, layout='constrained')
    pairs = [('jaccard_betweenness_degree', 'Betweenness and degree'),
             ('jaccard_betweenness_pagerank', 'Betweenness and PageRank')]
    x = np.arange(len(NAMES))
    colors = ['#156b8a', '#e2a34a', '#6b8f71']
    for ax, (metric, title) in zip(axes, pairs):
        for i, pct in enumerate(PCTS):
            vals = [weekday[(weekday.city == city) & (weekday.removal_pct == pct) & (weekday.metric == metric)].iloc[0].jaccard
                    for city in NAMES]
            ax.bar(x + (i - 1) * 0.26, 100 * np.array(vals), 0.24, label=f'Top {pct}%', color=colors[i])
        ax.set_xticks(x, [NAMES[c] for c in NAMES], rotation=25, ha='right')
        ax.set_title(title)
        ax.grid(axis='y', alpha=0.2)
    axes[0].set_ylabel('Jaccard overlap (%)')
    axes[-1].legend()
    fig.suptitle('Overlap of targeted-removal sets')
    fig.savefig(out / 'centrality_overlap_bars.png', dpi=180)
    fig.savefig(out / 'centrality_overlap_bars.pdf')
    plt.close(fig)
    print(f'Wrote centrality overlap tables and figures to {out}', flush=True)


if __name__ == '__main__':
    main()
