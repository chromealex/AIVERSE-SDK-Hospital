"""H13b full-profile acceptance using the real published plan and Flow router."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)
        service=Ward(profile,path)
        def call(action,**kw):
            kw.setdefault('role','tester')
            return service(dict(action=action,**kw))
        def reject(message,action,**kw):
            try:
                call(action,**kw)
            except ValueError as exc:
                assert message in str(exc),str(exc)
            else:
                raise AssertionError('Expected rejection: '+message)
        def documents():
            with sqlite3.connect(path/'.hospital-demo/foundation.sqlite') as db:
                return db.execute('SELECT id,data FROM documents ORDER BY id').fetchall()
        plan=json.loads((root/'examples/ward.json').read_text())
        call('save',plan=plan,revision=0)
        call('layout_publish',revision=1,publishedRevision=0)
        ctx=call('process_layout_context')
        expected=call('flow_route',plan=plan,**{'from':'R204','to':'C1'},mode='walk',flow='patient')
        assert expected['reachable'] and expected['seconds']>0
        scenario=dict(horizonMs=3600000,pools=[dict(id=1,capacity=1),dict(id=2,capacity=1)],
                      jobs=[dict(id=1,arrivalMs=0,steps=[dict(pool=1,durationMs=1000,jitterMs=100),
                                                       dict(pool=2,durationMs=1000,jitterMs=100)])])
        request=dict(publishedRevision=1,flowRevision=ctx['flowRevision'],mode='walk',scenario=scenario,
                     choices=[dict(pool=2,options=[dict(id=1,capacity=1,cost=0)])],
                     limits=dict(budget=20,fixedCost=0,minCompleted=1,maxMeanWaitMs=0,maxGroupMeanWaitMs=0,
                                 maxMeanElapsedMs=3600000,repeats=5,top=5,seed=7,objective='lowestElapsed'),
                     placements=[dict(id=1,cost=0,poolRooms=[dict(pool=1,roomId='R204'),dict(pool=2,roomId='C1')]),
                                 dict(id=2,cost=10,poolRooms=[dict(pool=1,roomId='R204'),dict(pool=2,roomId='R204')])])
        before=documents()
        r=call('process_layout_optimize',**request)
        assert r==call('process_layout_optimize',**request)
        assert r['combinations']==2 and r['feasible']==2 and r['routeRejected']==0
        assert r['ranked'][0]['placementId']==2 and r['ranked'][0]['cost']==10
        assert r['ranked'][1]['meanElapsedMs']-r['ranked'][0]['meanElapsedMs']==expected['seconds']*1000
        assert r['placements'][0]['meanPlannedTravelMs']==expected['seconds']*1000
        assert r['writesToWorkingJournal']==0 and documents()==before
        # Closing the actual route rejects only its placement, after refresh.
        call('flow_close',connector=expected['steps'][0]['via'],reason='test',commandId='close-spatial')
        reject('Flow rules changed','process_layout_optimize',**request)
        request['flowRevision']=call('process_layout_context')['flowRevision']
        before=documents()
        r=call('process_layout_optimize',**request)
        assert r['routeRejected']==1 and r['evaluated']==1 and r['feasible']==1
        assert r['ranked'][0]['placementId']==2 and documents()==before
        bad=copy.deepcopy(request); bad['publishedRevision']=2
        reject('Published layout changed','process_layout_optimize',**bad)
        reject('Coordinator required','process_layout_optimize',role='observer',**request)
        print('H13b real Flow router, placements, stable samples, revisions and isolation PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
