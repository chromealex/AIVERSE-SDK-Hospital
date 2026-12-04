"""Synthetic H02 campus validation and route regression."""
import copy
import json
from pathlib import Path
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

ward=json.loads((root/'examples/ward.json').read_text())
plan=copy.deepcopy(ward)
plan.update(buildings=[dict(id='B2',name='East')],departments=[dict(id='D1',building='B2',name='Diagnostics')],levels=[dict(building='B2',level=2)])
for o in ward['items']:
    new=dict(o,building='B2',id=o['id']+'-B2',code=o['code']+'-B2')
    if new['kind']=='room':
        new['departmentId']='D1'
    plan['items'].append(new)
for o in plan['items']:
    if o['kind']=='room' and o['use']=='hall':
        o['passageId']='P1'
with tempfile.TemporaryDirectory() as scratch:
    profile=Path(sys.argv[1]).resolve()
    service=Ward(profile,Path(scratch))
    def call(action,**kw):
        return service(dict(action=action,role='tester',**kw))
    def issues(p):
        return call('validate',plan=p)['issues']
    assert not issues(plan)
    disconnected=copy.deepcopy(plan)
    for o in disconnected['items']:
        o.pop('passageId',None)
    assert any('Нет прохода' in e['message'] for e in issues(disconnected))
    for key,value in [('building','UNKNOWN'),('departmentId','UNKNOWN')]:
        bad=copy.deepcopy(plan)
        next(o for o in bad['items'] if o['id']=='R204-B2')[key]=value
        try:
            issues(bad)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid reference '+key)
    assert call('save',plan=plan,revision=0)['draft']['plan']==plan
    assert Ward(profile,Path(scratch))(dict(action='read',role='tester'))['draft']['plan']==plan
    state=call('start',plan=plan,revision=1)['state']
    assert len(state['links'])==3,state['links']
    passage=[e for e in state['links'] if e.get('passageId')=='P1']
    assert len(passage)==1 and {passage[0]['from'],passage[0]['to']}=={'C1','C1-B2'},passage
    state=call('move',run=1,id='Badge',zone='C1-B2',commandId='campus-move')['state']
    assert state['devices']['Badge']['truth']=='C1-B2'
    print('H02 campus: isolated coordinates, explicit passage, persistence and movement')
