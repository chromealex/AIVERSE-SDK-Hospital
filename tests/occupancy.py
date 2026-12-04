"""Native bed status, optimistic conflict and persistent placement regression."""
import copy
import json
from pathlib import Path
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

plan=json.loads((root/'examples/ward.json').read_text())
ward=plan['items'][0]
ward.update(w=5000,d=4500)
# A draft may be incomplete; this test isolates occupancy from the shift graph.
bed=next(o for o in plan['items'] if o['kind']=='bed')
plan['items']=[ward]+[dict(bed,id=f'B{i}',code=f'B{i}',x=100+(i%10)*400,y=100+(i//10)*400) for i in range(20)]
with tempfile.TemporaryDirectory() as scratch:
    profile=Path(sys.argv[1]).resolve()
    service=Ward(profile,Path(scratch))
    def call(action,**kw):
        return service(dict(action=action,role='tester',**kw))
    def reject(action,**kw):
        try: call(action,**kw)
        except ValueError: return
        raise AssertionError('Accepted '+action)
    call('save',plan=plan,revision=0)
    result=call('occupancy_read')
    assert result['summary']['unknown']==20 and 'percentTenths' not in result['summary']
    for i in range(20):
        status='occupied' if i<14 else 'closed' if i==14 else 'free'
        args=dict(id=f'B{i}',status=status,revision=1,occupancyRevision=result['revision'],commandId=f'cmd{i}')
        result=call('occupancy_set',**args)
    assert result['summary']==dict(total=20,occupied=14,closed=1,free=5,unknown=0,capacity=19,percentTenths=737)
    assert call('occupancy_set',**args)['duplicate']
    reject('occupancy_set',**dict(args,status='closed'))
    reject('occupancy_set',**dict(args,commandId='stale'))
    reject('occupancy_set',id='B0',status='closed',revision=1,occupancyRevision=result['revision'],commandId='close')
    bad=copy.deepcopy(plan)
    bad['items']=[o for o in bad['items'] if o['id']!='B0']
    reject('save',plan=bad,revision=1)
    bad=copy.deepcopy(plan)
    next(o for o in bad['items'] if o['id']=='B0')['x']=4999
    reject('save',plan=bad,revision=1)
    renamed=copy.deepcopy(plan)
    next(o for o in renamed['items'] if o['id']=='B0')['code']='RENAMED'
    call('save',plan=renamed,revision=1)
    result=Ward(profile,Path(scratch))(dict(action='occupancy_read'))
    assert result['beds']['B0']['status']=='occupied' and result['summary']['percentTenths']==737
    for i in range(14):
        result=call('occupancy_set',id=f'B{i}',status='free',revision=2,occupancyRevision=result['revision'],commandId=f'discharge{i}')
    call('save',plan=dict(renamed,items=[ward]),revision=2)
    assert call('occupancy_read')['summary']==dict(total=0,free=0,occupied=0,closed=0,unknown=0,capacity=0)
    print('H02 occupancy: 73.7%, unknown/zero fund, stable ID, stale and duplicate commands, discharge')
