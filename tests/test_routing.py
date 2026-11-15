"""Independent schedule checks, including a time-expanded reference graph."""
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from transit_access.routing import Timetable, earliest_arrival, static_arrival, trace_journey


def timetable(rows, xy=None, radius=0):
    c = pd.DataFrame(rows, columns=['source', 'target', 'departure_seconds', 'arrival_seconds'])
    nodes = sorted(set(c.source) | set(c.target))
    if xy is None:
        xy = np.c_[np.arange(len(nodes))*1000, np.zeros(len(nodes))]
    return Timetable.build(nodes, c, c, xy, transfer_radius_m=radius)


def test_waiting_overtaking_missed_transfer_and_deadline():
    n = timetable([('A','B',10,20), ('A','B',15,18), ('B','C',17,19),
                   ('B','C',18,25), ('C','D',26,40)])
    t = earliest_arrival(n, [0], [11.0], 30)
    assert t[1] == 18  # later departure overtakes earlier service
    assert t[2] == 25  # 17-second departure cannot be caught
    assert np.isinf(t[3])
    assert static_arrival(n,[0],[11.0],30)[2] <= t[2]


def test_zero_duration_chain_in_reverse_row_order():
    n = timetable([('C','D',10,10), ('B','C',10,10), ('A','B',10,10)])
    assert np.all(earliest_arrival(n,[0],[10.0],10) == 10)


def test_walk_access_cost_and_infeasible_connection():
    n = timetable([('A','B',10,20), ('C','D',23,30)],
                  xy=np.array([[0,0],[1000,0],[1007,0],[2000,0]]),radius=10)
    assert np.isinf(earliest_arrival(n,[0],[0.0],100)[3])  # five-second walk misses 23
    t = earliest_arrival(n,[0],[0.0],100,return_path=True)
    legs, root = trace_journey(n,2,*t)
    assert root == 0 and legs[-1]['kind'] == 'walk'
    assert legs[-1]['arrival'] == 25
    assert np.isinf(earliest_arrival(n,[],[],100)).all()


def test_midnight_common_timescale_and_stop_removal():
    n = timetable([('A','B',30,120),('B','C',180,300)])
    assert earliest_arrival(n,[0],[0.0],2700)[2] == 300
    assert np.isinf(earliest_arrival(n,[0],[0.0],2700,removed_stops=[1])[2])
    assert np.isinf(static_arrival(n,[0],[0.0],2700,removed_stops=[1])[2])


@pytest.mark.parametrize('seed',range(12))
def test_random_timetables_against_time_expanded_reference(seed):
    rng=np.random.default_rng(seed)
    rows=[]
    for _ in range(70):
        u,v=rng.choice(7,size=2,replace=False)
        d=int(rng.integers(0,60)); a=d+int(rng.integers(0,15))
        rows.append((str(u),str(v),d,a))
    n=timetable(rows)
    g=nx.DiGraph()
    # Event graph uses waiting edges and fixed connection edges, independent of
    # the stop-label algorithm under test. Zero-duration cycles are legitimate.
    for u in n.nodes:
        for t in range(75): g.add_node((u,t))
        for t in range(74): g.add_edge((u,t),(u,t+1))
    for u,v,d,a in rows: g.add_edge((u,d),(v,a))
    reached=nx.descendants(g,('0',0)) | {('0',0)}
    expected=np.array([min([t for u,t in reached if u==v and t<=60],default=np.inf) for v in n.nodes])
    actual=earliest_arrival(n,[n.nodes.index('0')],[0.0],60)
    np.testing.assert_array_equal(actual,expected)


def test_invalid_times_fail_loudly():
    with pytest.raises(ValueError,match='Invalid scheduled times'):
        timetable([('A','B',20,10)])
