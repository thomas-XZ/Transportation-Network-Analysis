#!/usr/bin/env python3
"""Reproduce complete Milestone 3 from prepared inputs; run from any directory."""
from __future__ import annotations

import argparse
from collections import deque
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT / '.venv' / 'matplotlib'))
os.environ.setdefault('MPLBACKEND','Agg')

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from transit_access.routing import Timetable, earliest_arrival, static_arrival, trace_journey


def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def load_schedules(paths, default_date, inventory):
    if not paths:
        raise FileNotFoundError('Missing schedules; follow README setup instructions')
    result=[]
    for path in sorted(paths):
        c=pd.read_csv(path,dtype={'source':str,'target':str,'trip_id':str,'route_id':str,'service_date':str})
        required={'source','target','trip_id','route_id','departure_seconds','arrival_seconds'}
        if not required.issubset(c): raise ValueError(f'Missing columns in {path}')
        times=c[['departure_seconds','arrival_seconds']].to_numpy(float)
        if not np.isfinite(times).all() or (times[:,1]<times[:,0]).any():
            raise ValueError(f'Invalid schedule times in {path}')
        if not c.source.str.split(':').str[0].equals(c.target.str.split(':').str[0]):
            raise ValueError(f'Unexpected cross-feed transit connection in {path}')
        if 'service_date' not in c: c['service_date']=default_date
        # Raw trip IDs are feed-local and can recur on consecutive service days.
        c['trip_key']=c.source.str.split(':').str[0]+'|'+c.service_date+'|'+c.trip_id
        inventory.append(dict(file=str(path.relative_to(ROOT)),rows=len(c),bytes=path.stat().st_size,sha256=sha256(path),
                              zero_duration_rows=int((times[:,1]==times[:,0]).sum())))
        result.append(c)
    return pd.concat(result,ignore_index=True)


def origin_sets(tracts, point_xy, nodes, node_xy, active, radius, speed):
    ids={node:i for i,node in enumerate(nodes)}
    active_ids=np.array([ids[x] for x in sorted(active)],dtype=np.int64)
    tree=cKDTree(node_xy[active_ids])
    result=[]
    for geoid in tracts:
        xy=point_xy[geoid]
        candidates=active_ids[tree.query_ball_point(xy,radius)]
        candidates.sort()
        distance=np.linalg.norm(node_xy[candidates]-xy,axis=1)
        result.append((candidates,distance/speed))
    return result


def mean_weighted(frame, column):
    valid=(frame.total_households>0)&np.isfinite(frame.total_households)&frame[column].notna()
    if not valid.any(): return np.nan
    return float(np.average(frame.loc[valid,column],weights=frame.loc[valid,'total_households']))


def equity_tables(results):
    detail=[]; gaps=[]
    for (city,scenario),group in results.groupby(['city','scenario'],sort=True):
        for variable in ['median_household_income','no_vehicle_pct']:
            valid=group[group[variable].notna()&(group.total_households>0)].sort_values('GEOID').copy()
            # Equal tract-count quintiles; break tied values by sorted GEOID.
            valid['quintile']=pd.qcut(valid[variable].rank(method='first'),5,labels=False)+1
            for q,g in valid.groupby('quintile'):
                detail.append(dict(city=city,scenario=scenario,variable=variable,quintile=int(q),tracts=len(g),
                                   households=float(g.total_households.sum()),min_value=float(g[variable].min()),
                                   max_value=float(g[variable].max()),reachability=mean_weighted(g,'reachability'),
                                   static_reachability=mean_weighted(g,'static_reachability')))
            low=valid[valid.quintile==1]; high=valid[valid.quintile==5]
            lo,hi=mean_weighted(low,'reachability'),mean_weighted(high,'reachability')
            gaps.append(dict(city=city,scenario=scenario,variable=variable,low_quintile=lo,high_quintile=hi,
                             high_minus_low_pp=100*(hi-lo),valid_tracts=len(valid),excluded_tracts=len(group)-len(valid)))
    return pd.DataFrame(detail),pd.DataFrame(gaps)


