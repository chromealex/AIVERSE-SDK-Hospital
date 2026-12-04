"""Native revision lifecycle, stale writers, rollback and occupancy guard."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

plan=json.loads((root/'examples/ward.json').read_text())
profile=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as scratch:
    project=Path(scratch)
    a,b=Ward(profile,project),Ward(profile,project)
    def call(service,action,**kw):
        return service(dict(action=action,role='tester',**kw))
    def reject(service,action,**kw):
        try: call(service,action,**kw)
        except ValueError: return
        raise AssertionError('Accepted '+action)
    assert call(a,'layout_list')['currentRevision']==0
    assert call(a,'layout_published')['publishedRevision']==0
    first=call(a,'save',plan=plan,revision=0)['draft']
    assert first['revision']==1
    assert call(a,'layout_publish',revision=1,publishedRevision=0)['publishedRevision']==1
    assert call(b,'layout_published')['record']['plan']==plan
    changed=copy.deepcopy(plan)
    next(o for o in changed['items'] if o['id']=='BED-1')['code']='RENAMED'
    assert call(a,'save',plan=changed,revision=1)['draft']['revision']==2
    reject(b,'save',plan=plan,revision=1)
    reject(b,'layout_publish',revision=1,publishedRevision=1)
    reject(b,'layout_publish',revision=2,publishedRevision=0)
    assert call(b,'layout_get',targetRevision=1)['record']['plan']==plan
    assert call(a,'layout_publish',revision=2,publishedRevision=1)['publishedRevision']==2
    restored=call(a,'layout_restore',revision=2,targetRevision=1)['draft']
    assert restored==dict(revision=3,plan=plan)
    assert call(a,'layout_published')['record']['plan']==changed
    assert call(a,'layout_get',targetRevision=3)['record']['restoredFrom']==1
    bad=copy.deepcopy(plan)
    bad['items']=[o for o in bad['items'] if o['id']!='BED-1']
    call(a,'save',plan=bad,revision=3)
    reject(a,'layout_publish',revision=4,publishedRevision=2)
    call(a,'save',plan=plan,revision=4)
    call(a,'occupancy_set',id='BED-1',status='occupied',revision=5,occupancyRevision=0,commandId='occupied')
    reject(b,'layout_restore',revision=5,targetRevision=4)
    assert call(a,'layout_list')['currentRevision']==5
    assert call(a,'layout_published')['publishedRevision']==2
    # More than one history page; immutable prior snapshots survive reopening.
    for rev in range(5,36):
        call(a,'save',plan=plan,revision=rev)
    page=call(b,'layout_list')
    assert len(page['revisions'])==30 and page['nextBeforeRevision']==7
    tail=call(b,'layout_list',beforeRevision=page['nextBeforeRevision'])
    assert [r['revision'] for r in tail['revisions']]==list(range(6,0,-1))
    assert call(Ward(profile,project),'layout_get',targetRevision=1)['record']['plan']==plan
    print('H02 revisions: immutable history, publication, CAS, rollback, occupied protection, pagination')
with tempfile.TemporaryDirectory() as scratch:
    project=Path(scratch)
    a=Ward(profile,project)
    call(a,'save',plan=plan,revision=0)
    with sqlite3.connect(project/'.hospital-demo/foundation.sqlite') as db:
        db.execute("DELETE FROM documents WHERE id LIKE 'layout:%'")
        db.execute("UPDATE documents SET data=? WHERE id='draft'",(json.dumps(dict(revision=7,plan=plan)),))
    assert call(a,'layout_list')['revisions']==[dict(revision=7,reason='legacy')]
    call(a,'save',plan=plan,revision=7)
    assert call(a,'layout_get',targetRevision=7)['record']['plan']==plan
    reject(a,'layout_get',targetRevision=6)
    print('Legacy draft archived without inventing history')
