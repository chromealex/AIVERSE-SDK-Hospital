"""Synthetic What-If API acceptance on a built, verified Hospital/Medical profile."""
from pathlib import Path
import sys
import tempfile
import json
import sqlite3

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
        print('H11/H12 synthetic pathway, paired comparisons, isolation and validation PASS')

if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
