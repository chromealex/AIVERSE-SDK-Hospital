"""H11b acceptance: immutable published geometry, closures, explicit revisions, no journal changes."""
import copy
import json
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            return service(dict(action=action, **kw))
        def reject(message, action, **kw):
            try:
                call(action, **kw)
            except ValueError as exc:
                assert message in str(exc), str(exc)
            else:
                raise AssertionError('Expected rejection: '+message)
        plan = json.loads((root / 'examples/ward.json').read_text())
        call('save', plan=plan, revision=0)
        call('layout_publish', revision=1, publishedRevision=0)
        ctx = call('process_layout_context')
        assert ctx['publishedRevision'] == 1
        assert {r['id'] for r in ctx['rooms']} == {'R204','C1'}
        base = dict(horizonMs=3600000, pools=[dict(id=1,capacity=1),dict(id=2,capacity=1)],
                    jobs=[dict(id=1,arrivalMs=0,steps=[dict(pool=1,durationMs=1000),dict(pool=2,durationMs=1000)])])
        variant = copy.deepcopy(base)
        kw = dict(publishedRevision=1, flowRevision=ctx['flowRevision'], repeats=3,
                  baselineScenario=base, variantScenario=variant,
                  poolRooms=[dict(pool=1,roomId='R204'),dict(pool=2,roomId='C1')], mode='walk')
        expected = call('flow_route', plan=plan, **{'from':'R204','to':'C1'}, mode='walk', flow='patient')
        assert expected['reachable'] and expected['seconds'] > 0
        # The route becomes an unlimited-capacity latency step.
        before = call('flow_read')
        result = call('process_layout_compare', **kw)
        assert result == call('process_layout_compare', **kw)
        assert result['travelLegs'][0]['durationMs'] == expected['seconds'] * 1000
        assert result['sampleBaseline']['completed'] == 1
        pool = next(p for p in result['sampleBaseline']['pools'] if p['id']==result['travelPoolId'])
        assert pool['busyMs'] == expected['seconds'] * 1000 and pool['maxQueue'] == 0
        assert result['meanWaitDeltaMs'] == 0 and result['writesToWorkingJournal'] == 0
        assert call('flow_read') == before
        # A newer draft is not silently selected.
        changed = copy.deepcopy(plan)
        next(o for o in changed['items'] if o['id']=='R204')['name'] = 'Draft only'
        call('save',plan=changed,revision=1)
        assert call('process_layout_compare',**kw) == result
        call('layout_publish',revision=2,publishedRevision=1)
        reject('Published layout changed','process_layout_compare',**kw)
        kw['publishedRevision']=2
        call('flow_close', connector=expected['steps'][0]['via'], reason='test', commandId='close-route')
        reject('Flow rules changed','process_layout_compare',**kw)
        kw['flowRevision']=call('process_layout_context')['flowRevision']
        reject('No permitted route','process_layout_compare',**kw)
        reject('Coordinator required','process_layout_compare',role='observer',**kw)
        print('H11b published layout, route latency, stale snapshot, closure and read-only PASS')

if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
