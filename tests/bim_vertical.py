"""H15c.1 full installed-profile acceptance. Handcrafted neutral fixture only."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

def main(profile):
    cmd="""import {readFileSync} from 'node:fs';
import {importBimCampus} from './panel/bimCampus.js';
console.log(JSON.stringify(importBimCampus(JSON.parse(readFileSync('examples/bim-vertical-synthetic.json','utf8'))).plan));"""
    plan=json.loads(subprocess.check_output(['node','--input-type=module','-e',cmd],cwd=root,text=True))
    with tempfile.TemporaryDirectory() as scratch:
        service=Ward(profile,Path(scratch))
        def call(action,**kw): return service(dict(action=action,role='tester',**kw))
        def validate(p): return call('validate',plan=p)
        def code(n): return 'IFC-'+str(n).zfill(22)
        def connector(n):return 'ifc-vertical-'+str(n).zfill(22)
        def route(a,b,mode='walk',p=plan):
            return call('flow_route',plan=p,mode=mode,flow='patient',**{'from':code(a),'to':code(b)})
        result=validate(plan)
        assert not (Path(scratch)/'.hospital-demo').exists()
        assert len(result['links'])==3
        assert {e['kind'] for e in result['links']}=={'stairs','lift'}
        assert route(5,6)['seconds']==19 and route(6,7)['seconds']==25
        stairs=route(5,7)
        assert stairs['seconds']==44 and stairs['verticalRiseCm']==780
        assert [s['verticalRiseCm'] for s in stairs['steps']]==[330,450]
        assert route(7,5)['seconds']==44
        lift=route(8,9)
        assert lift['seconds']==48 and lift['verticalRiseCm']==780
        assert len(lift['steps'])==1 and lift['steps'][0]['via']==connector(21)
        assert not route(5,7,'trolley')['reachable'] and not route(8,9,'trolley')['reachable']
        assert not route(5,9)['reachable']
        call('flow_close',connector=connector(21),reason='test',commandId='close-lift')
        assert not route(8,9)['reachable']
        call('flow_open',connector=connector(21),commandId='open-lift')
        assert route(8,9)['reachable']
        incomplete=copy.deepcopy(plan)
        incomplete['items']=[o for o in incomplete['items'] if o['code']!=code(6)]
        assert all(e['kind']!='stairs' for e in validate(incomplete)['links'])
        assert not route(5,7,p=incomplete)['reachable']
        broken=copy.deepcopy(plan)
        next(o for o in broken['items'] if o['code']==code(5))['ifcLandingCount']=2
        try:validate(broken)
        except ValueError:pass
        else:raise AssertionError('Conflicting imported metadata accepted')
        legacy=copy.deepcopy(plan)
        legacy.pop('levels')
        for o in legacy['items']:
            o.pop('ifcConnectorId',None);o.pop('ifcLandingCount',None)
            o['connectorId']='manual-'+o['connector']
        old=route(8,9,'trolley',legacy)
        assert old['seconds']==46 and 'verticalRiseCm' not in old
        print('H15c.1 native heights, trolley policy, closures and incomplete group PASS')

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