def validate_witness(network,seeds,seed_times,departure,deadline,city,scenario,geoid):
    times,parents,steps=earliest_arrival(network,seeds,seed_times,deadline,return_path=True)
    # Independent queue-based repeated relaxation (no heap or settled labels).
    reference=np.full(len(network.nodes),np.inf); queue=deque(); queued=set()
    for u,t in zip(seeds,seed_times):
        if t<=deadline and t<reference[u]:
            reference[u]=t
            if u not in queued: queue.append(int(u)); queued.add(int(u))
    while queue:
        u=queue.popleft(); queued.remove(u); updates=[]
        for e in range(network.offsets[u],network.offsets[u+1]):
            if network.departures[e]>=reference[u]: updates.append((int(network.targets[e]),network.arrivals[e]))
        for e in range(network.walk_offsets[u],network.walk_offsets[u+1]):
            updates.append((int(network.walk_targets[e]),reference[u]+network.walk_seconds[e]))
        for v,t in updates:
            if t<=deadline and t<reference[v]:
                reference[v]=t
                if v not in queued: queue.append(v); queued.add(v)
    np.testing.assert_allclose(times,reference,atol=1e-7,rtol=0)
    reached=np.flatnonzero(np.isfinite(times))
    # Check EVERY reached destination's predecessor edge, then save representative
    # full journeys (including transfers where found) for human inspection.
    transit=walking=0
    for v in reached:
        u,e=parents[v],steps[v]
        if u<0:
            assert v in seeds
            assert abs(times[v]-min(t for s,t in zip(seeds,seed_times) if s==v))<1e-7
        elif e>=0:
            c=network.connections.iloc[e]
            assert c['_source']==u and c['_target']==v
            assert times[u] <= c.departure_seconds+1e-7
            assert abs(times[v]-c.arrival_seconds)<1e-7
            transit+=1
        else:
            i=-2-e
            assert network.walk_targets[i]==v
            assert abs(times[u]+network.walk_seconds[i]-times[v])<1e-7
            walking+=1
        assert departure<=times[v]<=deadline+1e-7
    candidates=[]
    for v in sorted(reached,key=lambda x:(-times[x],int(x))):
        legs,root=trace_journey(network,int(v),times,parents,steps)
        trips={leg['trip_key'] for leg in legs if leg['kind']=='transit'}
        if len(trips)>=2:
            candidates.append((int(v),legs,root)); break
    for v in sorted(reached,key=lambda x:(-times[x],int(x)))[:2]:
        if any(x[0]==v for x in candidates): continue
        legs,root=trace_journey(network,int(v),times,parents,steps)
        candidates.append((int(v),legs,root))
    witnesses=[]
    seed_lookup=dict(zip(seeds,seed_times))
    for v,legs,root in candidates:
        witnesses.append(dict(city=city,scenario=scenario,GEOID=geoid,destination=network.nodes[v],
                              departure_seconds=departure,access_stop=network.nodes[root],
                              access_walk_seconds=float(seed_lookup[root]-departure),
                              arrival_seconds=float(times[v]),total_seconds=float(times[v]-departure),legs=legs))
    audit=dict(city=city,scenario=scenario,GEOID=geoid,reached_stops=len(reached),
               transit_predecessors=transit,walk_predecessors=walking,independent_reference_matches=True,passed=True)
    return witnesses,audit


