"""Real native 100-bed occupancy load. No patient data; disposable project only.

Default: 18,000 commands at 10/s for 30 minutes. --seconds 10 for smoke.
The independent observer checks actual bed state, not just revision numbers.
This measures service/client visibility; Studio DOM latency is a separate gate.
"""
import argparse
from collections import deque
import json
import math
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from headless import Ward

def percentile(values,q=.95):
    return sorted(values)[math.ceil(len(values)*q)-1] if values else None

def exercise(profile,seconds,rate):
    plan=json.loads((ROOT/'examples/hospital100.json').read_text())
    beds=[o['id'] for o in plan['items'] if o['kind']=='bed']
    assert len(beds)==100 and len(set(beds))==100
    with tempfile.TemporaryDirectory() as scratch:
        project=Path(scratch)
        writer,reader=Ward(profile,project),Ward(profile,project)
        def call(service,action,**kw):
            return service(dict(action=action,role='tester',**kw))
        valid=call(writer,'validate',plan=plan)
        assert not valid['issues'],valid['issues']
        assert len(valid['links'])==59
        started=call(writer,'start',plan=plan,revision=0)
        assert started['state']['plan']==plan
        assert started['draft']['revision']==1
        first=call(writer,'occupancy_read')
        assert first['summary']['total']==100 and first['summary']['unknown']==100
        assert call(reader,'occupancy_read',sinceDraftRevision=1,sinceOccupancyRevision=0)['unchanged']
        assert not call(reader,'occupancy_read',sinceDraftRevision=0,sinceOccupancyRevision=0).get('unchanged')
        pending=deque()
        lock=threading.Lock()
        done=threading.Event()
        errors=[]
        observed=[]
        service_times=[]
        deadlines=[]
        total=seconds*rate
        def observe():
            try:
                current=first
                while not done.is_set() or pending:
                    result=reader(dict(action='occupancy_read',role='observer',
                        sinceDraftRevision=current['draftRevision'],sinceOccupancyRevision=current['revision']))
                    if not result.get('unchanged'): current=result
                    now=time.monotonic()
                    with lock:
                        while pending and pending[0][0]<=current['revision']:
                            rev,bed,status,received=pending.popleft()
                            assert current['beds'][bed]['status']==status,(rev,bed,'status not observed before next update')
                            observed.append(now-received)
                    if done.is_set() and not pending: break
                    time.sleep(.25)
            except Exception as e:
                errors.append(str(e))
                done.set()
        thread=threading.Thread(target=observe,daemon=True)
        thread.start()
        initial=first['revision']
        start=time.monotonic()
        result=first
        try:
            for i in range(total):
                if errors: raise RuntimeError(errors[0])
                scheduled=start+i/rate
                time.sleep(max(0,scheduled-time.monotonic()))
                bed=beds[i%len(beds)]
                status='occupied' if (i//len(beds))%2==0 else 'free'
                received=time.monotonic()
                result=call(writer,'occupancy_set',id=bed,status=status,revision=1,
                    occupancyRevision=result['revision'],commandId=f'load-{i}')
                end=time.monotonic()
                assert result['revision']==initial+i+1 and result['beds'][bed]['status']==status
                service_times.append(end-received)
                deadlines.append(end-scheduled)
                with lock: pending.append((result['revision'],bed,status,received))
            elapsed=time.monotonic()-start
        finally:
            done.set()
            thread.join(timeout=10)
        assert not thread.is_alive() and not errors,errors
        assert len(observed)==total and not pending
        with sqlite3.connect(project/'.hospital-demo/foundation.sqlite') as db:
            assert db.execute("SELECT count(*) FROM documents WHERE id LIKE 'occupancy-event:load-%'").fetchone()[0]==total
        reopened=Ward(profile,project)(dict(action='occupancy_read',role='observer'))
        assert reopened==result
        report=dict(events=total,rateTarget=rate,secondsTarget=seconds,elapsedSeconds=round(elapsed,3),
            acceptedPerSecond=round(total/elapsed,3),
            serviceP95Ms=round(percentile(service_times)*1000,3),
            scheduleLagP95Ms=round(percentile(deadlines)*1000,3),
            observerP95Ms=round(percentile(observed)*1000,3),
            observed=len(observed),studioDomMeasured=False,
            deadlineMet=elapsed<=seconds+0.1,observerSlaMet=percentile(observed)<=2)
        print(json.dumps(report),flush=True)
        assert report['deadlineMet'] and report['observerSlaMet'],report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',type=Path)
    parser.add_argument('--seconds',type=int,default=1800)
    parser.add_argument('--rate',type=int,default=10)
    args=parser.parse_args()
    if not 1<=args.seconds<=1800 or not 1<=args.rate<=10: parser.error('Invalid load bounds')
    exercise(args.profile.resolve(),args.seconds,args.rate)
