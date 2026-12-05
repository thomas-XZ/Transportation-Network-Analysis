#!/usr/bin/env python3
"""Run the missing weekday 08:00, 3% scheduled stop-removal experiments.

This fills RQ2 for degree and PageRank. Betweenness scheduled results already
exist in outputs/milestone4/. Structural degree/PageRank results already exist
in outputs/feedback/structural_{degree,pagerank}/.

Scope (do not widen without changing the report question):
  - departure: weekday 08:00 only
  - removal level: 3%
  - rankings: degree, then PageRank
  - each ranking: 1 targeted trial + 30 random trials
  - walking rules: Milestone 3 baseline (800 m access, 50 m transfers)
  - cities: Boston, Chicago, Los Angeles, NYC, Seattle; all city tracts

CPU only. The Numba earliest-arrival search does not use a GPU. Expect about
20-40 minutes on an Apple M3 Pro; a typical laptop may take 30-90 minutes.

Requires extracted schedules from prepare_milestone3.py. Reuses scenario files
written by 04_stop_removal.py --rank-by. If those scenario files are missing,
this script regenerates them first.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANKS = ('degree', 'pagerank')


def run(python, args, cwd):
    print('Running', ' '.join(args), flush=True)
    subprocess.check_call(args, cwd=cwd)


def ensure_scenarios(python, root, rank):
    directory = root / 'outputs' / 'feedback' / f'structural_{rank}'
    scenarios = directory / 'scenarios.jsonl.gz'
    if scenarios.exists():
        return scenarios
    print(f'Missing {scenarios}; regenerating structural {rank} scenarios', flush=True)
    directory.mkdir(parents=True, exist_ok=True)
    run(python, [
        python, str(root / 'scripts' / '04_stop_removal.py'),
        '--rank-by', rank,
        '--output-dir', str(directory),
        '--scenario-file', str(scenarios),
    ], root)
    return scenarios


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--ranks', nargs='+', choices=RANKS, default=list(RANKS))
    args = parser.parse_args()
    root = args.root
    schedules = root / 'data' / 'processed' / 'schedules'
    n_regular = len(list(schedules.glob('*_connections.csv')))
    n_midnight = len(list((schedules / 'sunday_midnight').glob('*_connections.csv')))
    if n_regular != 39 or n_midnight != 13:
        raise SystemExit(
            f'Missing schedules ({n_regular} regular, {n_midnight} midnight). '
            'Download schedules.zip from the README Drive link, then run:\n'
            '  python scripts/prepare_milestone3.py --schedules-zip /path/to/schedules.zip'
        )
    for required in (
        root / 'outputs' / 'milestone3' / 'tract_reachability.csv',
        root / 'outputs' / 'milestone3' / 'destination_stops.csv',
        root / 'outputs' / 'milestone3' / 'schedule_inventory.csv',
        root / 'data' / 'processed' / 'census_tracts_2024.gpkg',
    ):
        if not required.exists():
            raise SystemExit(f'Missing {required}')

    python = sys.executable
    runner = root / 'scripts' / 'run_milestone4.py'
    print(
        'Scheduled degree/PageRank run: weekday_0800, 3% removal, 30 random trials, '
        'baseline walking. CPU only; GPU is not used.',
        flush=True,
    )
    for rank in args.ranks:
        scenarios = ensure_scenarios(python, root, rank)
        output = root / 'outputs' / 'feedback' / f'scheduled_{rank}'
        output.mkdir(parents=True, exist_ok=True)
        run(python, [
            python, str(runner),
            '--scenarios', str(scenarios),
            '--departures', 'weekday_0800',
            '--levels', '3',
            '--trials', '30',
            '--variants', 'baseline',
            '--output', str(output),
        ], root)

    run(python, [
        python, str(root / 'scripts' / 'plot_alt_centrality_vulnerability.py'),
        '--root', str(root),
        '--which', 'scheduled',
    ], root)
    print('Wrote:', flush=True)
    for rank in args.ranks:
        print(f'  outputs/feedback/scheduled_{rank}/scheduled_summary.csv', flush=True)
        print(f'  outputs/feedback/scheduled_{rank}/scheduled_trials.csv', flush=True)
    print('  outputs/feedback/scheduled_alt_centrality_3pct.csv', flush=True)
    print('  outputs/feedback/scheduled_alt_centrality_3pct.png', flush=True)


if __name__ == '__main__':
    main()
