"""Synthetic What-If API acceptance on a built, verified Hospital/Medical profile."""
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch)
        service = Ward(profile, path)
        baseline = dict(horizonMs=20, pools=[dict(id=1, capacity=1)],
                        jobs=[dict(id=i, arrivalMs=0, steps=[dict(pool=1, durationMs=5)]) for i in (1, 2, 3)])
        variant = {**baseline, 'pools': [dict(id=1, capacity=3)]}
        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            return service(dict(action=action, **kw))
        # No project state is read or created by the new operations.
        before = sorted(str(p.relative_to(path)) for p in path.rglob('*'))
        r = call('process_scenario_run', scenario=baseline)
        assert r['synthetic'] and r['writesToWorkingJournal'] == 0
        assert r['result']['completed'] == 3 and r['result']['meanObservedWaitMs'] == 5
        assert r['result']['pools'][0]['busyMs'] == 15
        kw = dict(baselineScenario=baseline, variantScenario=variant, repeats=10, seed=7)
        c = call('process_scenario_compare', **kw)
        assert c == call('process_scenario_compare', **kw)
        assert c['meanWaitDeltaMs'] == -5 and c['p05WaitDeltaMs'] == -5 and c['p95WaitDeltaMs'] == -5
        assert c['sampleVariant']['meanObservedWaitMs'] == 0 and c['sampleVariant']['completed'] == 3
        assert sorted(str(p.relative_to(path)) for p in path.rglob('*')) == before
        # Refuse wrong role, live origin, malformed input, and unequal population.
        for args in ({**kw, 'role': 'nurse'}, {**kw, 'source': 'pilot'},
                     {**kw, 'variantScenario': {**variant, 'jobs': []}},
                     {**kw, 'variantScenario': {**variant, 'pools': [dict(id=1, capacity=0)]}},
                     {**kw, 'variantScenario': {**variant, 'patientName': 'synthetic'}}):
            try:
                call('process_scenario_compare', **args)
            except ValueError:
                pass
            else:
                raise AssertionError('invalid scenario accepted')
        multi = dict(horizonMs=40,pools=[dict(id=i,capacity=1) for i in range(1,5)],
                     jobs=[dict(id=i,arrivalMs=i-1,retainedPools=[4],
                                steps=[dict(pool=1,durationMs=2),dict(pool=2,durationMs=4,additionalPools=[3]),dict(pool=1,durationMs=3)])
                           for i in (1,2)] + [dict(id=3,arrivalMs=0,steps=[dict(pool=2,durationMs=10)])])
        held = call('process_scenario_run',scenario=multi)['result']
        assert held['completed']==3 and held['meanObservedWaitMs']==8
        bed = next(p for p in held['pools'] if p['id']==4)
        assert bed['busyMs']==26 and bed['occupiedAtEnd']==0
        clipped = call('process_scenario_run',scenario={**multi,'horizonMs':5})['result']
        bed = next(p for p in clipped['pools'] if p['id']==4)
        assert bed['busyMs']==5 and bed['occupiedAtEnd']==1
        assert sorted(str(p.relative_to(path)) for p in path.rglob('*')) == before
        calendar=dict(horizonMs=20,pools=[dict(id=1,capacity=1,calendar=[
            dict(atMs=0,capacity=0),dict(atMs=5,capacity=1),dict(atMs=8,capacity=0),dict(atMs=12,capacity=1)])],
            jobs=[dict(id=1,arrivalMs=0,steps=[dict(pool=1,durationMs=5)]),
                  dict(id=2,arrivalMs=1,steps=[dict(pool=1,durationMs=2)]),
                  dict(id=3,arrivalMs=6,priority=100,steps=[dict(pool=1,durationMs=2)])])
        scheduled=call('process_scenario_run',scenario=calendar)['result']
        pool=scheduled['pools'][0]
        assert scheduled['completed']==3
        assert pool['availableSlotMs']==11 and pool['overCapacitySlotMs']==2
        assert pool['scheduledUtilizationPermille']==636
        assert scheduled['priorityGroups'][1]['priority']==100 and scheduled['priorityGroups'][1]['meanObservedWaitMs']==6
        assert sorted(str(p.relative_to(path)) for p in path.rglob('*')) == before
        print('H11/H12 synthetic pathway, paired comparisons, H11c leases, H12b calendar and isolation PASS')

if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
