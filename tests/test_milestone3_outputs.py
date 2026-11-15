"""Scientific invariants and coverage of the saved analysis, after the full run."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs'/'milestone3'
pytestmark=pytest.mark.skipif(not (OUT/'run_manifest.json').exists(),reason='Run scripts/run_milestone3.py first')


def test_complete_population_and_fixed_destinations():
    r=pd.read_csv(OUT/'tract_reachability.csv',dtype={'GEOID':str,'date':str})
    c=pd.read_csv(ROOT/'data'/'processed'/'census_tract_accessibility_coverage.csv',dtype={'GEOID':str,'date':str})
    for scenario,date in [('weekday_0800','20261117'),('weekday_1200','20261117'),('sunday_0000','20261122')]:
        a=r[r.scenario==scenario]
        assert set(zip(a.city,a.GEOID))==set(zip(c[c.date==date].city,c[c.date==date].GEOID))
        assert len(a)==4603
    assert len(r)==13809 and not r.duplicated(['city','scenario','GEOID']).any()
    assert (r.groupby('city').destination_count.nunique()==1).all()
    assert r.reachability.between(0,1).all()
    assert (r.loc[r.nearby_stop_count==0,'reachable_stops']==0).all()
    assert (r.optimistic_static_reachability+1e-9>=r.reachability).all()


def test_midnight_audits_and_journey_traces():
    i=pd.read_csv(OUT/'schedule_inventory.csv')
    assert len(i)==52 and i.file.nunique()==52
    regular=i.loc[~i.file.str.contains('sunday_midnight')]
    assert len(regular)==39 and (regular.rows>0).all()
    for date in ['20261117','20261121','20261122']:
        assert regular.file.str.contains(date).sum()==13
    assert i.loc[i.file.str.contains('sunday_midnight'),'rows'].sum()==65004
    audit=pd.read_csv(OUT/'journey_validation.csv')
    assert len(audit)==45 and audit.passed.all() and audit.independent_reference_matches.all()
    traces=json.loads((OUT/'sample_journeys.json').read_text())
    assert traces
    for t in traces:
        now=t['departure_seconds']+t['access_walk_seconds']
        for leg in t['legs']:
            assert leg['departure']+1e-6>=now
            assert leg['arrival']>=leg['departure']
            now=leg['arrival']
        assert abs(now-t['arrival_seconds'])<1e-6
        assert t['total_seconds']<=2700+1e-6


def test_sensitivity_monotonicity_and_equity_weights():
    s=pd.read_csv(OUT/'sensitivity_tracts.csv')
    assert len(s)==27618
    assert (s[s.variant=='access_400m'].reachability<=s[s.variant=='access_400m'].baseline_reachability+1e-9).all()
    assert (s[s.variant=='transfer_100m'].reachability+1e-9>=s[s.variant=='transfer_100m'].baseline_reachability).all()
    q=pd.read_csv(OUT/'equity_quintiles.csv')
    assert len(q)==150 and (q.households>0).all()
    assert q.reachability.between(0,1).all()
