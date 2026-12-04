"""H02 named shafts, independent floors and schema-1 round trip (synthetic data)."""
import copy
import json
from pathlib import Path
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

ward=json.loads((root/'examples/ward.json').read_text())
plan=dict(ward,levels=[{'level':n} for n in (1,2,3,4)],items=[])
for level in (1,2,3):
    for original in ward['items']:
        o=dict(original,level=level,id=original['id']+'-F'+str(level),code=original['code']+'-F'+str(level))
        if o['kind']=='room':
            o.update(connector='lift',connectorId='A' if o['use']=='hall' else 'B')
        plan['items'].append(o)

with tempfile.TemporaryDirectory() as scratch:
    profile=Path(sys.argv[1]).resolve()
    service=Ward(profile,Path(scratch))
    def call(action,**kw):
        return service(dict(action=action,role='tester',**kw))
    def issues(p):
        return call('validate',plan=p)['issues']
    assert not issues(plan)
    assert call('save',plan=plan,revision=0)['draft']['plan']==plan
    assert Ward(profile,Path(scratch))(dict(action='read',role='tester'))['draft']['plan']==plan
    state=call('start',plan=plan,revision=1)['state']
    links=[e for e in state['links'] if e.get('connectorId')]
    assert len(links)==4,links
    for shaft in ('A','B'):
        edges=[e for e in links if e['connectorId']==shaft]
        assert len(edges)==2 and edges[0]['to']==edges[1]['from'],edges
    bad=copy.deepcopy(plan)
    next(o for o in bad['items'] if o['id']=='R204-F2')['connectorId']='A'
    assert any('связь' in e['message'] for e in issues(bad))
    bad=copy.deepcopy(plan)
    for o in bad['items']:
        if o.get('connectorId')=='A':
            o['connector']='stairs'
            if o['level']==2:
                o.pop('connector')
                o.pop('connectorId')
    assert any('связь' in e['message'] for e in issues(bad))
    for levels in ([{'level':32}],[{'level':2},{'level':2}]):
        try:
            issues(dict(plan,levels=levels))
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid level metadata accepted')
    print('H02: multiple shafts, three populated floors, empty floor, draft round trip')