def save_figures(results,summary,equity,geometries,out):
    names={'boston':'Boston','chicago':'Chicago','los_angeles':'Los Angeles','nyc':'New York City','seattle':'Seattle'}
    scenarios=['weekday_0800','weekday_1200','sunday_0000']
    labels=['Weekday 08:00','Weekday 12:00','Sunday 00:00']
    fig,axes=plt.subplots(1,3,figsize=(15,4),sharey=True,layout='constrained')
    for ax,scenario,title in zip(axes,scenarios,labels):
        s=summary[summary.scenario==scenario].sort_values('city'); x=np.arange(len(s))
        ax.bar(x-.18,100*s.household_weighted_reachability,.36,label='Scheduled',color='#156b8a')
        ax.bar(x+.18,100*s.household_weighted_static_reachability,.36,label='Static, no wait',color='#e2a34a')
        ax.set_xticks(x,[names[c] for c in s.city],rotation=30,ha='right'); ax.set_title(title)
        ax.grid(axis='y',alpha=.2)
    axes[0].set_ylabel('Reachable study stops within 45 minutes (%)'); axes[-1].legend()
    fig.suptitle('Household-weighted accessibility, including initial walking')
    fig.savefig(out/'reachability_comparison.png',dpi=180); fig.savefig(out/'reachability_comparison.pdf'); plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4),sharey=True,layout='constrained')
    for ax,var,title in zip(axes,['median_household_income','no_vehicle_pct'],['Income quintiles','No-vehicle share quintiles']):
        for scenario,label in zip(scenarios,labels):
            e=equity[(equity.variable==var)&(equity.scenario==scenario)].sort_values('city')
            ax.plot([names[c] for c in e.city],e.high_minus_low_pp,marker='o',label=label)
        ax.axhline(0,color='gray',linewidth=.8); ax.tick_params(axis='x',rotation=25); ax.set_title(title); ax.grid(alpha=.2)
    axes[0].set_ylabel('Highest minus lowest quintile reachability (percentage points)'); axes[-1].legend()
    fig.savefig(out/'equity_gaps.png',dpi=180); fig.savefig(out/'equity_gaps.pdf'); plt.close(fig)
    plotted_cities=sorted(results.city.unique())
    fig,axes=plt.subplots(1,len(plotted_cities),figsize=(3.8*len(plotted_cities),5),layout='constrained',squeeze=False)
    max_value=float(results[results.scenario=='weekday_0800'].reachability.max()*100)
    for ax,city in zip(axes[0],plotted_cities):
        frame=results[(results.city==city)&(results.scenario=='weekday_0800')]
        g=geometries.merge(frame[['GEOID','reachability']],on='GEOID',validate='one_to_one')
        g['reach_pct']=100*g.reachability
        g.plot(column='reach_pct',ax=ax,vmin=0,vmax=max_value,cmap='YlGnBu',linewidth=0,legend=city==plotted_cities[-1],
               legend_kwds={'label':'Reachable study stops (%)','shrink':.55})
        ax.set_title(names[city]); ax.set_axis_off()
    fig.suptitle('Weekday 08:00: tract reachability within 45 minutes')
    fig.savefig(out/'weekday_0800_tract_maps.png',dpi=180); fig.savefig(out/'weekday_0800_tract_maps.pdf'); plt.close(fig)


