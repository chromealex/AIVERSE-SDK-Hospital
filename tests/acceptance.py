"""Synthetic Foundation scenarios. Each run uses its own disposable project."""
from pathlib import Path
import concurrent.futures
import hashlib
import copy
import datetime
import json
import os
import sqlite3
import sys
import tempfile
import time
import statistics
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

profile=Path(sys.argv[1]).resolve()
temp=tempfile.TemporaryDirectory()
project=Path(temp.name)
service=Ward(profile,project)
fixture=json.loads((root/'examples/ward.json').read_text())
mini=json.loads((root/'examples/mini.json').read_text())
serial=0
timings=[]
def call(action,**kw):
    global serial
    serial+=1
    start=time.perf_counter()
    result=service(dict({'action':action,'role':'tester','commandId':str(serial),'run':1},**kw))
    timings.append((time.perf_counter()-start)*1000)
    return result

def expect(msg,fn,*args,**kw):
    try:fn(*args,**kw)
    except ValueError as e:
        assert msg.lower() in str(e).lower(),(msg,str(e))
        return
    raise AssertionError(msg)

def event(id,kind,version,at,value,**kw):
    stamp=datetime.datetime(2026,1,1,tzinfo=datetime.timezone.utc)+datetime.timedelta(seconds=at)
    return dict(dict(schema=1,siteId='demo',source='demo',entity='device',id=id,type=kind,
                     version=version,eventId=f'{id}-{kind}-{version}',occurredAt=stamp.strftime('%Y-%m-%dT%H:%M:%SZ'),value=value),**kw)
def send(e):return service(dict(action='event',event=e,role='tester',run=1))
def read():return call('read')['state']
def badge():return read()['devices']['Badge']
def tick(seconds):return call('step',seconds=seconds)['state']['tick']
def press(i,key):return event('Band','device.button',i,0,dict(pressId=key))

