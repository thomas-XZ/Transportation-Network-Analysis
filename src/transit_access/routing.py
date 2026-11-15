"""Earliest-arrival routing with waiting and walking, including midnight service.

The timetable holds original scheduled seconds on ONE common time scale.
At a stop, passengers can wait for any connection departing at or after arrival.
No extra boarding penalty is imposed; walking between distinct nearby stops
costs distance / speed (at least one second). Onboard scheduled dwell is thus
preserved. Trip IDs must be qualified by feed and service date by the loader.
"""

from dataclasses import dataclass
import heapq

import numpy as np
import pandas as pd
from numba import njit
from scipy.spatial import cKDTree


@njit(cache=True)
def _temporal(n, offsets, targets, departures, arrivals, walk_offsets,
              walk_targets, walk_seconds, seeds, seed_times, deadline, removed):
    """Label-setting search; all feasible departures are considered, not just first."""
    times = np.full(n, np.inf)
    parents = np.full(n, -1, dtype=np.int64)
    steps = np.full(n, -1, dtype=np.int64)
    heap = [(0.0, -1)]
    heap.pop()
    for k in range(len(seeds)):
        u, t = seeds[k], seed_times[k]
        if not removed[u] and t <= deadline and t < times[u]:
            times[u] = t
            heapq.heappush(heap, (t, u))
    while heap:
        t, u = heapq.heappop(heap)
        if t > times[u]:
            continue
        # Feasible zero-duration chains are independent of file row ordering.
        start, end = offsets[u], offsets[u + 1]
        lo, hi = start, end
        while lo < hi:
            mid = (lo + hi) // 2
            if departures[mid] < t:
                lo = mid + 1
            else:
                hi = mid
        for e in range(lo, end):
            v, arrival = targets[e], arrivals[e]
            if not removed[v] and arrival <= deadline and arrival < times[v]:
                times[v] = arrival
                parents[v], steps[v] = u, e
                heapq.heappush(heap, (arrival, v))
        for e in range(walk_offsets[u], walk_offsets[u + 1]):
            v = walk_targets[e]
            arrival = t + walk_seconds[e]
            if not removed[v] and arrival <= deadline and arrival < times[v]:
                times[v] = arrival
                parents[v], steps[v] = u, -2 - e
                heapq.heappush(heap, (arrival, v))
    return times, parents, steps


@njit(cache=True)
def _static(n, offsets, targets, costs, seeds, seed_times, deadline, removed):
    times = np.full(n, np.inf)
    heap = [(0.0, -1)]
    heap.pop()
    for k in range(len(seeds)):
        u, t = seeds[k], seed_times[k]
        if not removed[u] and t <= deadline and t < times[u]:
            times[u] = t
            heapq.heappush(heap, (t, u))
    while heap:
        t, u = heapq.heappop(heap)
        if t > times[u]:
            continue
        for e in range(offsets[u], offsets[u + 1]):
            v = targets[e]
            arrival = t + costs[e]
            if not removed[v] and arrival <= deadline and arrival < times[v]:
                times[v] = arrival
                heapq.heappush(heap, (arrival, v))
    return times


def _offsets(source, n):
    return np.r_[0, np.cumsum(np.bincount(source, minlength=n))].astype(np.int64)


@dataclass
class Timetable:
    """Prepared one-city, one-departure network with a fixed destination universe."""

    nodes: list[str]
    connections: pd.DataFrame
    offsets: np.ndarray
    targets: np.ndarray
    departures: np.ndarray
    arrivals: np.ndarray
    walk_offsets: np.ndarray
    walk_targets: np.ndarray
    walk_seconds: np.ndarray
    static_offsets: np.ndarray
    static_targets: np.ndarray
    static_costs: np.ndarray
    median_offsets: np.ndarray
    median_targets: np.ndarray
    median_costs: np.ndarray

    @classmethod
    def build(cls, nodes, connections, static_connections, xy,
              active_nodes=None, transfer_radius_m=50.0, walking_speed_mps=1.4):
        if transfer_radius_m < 0 or walking_speed_mps <= 0:
            raise ValueError("Walking radius must be nonnegative and speed positive")
        if len(set(nodes)) != len(nodes):
            raise ValueError("Duplicate node IDs")
        n = len(nodes)
        ids = {name: i for i, name in enumerate(nodes)}
        c = connections.copy()
        for df in [c, static_connections]:
            if not df['source'].isin(ids).all() or not df['target'].isin(ids).all():
                raise ValueError("Connection endpoint outside node universe")
            t = df[['departure_seconds', 'arrival_seconds']].to_numpy(float)
            if not np.isfinite(t).all() or (t[:, 1] < t[:, 0]).any():
                raise ValueError("Invalid scheduled times")
        c['_source'] = c['source'].map(ids)
        c['_target'] = c['target'].map(ids)
        c = c.sort_values(['_source', 'departure_seconds', 'arrival_seconds'], kind='stable').reset_index(drop=True)
        active = np.array([ids[x] for x in (nodes if active_nodes is None else sorted(active_nodes))], dtype=np.int64)
        walks = []
        if len(active):
            coordinates = np.asarray(xy, float)[active]
            if not np.isfinite(coordinates).all():
                raise ValueError("Nonfinite active-stop coordinates")
            for i, j in sorted(cKDTree(coordinates).query_pairs(transfer_radius_m)):
                u, v = active[i], active[j]
                cost = max(1.0, float(np.linalg.norm(coordinates[i] - coordinates[j])) / walking_speed_mps)
                walks.extend([(u, v, cost), (v, u, cost)])
        walks.sort()
        ws = np.array([r[0] for r in walks], dtype=np.int64)
        wt = np.array([r[1] for r in walks], dtype=np.int64)
        wc = np.array([r[2] for r in walks], dtype=float)
        # Optimistic static baseline: minimum scheduled time per directed edge.
        # Every scheduled journey has a corresponding static path no slower.
        s = static_connections[['source', 'target', 'departure_seconds', 'arrival_seconds']].copy()
        s['cost'] = s.arrival_seconds - s.departure_seconds
        edges = [(ids[u], ids[v], float(cost)) for (u, v), cost in s.groupby(['source', 'target'])['cost'].min().items()]
        edges.extend(walks)
        reduced = {}
        for u, v, cost in edges:
            reduced[u, v] = min(cost, reduced.get((u, v), np.inf))
        keys = sorted(reduced)
        ss = np.array([u for u, v in keys], dtype=np.int64)
        st = np.array([v for u, v in keys], dtype=np.int64)
        sc = np.array([reduced[k] for k in keys], dtype=float)
        s['cost'] = (static_connections['adjusted_travel_time_seconds'].to_numpy(float)
                     if 'adjusted_travel_time_seconds' in static_connections
                     else (s.arrival_seconds-s.departure_seconds).to_numpy(float))
        if not np.isfinite(s.cost).all() or (s.cost<0).any():
            raise ValueError('Invalid adjusted static travel times')
        med = {(ids[u],ids[v]):float(cost) for (u,v),cost in s.groupby(['source','target']).cost.median().items()}
        for u,v,cost in walks: med[u,v]=min(cost,med.get((u,v),np.inf))
        mk=sorted(med)
        ms=np.array([u for u,v in mk],dtype=np.int64)
        mt=np.array([v for u,v in mk],dtype=np.int64)
        mc=np.array([med[k] for k in mk],dtype=float)
        return cls(list(nodes), c, _offsets(c['_source'].to_numpy(np.int64), n),
                   c['_target'].to_numpy(np.int64), c.departure_seconds.to_numpy(float),
                   c.arrival_seconds.to_numpy(float), _offsets(ws, n), wt, wc,
                   _offsets(ss, n), st, sc, _offsets(ms,n),mt,mc)