def run(config,output,cities=None):
    started=time.perf_counter(); output.mkdir(parents=True,exist_ok=True)
    processed=ROOT/'data'/'processed'; schedules=processed/'schedules'
    if len(list(schedules.glob('*_connections.csv')))!=39 or len(list((schedules/'sunday_midnight').glob('*_connections.csv')))!=13:
        raise ValueError('Expected 39 regular and 13 midnight schedule files')
    cities=config['cities'] if cities is None else cities
    coverage=pd.read_csv(processed/'census_tract_accessibility_coverage.csv',dtype={'GEOID':str,'date':str})
    if coverage.duplicated(['city','date','GEOID']).any(): raise ValueError('Duplicate coverage keys')
    mapping=pd.read_csv(processed/'census_tract_stop_800m.csv',dtype={'GEOID':str,'date':str})
    acs=pd.read_csv(processed/'acs_2024_tracts.csv',dtype={'GEOID':str})
    if acs.GEOID.duplicated().any(): raise ValueError('Duplicate ACS GEOIDs')
    acs.loc[acs.median_household_income<=0,'median_household_income']=np.nan
    invalid=(acs.total_households<=0)|(acs.no_vehicle_households<0)|(acs.no_vehicle_households>acs.total_households)
    acs.loc[invalid|~acs.no_vehicle_pct.between(0,100),'no_vehicle_pct']=np.nan
    geo=gpd.read_file(processed/'census_tracts_2024.gpkg',columns=['GEOID','geometry'])
    geo['GEOID']=geo.GEOID.astype(str)
    tract_points=geo.copy(); tract_points.geometry=tract_points.geometry.representative_point()
    tract_points=tract_points.to_crs(5070)
    point_xy=dict(zip(tract_points.GEOID,np.c_[tract_points.geometry.x,tract_points.geometry.y]))
    stops=pd.read_csv(processed/'normalized_gtfs'/'stops.csv',usecols=['normalized_stop_id','stop_lon','stop_lat'],dtype={'normalized_stop_id':str})
    stops=gpd.GeoDataFrame(stops,geometry=gpd.points_from_xy(stops.stop_lon,stops.stop_lat),crs=4326).to_crs(5070)
    coords=dict(zip(stops.normalized_stop_id,np.c_[stops.geometry.x,stops.geometry.y]))
    records=[]; sensitivity=[]; inventory=[]; input_audit=[]; witnesses=[]; journey_checks=[]; destination_records=[]
    for city in cities:
        print(f'Loading {city}',flush=True)
        weekday=load_schedules(list(schedules.glob(f'{city}_*_20261117_connections.csv')),'20261117',inventory)
        saturday=load_schedules(list(schedules.glob(f'{city}_*_20261121_connections.csv')),'20261121',inventory)
        sunday=load_schedules(list(schedules.glob(f'{city}_*_20261122_connections.csv')),'20261122',inventory)
        midnight=load_schedules(list((schedules/'sunday_midnight').glob(f'{city}_*_midnight_connections.csv')),'20261122',inventory)
        if not ((midnight.departure_seconds>=0)&(midnight.departure_seconds<2700)&(midnight.arrival_seconds<=2700)).all():
            raise ValueError('Midnight schedules are not on a Sunday-relative 45-minute horizon')
        shifted=saturday.copy()
        shifted[['departure_seconds','arrival_seconds']]-=86400
        reconstructed=pd.concat([shifted,sunday],ignore_index=True)
        reconstructed=reconstructed[(reconstructed.departure_seconds>=0)&(reconstructed.departure_seconds<2700)&(reconstructed.arrival_seconds<=2700)]
        keys=['source','target','trip_key','route_id','departure_seconds','arrival_seconds']
        pd.testing.assert_frame_equal(midnight[keys].sort_values(keys).reset_index(drop=True),
                                      reconstructed[keys].sort_values(keys).reset_index(drop=True),check_dtype=False)
        active_by_date={}
        for date in ['20261117','20261122']:
            g=nx.read_graphml(processed/'networks'/f'{city}_{date}_transfer_augmented.graphml')
            active_by_date[date]=set(g)
        midnight_nodes=set(midnight.source)|set(midnight.target)
        allnodes=sorted(set(weekday.source)|set(weekday.target)|set(sunday.source)|set(sunday.target)|midnight_nodes)
        xy=np.array([coords[n] for n in allnodes]); ids={node:i for i,node in enumerate(allnodes)}
        if not np.isfinite(xy).all(): raise ValueError(f'Invalid boarding stop coordinates: {city}')
        destination_records.extend(dict(city=city,stop_node=n) for n in allnodes)
        for scenario in config['scenarios']:
            name,date,departure=scenario['name'],scenario['date'],scenario['departure_seconds']
            deadline=departure+config['budget_seconds']
            source=midnight if name=='sunday_0000' else weekday
            static_source=pd.concat([sunday,midnight],ignore_index=True) if name=='sunday_0000' else weekday
            active=set(active_by_date[date])
            if name=='sunday_0000': active |= midnight_nodes
            connections=source[(source.departure_seconds>=departure)&(source.departure_seconds<=deadline)&(source.arrival_seconds<=deadline)].copy()
            tracts=sorted(coverage[(coverage.city==city)&(coverage.date==date)].GEOID)
            if not tracts: raise ValueError(f'No coverage for {city}, {date}')
            geometric_origins=origin_sets(tracts,point_xy,allnodes,xy,active,config['access_radius_m'],config['walking_speed_mps'])
            baseline=Timetable.build(allnodes,connections,static_source,xy,active,config['transfer_radius_m'],config['walking_speed_mps'])
            wide=Timetable.build(allnodes,connections,static_source,xy,active,config['sensitivity_transfer_radius_m'],config['walking_speed_mps'])
            supplied=mapping[(mapping.city==city)&(mapping.date==date)&mapping.GEOID.isin(tracts)]
            given=set(zip(supplied.GEOID,supplied.stop_node))
            # Preserve the handoff's polygon-buffer 800m membership exactly.
            # A true circle includes a handful of extra near-boundary stops.
            # Only Saturday-night stops absent from Sunday's all-day graph are
            # added at midnight, to avoid losing prepared overnight service.
            extra_nodes=midnight_nodes-active_by_date[date] if name=='sunday_0000' else set()
            base_origins=[]; small_origins=[]
            for geoid,(seeds,costs) in zip(tracts,geometric_origins):
                keep=np.array([(geoid,allnodes[int(i)]) in given or allnodes[int(i)] in extra_nodes for i in seeds],dtype=bool)
                seeds,costs=seeds[keep],costs[keep]
                base_origins.append((seeds,costs))
                small=costs*config['walking_speed_mps']<=config['sensitivity_access_radius_m']
                small_origins.append((seeds[small],costs[small]))
            derived={(geoid,allnodes[int(i)]) for geoid,(seeds,_) in zip(tracts,base_origins) for i in seeds}
            if name!='sunday_0000' and derived!=given:
                raise ValueError(f'800m origin mapping does not reproduce handoff for {city}: {len(derived-given)} extra / {len(given-derived)} missing')
            input_audit.append(dict(city=city,scenario=name,tracts=len(tracts),destinations=len(allnodes),
                                    horizon_connections=len(connections),zero_duration_connections=int((connections.arrival_seconds==connections.departure_seconds).sum()),
                                    transfer_directed_edges=len(baseline.walk_targets),zero_stop_tracts=sum(not len(s) for s,t in base_origins),
                                    supplied_zero_stop_tracts=int((coverage[(coverage.city==city)&(coverage.date==date)].nearby_stop_count==0).sum()),
                                    origin_pairs_added=len(derived-given),origin_pairs_removed=len(given-derived),
                                    saturday_midnight_connections=int((connections.service_date=='20261121').sum())))
            for k,(geoid,(seeds,costs)) in enumerate(zip(tracts,base_origins)):
                seed_times=departure+costs
                dynamic=earliest_arrival(baseline,seeds,seed_times,deadline)
                optimistic=static_arrival(baseline,seeds,seed_times,deadline)
                static=static_arrival(baseline,seeds,seed_times,deadline,weight='median_adjusted')
                dr=np.isfinite(dynamic); sr=np.isfinite(static)
                if np.any(dr&~np.isfinite(optimistic)) or np.any(optimistic[dr]>dynamic[dr]+1e-6):
                    raise AssertionError(f'Static lower bound violated: {city}, {name}, {geoid}')
                records.append(dict(city=city,scenario=name,date=date,departure_seconds=departure,GEOID=geoid,
                                    nearby_stop_count=len(seeds),destination_count=len(allnodes),reachable_stops=int(dr.sum()),
                                    static_reachable_stops=int(sr.sum()),reachability=float(dr.mean()),static_reachability=float(sr.mean()),
                                    optimistic_static_reachability=float(np.isfinite(optimistic).mean())))
                for variant,net,origins in [('access_400m',baseline,small_origins[k]),('transfer_100m',wide,base_origins[k])]:
                    s,c=origins
                    reach=earliest_arrival(net,s,departure+c,deadline)
                    mask=np.isfinite(reach)
                    if variant=='access_400m' and np.any(mask&~dr): raise AssertionError('Access radius monotonicity')
                    if variant=='transfer_100m' and np.any(dr&~mask): raise AssertionError('Transfer radius monotonicity')
                    sensitivity.append(dict(city=city,scenario=name,GEOID=geoid,variant=variant,reachability=float(mask.mean()),nearby_stop_count=len(s)))
                if k%500==0: print(f'  {name}: {k+1}/{len(tracts)} tracts',flush=True)
            # Select tracts with many nearby origin stops for informative journey traces.
            sample=sorted(range(len(tracts)),key=lambda k:(-len(base_origins[k][0]),tracts[k]))[:3]
            for k in sample:
                seeds,costs=base_origins[k]
                w,a=validate_witness(baseline,seeds,departure+costs,departure,deadline,city,name,tracts[k])
                witnesses.extend(w); journey_checks.append(a)
            print(f'Completed {city} {name} ({time.perf_counter()-started:.1f}s elapsed)',flush=True)
    result=pd.DataFrame(records).merge(acs[['GEOID','total_households','median_household_income','no_vehicle_pct']],on='GEOID',how='left',validate='many_to_one')
    if result.duplicated(['city','scenario','GEOID']).any(): raise AssertionError('Duplicate output keys')
    result['static_gap_pp']=100*(result.static_reachability-result.reachability)
    summary=[]
    for (city,scenario),g in result.groupby(['city','scenario']):
        summary.append(dict(city=city,scenario=scenario,tracts=len(g),zero_stop_tracts=int((g.nearby_stop_count==0).sum()),
                            destination_count=int(g.destination_count.iloc[0]),mean_reachability=float(g.reachability.mean()),
                            household_weighted_reachability=mean_weighted(g,'reachability'),
                            household_weighted_static_reachability=mean_weighted(g,'static_reachability'),
                            household_weighted_optimistic_static_reachability=mean_weighted(g,'optimistic_static_reachability'),
                            missing_household_weight_tracts=int((g.total_households.isna()|(g.total_households<=0)).sum()),
                            missing_income_tracts=int(g.median_household_income.isna().sum()),missing_no_vehicle_tracts=int(g.no_vehicle_pct.isna().sum())))
    summary=pd.DataFrame(summary)
    q,gaps=equity_tables(result)
    sens=pd.DataFrame(sensitivity).merge(result[['city','scenario','GEOID','total_households','reachability']].rename(columns={'reachability':'baseline_reachability'}),
                                        on=['city','scenario','GEOID'],validate='many_to_one')
    sens_summary=[]
    for (city,scenario,variant),g in sens.groupby(['city','scenario','variant']):
        sens_summary.append(dict(city=city,scenario=scenario,variant=variant,reachability=mean_weighted(g,'reachability'),
                                 baseline_reachability=mean_weighted(g,'baseline_reachability'),
                                 change_pp=100*(mean_weighted(g,'reachability')-mean_weighted(g,'baseline_reachability'))))
    tables={'tract_reachability':result,'city_summary':summary,'equity_quintiles':q,'equity_gaps':gaps,
            'sensitivity_tracts':sens,'sensitivity_summary':pd.DataFrame(sens_summary),
            'input_audit':pd.DataFrame(input_audit),'schedule_inventory':pd.DataFrame(inventory),
            'journey_validation':pd.DataFrame(journey_checks),'destination_stops':pd.DataFrame(destination_records)}
    for name,frame in tables.items(): frame.to_csv(output/f'{name}.csv',index=False,float_format='%.10g')
    (output/'sample_journeys.json').write_text(json.dumps(witnesses,indent=2)+'\n')
    save_figures(result,summary,gaps,geo,output)
    inputs=[ROOT/'config'/'milestone3.json',ROOT/'requirements.txt',ROOT/'scripts'/'run_milestone3.py',ROOT/'src'/'transit_access'/'routing.py',
            processed/'census_tracts_2024.gpkg',processed/'normalized_gtfs'/'stops.csv',processed/'acs_2024_tracts.csv',
            processed/'census_tract_accessibility_coverage.csv',processed/'census_tract_stop_800m.csv']
    inputs.extend(sorted((processed/'networks').glob('*_transfer_augmented.graphml')))
    manifest=dict(created_utc=datetime.now(timezone.utc).isoformat(),config=config,cities=cities,python=platform.python_version(),
                  packages={p:importlib.metadata.version(p) for p in ['numpy','pandas','networkx','numba','scipy','geopandas','pyogrio','matplotlib']},
                  input_sha256={str(p.relative_to(ROOT)):sha256(p) for p in inputs},
                  schedule_inventory='schedule_inventory.csv',runtime_seconds=time.perf_counter()-started,
                  validation=dict(static_bound_all_tracts=True,access_radius_monotonicity=True,transfer_radius_monotonicity=True,
                                  journey_predecessors_checked=int(pd.DataFrame(journey_checks).reached_stops.sum()),
                                  independent_reference_origins=len(journey_checks),midnight_reconstructed_from_raw_service_days=True,
                                  human_or_external_journey_validation=False))
    (output/'run_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(summary.to_string(index=False),flush=True)
    print(f'Outputs: {output}; total runtime {time.perf_counter()-started:.1f}s',flush=True)
    return result,summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=ROOT/'config'/'milestone3.json')
    parser.add_argument('--output',type=Path,default=ROOT/'outputs'/'milestone3')
    parser.add_argument('--cities',nargs='+',choices=['boston','chicago','los_angeles','nyc','seattle'])
    args=parser.parse_args()
    run(json.loads(args.config.read_text()),args.output,args.cities)
