"""H14 acceptance with a verified Hospital/Medical profile, synthetic data only."""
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
        count=iter(range(1,10000))
        def call(action,**kw):
            kw.setdefault('role','tester')
            if action.startswith('work_') and action!='work_read' or action in ('stock_set','stock_use','queue_join','flow_close'):
                kw.setdefault('commandId',f'cc-{next(count)}')
            return service(dict(action=action,**kw))
        def reject(action,**kw):
            try:
                call(action,**kw)
            except ValueError:
                return
            raise AssertionError('Expected rejection: '+action)
        def state():
            dbpath=path/'.hospital-demo/foundation.sqlite'
            with sqlite3.connect(dbpath) as db:
                rows={table:db.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall()
                      for table in ('documents','runs','events')}
                version=db.execute('PRAGMA user_version').fetchone()
            return rows,version
        reject('command_center_read')
        assert not (path/'.hospital-demo').exists()
        plan=json.loads((root/'examples/hospital100.json').read_text())
        rev=call('save',plan=plan,revision=0)['draft']['revision']
        call('layout_publish',revision=rev,publishedRevision=0)
        first=call('command_center_read',windowMinutes=60)
        assert first['revisions']['draft']==rev and first['revisions']['published']==rev
        assert first['beds']['total']==100 and first['beds']['unknown']==100
        assert 'percentTenths' not in first['beds'] and first['trend']==[]
        assert first['requestedWindowMinutes']==60 and first['synthetic']
        reg=call('registry_import',importId='cc-hr',
                 staff=[dict(externalId='CC-STAFF-SECRET',surname='StaffSecret',givenName='Hidden',departmentId='D1',role='nurse')],
                 episodes=[dict(externalId='CC-PATIENT-SECRET',surname='PatientSecret',givenName='Hidden',departmentId='D1')])
        staff=reg['staff'][0]['id']; episode=reg['episodes'][0]['id']
        beds=call('occupancy_read')['beds']
        bed=next(k for k,v in beds.items() if v.get('departmentId')=='D1')
        call('placement_set',placement='admit',episodeId=episode,bed=bed,commandId='cc-admit',
             revision=rev,registryRevision=reg['registryRevision'])
        call('work_shift_open',departmentId='D1',staff=[staff],minutes=480)
        task=call('work_task_create',kind='care',title='PrivateTaskTitle',departmentId='D1')['tasks'][-1]['id']
        call('work_offer',taskId=task,candidates=[staff])
        call('work_step',seconds=360)
        call('stock_set',sku='GLOVE-SECRET',name='PrivateStockName',unit='box',qty=10,min=4)
        call('stock_use',sku='GLOVE-SECRET',qty=8)
        call('queue_join',point='Lab')
        call('queue_join',point='Lab')
        call('flow_close',connector='TEST-DOOR',reason='PrivateClosureReason')
        call('history_mark',reason='before-window')
        # Working occupancy follows the saved draft, not the published plan.
        changed=copy.deepcopy(plan)
        changed['departments'][0]['name']='Updated department'
        call('save',plan=changed,revision=rev)
        before=state()
        result=call('command_center_read',windowMinutes=60)
        assert result==call('command_center_read',windowMinutes=60)
        assert result['revisions']['draft']==rev+1 and result['revisions']['published']==rev
        assert result['beds']==call('occupancy_read')['summary']
        assert result['beds']['occupied']==1 and result['beds']['unknown']==99
        d=next(x for x in result['departments'] if x['id']=='D1')
        assert d['name']=='Updated department' and d['beds']['occupied']==1
        assert sum(d['beds']['total'] for d in result['departments'])==result['beds']['total']
        assert result['staff']==result['onDuty']==result['activeEpisodes']==1
        assert result['openTasks']==result['escalatedOpenTasks']==1
        assert result['waiting']==2 and result['queues']==[dict(point='Lab',waiting=2)]
        assert result['lowStockItems']==result['openStockRequests']==result['closedConnectors']==1
        assert result['response']==call('metrics_read',fromMs=result['fromMs'],toMs=result['toMsExclusive'])
        assert result['trend'] and len(result['trend'])<=48
        assert result['finance']['knownCents']==call('finance_summary',fromMs=result['fromMs'],toMs=result['toMsExclusive'])['knownCents']
        serialized=json.dumps(result,ensure_ascii=False)
        for private in ('StaffSecret','PatientSecret','CC-STAFF-SECRET','CC-PATIENT-SECRET','PrivateTaskTitle',
                        'PrivateStockName','GLOVE-SECRET','PrivateClosureReason'):
            assert private not in serialized
        for role in ('observer','nurse','finance','relative'):
            reject('command_center_read',role=role)
        reject('command_center_read',source='pilot')
        reject('command_center_read',windowMinutes=10081)
        reject('command_center_read',unknown=1)
        assert state()==before
        print('H14 consistent snapshot, aggregate totals, roles, revisions and read-only documents PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