def _inputs(network, seeds, seed_times, removed_stops):
    seeds = np.asarray(seeds, np.int64)
    seed_times = np.asarray(seed_times, float)
    if seeds.ndim != 1 or seed_times.ndim != 1 or len(seeds) != len(seed_times):
        raise ValueError("One finite time is required for each seed")
    if not np.isfinite(seed_times).all() or (seeds < 0).any() or (seeds >= len(network.nodes)).any():
        raise ValueError("Invalid seed IDs or times")
    removed = np.zeros(len(network.nodes), dtype=np.bool_)
    if removed_stops is not None:
        for i in removed_stops:
            if i < 0 or i >= len(network.nodes):
                raise ValueError("Invalid removed-stop ID")
            removed[i] = True
    return seeds, seed_times, removed


def earliest_arrival(network, seeds, seed_times, deadline, removed_stops=None, return_path=False):
    """Absolute earliest arrival seconds; inf means unreachable by deadline.

    Seeds are integer indices in network.nodes. Include access walking in seed
    times. Removing a stop disables boarding, alighting, walking, and traversal
    through that stop. The caller keeps baseline destinations for loss estimates.
    """
    seeds, seed_times, removed = _inputs(network, seeds, seed_times, removed_stops)
    result = _temporal(len(network.nodes), network.offsets, network.targets,
                       network.departures, network.arrivals, network.walk_offsets,
                       network.walk_targets, network.walk_seconds, seeds, seed_times,
                       float(deadline), removed)
    return result if return_path else result[0]


def static_arrival(network, seeds, seed_times, deadline, removed_stops=None, weight='minimum_scheduled'):
    """No-wait shortest paths using minimum scheduled or median adjusted times.

    Only minimum_scheduled is guaranteed to bound earliest scheduled arrival.
    Median adjusted times provide the main, less extreme structural comparison.
    """
    seeds, seed_times, removed = _inputs(network, seeds, seed_times, removed_stops)
    if weight=='minimum_scheduled':
        offsets,targets,costs=network.static_offsets,network.static_targets,network.static_costs
    elif weight=='median_adjusted':
        offsets,targets,costs=network.median_offsets,network.median_targets,network.median_costs
    else:
        raise ValueError('Unknown static weighting rule')
    return _static(len(network.nodes), offsets, targets, costs, seeds, seed_times, float(deadline), removed)


def trace_journey(network, target, times, parents, steps):
    """Return chronological legs for an earliest-arrival witness journey."""
    legs, seen = [], set()
    v = int(target)
    while parents[v] >= 0:
        if v in seen:
            raise ValueError("Cyclic predecessor chain")
        seen.add(v)
        u, e = int(parents[v]), int(steps[v])
        if e >= 0:
            row = network.connections.iloc[e]
            legs.append(dict(kind='transit', source=network.nodes[u], target=network.nodes[v],
                             departure=float(row.departure_seconds), arrival=float(row.arrival_seconds),
                             wait_seconds=float(row.departure_seconds - times[u]),
                             trip_key=str(row.get('trip_key', '')), route_id=str(row.get('route_id', ''))))
        else:
            cost = float(network.walk_seconds[-2-e])
            legs.append(dict(kind='walk', source=network.nodes[u], target=network.nodes[v],
                             departure=float(times[u]), arrival=float(times[u]+cost), wait_seconds=0.0,
                             trip_key='', route_id=''))
        v = u
    return list(reversed(legs)), v