def counter_limits():
    room=dict(fixture['items'][0],x=0,y=0,w=1200,d=1200)
    for kind,depth in [('desk',182),('reception',224)]:
        for turn,(left,top) in enumerate([(256,129),(101,256),(256,101),(129,256)]):
            w,d=(depth,508) if turn%2 else (508,depth)
            counter=dict(kind=kind,id='COUNTER',code='COUNTER',angle=turn,
                         x=left-w//2,y=top-d//2,w=w,d=d)
            def errors(dx,dy):
                plan=dict(fixture,items=[room,dict(counter,x=counter['x']+dx,y=counter['y']+dy)])
                return [e for e in call('validate',plan=plan)['issues'] if e['id']=='COUNTER']
            assert not errors(0,0)
            assert errors(-1,0) and errors(0,-1)
    print('Counters: four rotations, touching walls and one-centimetre crossings')

counter_limits()
assert call('read')=={}
missing=copy.deepcopy(fixture)
missing['items']=[o for o in missing['items'] if o['kind'] not in ('bed','chair','wheelchair')]
tools={e.get('tool'):e.get('id') for e in call('validate',plan=missing)['issues']}
assert tools=={'bed':'R204','chair':'C1'},tools
# Missing objects must be actionable, even when the target room is on another level.
no_hubs=copy.deepcopy(fixture)
no_hubs['items']=[o for o in no_hubs['items'] if o['kind']!='hub']
for o in no_hubs['items']:
    o['level']=0
missing_hubs=call('validate',plan=no_hubs)['issues']
assert {(e['id'],e.get('tool')) for e in missing_hubs}=={('R204','hub'),('C1','hub')},missing_hubs
# The editor and native validation must agree on the minimum room size.
tiny=copy.deepcopy(fixture)
tiny['items'].append(dict(fixture['items'][0],id='TINY',code='TINY',x=1000,y=0,w=79,d=100))
assert any(e['id']=='TINY' and '0,8' in e['message'] for e in call('validate',plan=tiny)['issues'])
tiny['items'][-1]['w']=80
assert not any(e['id']=='TINY' and '0,8' in e['message'] for e in call('validate',plan=tiny)['issues'])
# Reserved runtime device IDs must be rejected during validation, not only during start.
for reserved in ('Band','Badge','Tag'):
    conflict=copy.deepcopy(fixture)
    next(o for o in conflict['items'] if o['id']=='HUB-1')['code']=reserved
    issues=call('validate',plan=conflict)['issues']
    assert any(e['id']=='HUB-1' and 'зарезервирован' in e['message'] for e in issues),issues
assert all(e['tool']=='room' for e in call('validate',plan=dict(missing,items=[]))['issues'])
assert not call('validate',plan=fixture)['issues']
assert not call('validate',plan=mini)['issues']
bad=copy.deepcopy(fixture)
bad['items']=[o for o in bad['items'] if o['kind']!='door']
assert any('прохода' in m['message'] for m in call('validate',plan=bad)['issues'])
assert call('save',plan=bad,revision=0)['draft']['plan']==bad
expect('прохода',call,'start',plan=bad,revision=1)
reopened=Ward(profile,project)({'action':'read','role':'tester'})
assert reopened['draft']=={'plan':bad,'revision':1} and 'state' not in reopened
expect('Draft changed',call,'save',plan=mini,revision=0)
assert call('template',plan=mini,revision=1)['template']==mini
for key,value,reason in [('x',-200,'стену'),('code','R204','уникальный'),('x',80,'занято')]:
    p=copy.deepcopy(fixture)
    next(o for o in p['items'] if o['kind']=='bed')[key]=value
    assert any(reason in e['message'] for e in call('validate',plan=p)['issues'])
print('F1–F3 geometry, draft and conflict checks')
s=call('start',plan=fixture,revision=1)['state']
assert len(s['devices'])==5 and len(s['links'])==1
assert 'truth' not in call('read',role='coordinator')['state']['devices']['Badge']
expect('Read-only',call,'step',role='observer',seconds=1)
expect('Tester',call,'move',role='coordinator',id='Badge',zone='R204')
expect('synthetic',call,'read',source='pilot')
expect('site',send,dict(press(1,'a'),siteId='unknown'))
expect('future',send,dict(press(1,'a'),occurredAt='2026-01-01T00:00:05Z'))
expect('Invalid schema',send,dict(press(1,'a'),schema=2))
expect('Invalid version',send,dict(press(1,'a'),version=1.5))
assert send(press(1,'a'))['state']['tasks']['T1']['stage']=='registered'
assert send(press(1,'a'))['duplicate']
expect('ID conflict',send,press(1,'b'))
expect('Version conflict',send,dict(press(1,'b'),eventId='different'))
send(press(2,'a'))
assert read()['tasks']['T1']['count']==1
send(press(3,'b'))
assert len(read()['tasks'])==1 and read()['tasks']['T1']['count']==2
send(event('Badge','device.receipt',1,0,dict(taskId='T1')))
assert read()['tasks']['T1']['stage']=='delivered'
def accept(i):
    try:
        send(event('Badge','device.button',1,0,dict(taskId='T1',action='accept'),eventId=f'accept-{i}'))
        return 1
    except ValueError as exc:
        assert 'conflict' in str(exc)
        return 0
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    assert sum(pool.map(accept,[1,2]))==1
assert read()['tasks']['T1']['staff']=='staff-01'
print('C1 one owner, delivery and acceptance')
call('move',id='Badge',zone='R204')
assert badge()['status']=='uncertain'
tick(5)
assert badge()['current']=='R204' and read()['tasks']['T1']['stage']=='arrived'
print('C2 one request, two presses, arrived at 5')
hubs=[k for k,d in s['devices'].items() if d['kind']=='Hub']
for k in hubs:send(event(k,'device.health',1,5,dict(online=False,battery=91)))
tick(19)
assert badge()['current']=='R204' and badge()['stream']=='late'
tick(1)
assert 'current' not in badge() and badge()['zone']=='R204' and badge()['last']==5
assert read()['tasks']['T1']['stage']=='arrived'
call('meeting',zone='C1',taskId='T1')
send(event('Badge','rtls.zone',3,0,dict(zone='C1',hub=hubs[-1])))
assert 'current' not in badge()
for k in hubs:send(event(k,'device.health',2,25,dict(online=True,battery=84)))
call('sample',id='Badge')
assert 'current' not in badge()
tick(5)
assert badge()['current']=='R204'
print('C3 last 5, retained 24, unknown 25, late ignored, one insufficient, restored 30')
close=call('close',taskId='T1',commandId='complete')
assert call('close',taskId='T1',commandId='complete')['duplicate']
assert Ward(profile,project)({'action':'read','role':'tester'})['state']==close['state']
history=call('replay')
assert history['state']==close['state']
restored = Ward(profile,project)({'action':'read','role':'tester'})
recent = restored['recent']
assert len(recent)==10 and recent[0]['taskId']=='T1'
assert [(r['seq'],r['tick'],r['action']) for r in recent] == [
    (r['seq'],r['tick'],r['command']['action']) for r in history['history'][:-11:-1]]
for role in ('coordinator','observer'):
    assert 'recent' not in service({'action':'read','role':role})
assert any(e.get('late') for e in recent)
assert all('plan' not in e and 'value' not in e for e in recent)
print('Journal restored with sequence and virtual times, tester only')
sequence=[(row['tick'],row['command'].get('action'),row['command'].get('event',{}).get('type')) for row in history['history']]
print('Trace SHA256',hashlib.sha256(json.dumps([sequence,history['state']],sort_keys=True).encode()).hexdigest())
assert call('save',plan=mini,revision=2)['state']==close['state']
db=sqlite3.connect(project/'.hospital-demo/foundation.sqlite')
db.execute("CREATE TRIGGER fail BEFORE UPDATE ON runs BEGIN SELECT RAISE(ABORT, 'storage fault'); END")
before=db.execute('SELECT count(*) FROM events').fetchone()
expect('fault',tick,1)
assert db.execute('SELECT count(*) FROM events').fetchone()==before and read()==close['state']
db.execute('DROP TRIGGER fail')
db.close()
send(event('Badge','rtls.zone',8,30,dict(zone='C1',hub=hubs[-1])))
assert read()['gaps'] and badge()['current']=='R204'
send(event('Badge','rtls.zone',7,30,dict(zone='C1',hub=hubs[-1])))
assert badge()['current']=='R204'
send(event('Band','device.button',4,30,dict(pressId='c')))
assert len(read()['tasks'])==2
send(event('Badge','rtls.zone',9,30,dict(zone='R204',hub=hubs[0]),snapshot=True))
assert not read()['gaps']
call('duty',enabled=False)
assert 'zone' not in badge() and 'truth' not in badge()
call('duty',enabled=True)
call('revoke',id='Badge')
expect('revoked',send,event('Badge','device.health',1,30,dict(online=True,battery=9)))
call('bind',id='Badge',owner='staff-02',ttl=3)
tick(4)
expect('expired',send,event('Badge','device.health',1,34,dict(online=True,battery=9)))
assert call('replay')['state']==read()
assert call('start',plan=mini,revision=3)['run']==2
assert call('history',run=1)['state']['plan']==fixture
assert call('read')['recent']==[]
print('F4 archived runs, replay, gaps, access, rollback and restart')
print('Commands',len(timings),'median ms',round(statistics.median(timings),2),'p95 ms',round(sorted(timings)[int(.95*len(timings))],2))


expect('No direct route',call,'route',run=2,id='Badge',path=['R204','R205'])
call('route',run=2,id='Badge',path=['R204','C1','R205'])
assert 'route' not in call('read',role='coordinator')['state']['devices']['Badge']
for expected in ['R204','C1','R205']:
    assert call('step',run=2,seconds=10)['state']['devices']['Badge']['current']==expected
assert call('replay',run=2)['state']['devices']['Badge']['current']=='R205'
print('Routed badge confirmed at R204, C1 and R205')
