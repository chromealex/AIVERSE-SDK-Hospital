"""H14b full-profile acceptance for the separate synthetic scenario archive."""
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
        def reject(action,**kw):
            try:
                call(action,**kw)
            except ValueError:
                return
            raise AssertionError('Expected rejection: '+action)
        def state(exclude_archive=False):
            with sqlite3.connect(path/'.hospital-demo/foundation.sqlite') as db:
                docs=db.execute("SELECT id,data FROM documents ORDER BY id").fetchall()
                if exclude_archive:
                    docs=[x for x in docs if x[0]!='scenario-reports']
                return docs,db.execute('SELECT * FROM runs ORDER BY id').fetchall(),db.execute('SELECT * FROM events ORDER BY run,seq').fetchall()

        reject('scenario_report_list')
        assert not (path/'.hospital-demo').exists()
        plan=json.loads((root/'examples/ward.json').read_text())
        call('save',plan=plan,revision=0)
        before=state()
        assert call('scenario_report_list')['reports']==[]
        assert state()==before
        baseline=dict(horizonMs=20,pools=[dict(id=1,capacity=1)],
                      jobs=[dict(id=i,arrivalMs=0,steps=[dict(pool=1,durationMs=5)]) for i in (1,2)])
        variant=copy.deepcopy(baseline)
        variant['pools'][0]['capacity']=2
        request=dict(action='process_scenario_compare',baselineScenario=baseline,variantScenario=variant,repeats=3,seed=7)
        expected=service(dict(request,role='tester',source='demo'))
        working=state(True)
        saved=call('scenario_report_save',reportId='test-1',request=request)
        assert saved['result']==expected and saved['synthetic'] and saved['reportSchema']==1
        assert saved['request']['baselineScenario']==baseline and len(saved['modelFingerprint'])==64
        assert state(True)==working
        after=state()
        assert call('scenario_report_save',reportId='test-1',request=request)==saved
        assert call('scenario_report_get',reportId='test-1')==saved
        assert call('scenario_report_list')['reports'][0]['id']=='test-1'
        assert state()==after
        reject('scenario_report_save',reportId='test-1',request=dict(request,seed=8))
        reject('scenario_report_save',reportId='forged',request=dict(request,result=expected))
        reject('scenario_report_save',reportId='bad-action',request=dict(action='save',plan=plan,revision=1))
        reject('scenario_report_save',reportId='../path',request=request)
        reject('scenario_report_save',reportId='bad-source',request=dict(request,source='pilot'))
        reject('scenario_report_save',reportId='outer-source',request=request,source='pilot')
        for role in ('observer','nurse','finance','relative'):
            reject('scenario_report_list',role=role)
            reject('scenario_report_get',role=role,reportId='test-1')
            reject('scenario_report_save',role=role,reportId='x',request=request)
            reject('scenario_report_delete',role=role,reportId='test-1')
        assert state()==after
        for i in range(2,33):
            call('scenario_report_save',reportId=f'test-{i}',request=request)
        assert len(call('scenario_report_list')['reports'])==32
        reject('scenario_report_save',reportId='overflow',request=request)
        assert len(call('scenario_report_list')['reports'])==32
        assert call('scenario_report_delete',reportId='test-1')['deleted']
        assert not call('scenario_report_delete',reportId='test-1')['deleted']
        reject('scenario_report_get',reportId='test-1')
        assert state(True)==working
        print('H14b server recomputation, idempotency, admission, archive cap and operational isolation PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
