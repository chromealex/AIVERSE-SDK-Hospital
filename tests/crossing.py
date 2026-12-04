"""Exercise the same synthetic door walk on independent native profiles."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from headless import Ward

profile=Path(sys.argv[1]).resolve()
plan=json.loads((root/'examples/ward.json').read_text())
cross=dict(id='Badge', path=['R204','C1'], door='DOOR-1')
trace=[]
with tempfile.TemporaryDirectory() as project:
    service=Ward(profile,Path(project))
    serial=0
    def call(action,role='tester',**args):
        global serial
        serial+=1
        return service(dict(action=action,role=role,commandId=str(serial),run=1,**args))['state']['devices']['Badge']
    def rejected(**args):
        try:
            call('route',**args)
        except ValueError:
            return
        raise AssertionError('Unexpectedly accepted '+str(args))
    call('start',revision=0,plan=plan)
    rejected(**{**cross,'door':'DOOR-2'})
    rejected(**{**cross,'path':['R204']})
    rejected(**cross,role='coordinator')
    b=call('route',**cross)
    for t in range(21):
        if t:b=call('step',seconds=1)
        w=b['walk']
        assert w['elapsed']==t and w['level']==1
        assert w['gate']==dict(x=370,y=450)
        assert b['truth']==('R204' if 5<=t<15 else 'C1')
        assert b.get('current')==('C1' if t<5 or t==20 else 'R204' if 10<=t<15 else None)
        assert w['point']['x']==370 and 290<=w['point']['y']<585
        if t in [5,15]:assert w['point']==w['gate']
        if t==8:
            service=Ward(profile,Path(project))
            assert call('read')==b==call('replay')
        for role in ('coordinator','observer'):
            masked=call('read',role=role)
            assert not set(masked).intersection({'walk','truth','route','due'})
        trace.append([b['truth'],b.get('current'),w['point']])
    assert trace[0][2]==trace[-1][2] and trace[0][2]!=trace[10][2]
    assert call('replay')==b
    for hub in ('HUB-1','HUB-2'):
        service(dict(action='event',role='tester',run=1,event=dict(
            schema=1,siteId='demo',source='demo',entity='device',id=hub,type='device.health',
            version=1,eventId=hub+'-down',occurredAt='2026-01-01T00:00:20Z',
            value=dict(online=False,battery=91))))
    call('route',**cross)
    offline=call('step',seconds=10)
    assert offline['truth']=='R204' and offline['current']=='C1' and offline['last']==20
    assert call('replay')==offline
    assert 'current' not in call('step',seconds=10)
    call('route',**cross)
    call('step',seconds=3)
    assert 'walk' not in call('duty',enabled=False)
    call('duty',enabled=True)
    call('route',**cross)
    assert 'walk' not in call('revoke',id='Badge')
    assert call('replay')==call('read')
print('21 native positions, role filters, replay, restart, duty and revoke passed')
print('Crossing SHA256',hashlib.sha256(json.dumps(trace,sort_keys=True).encode()).hexdigest())
