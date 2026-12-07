"""H15b.2 actual plugin acceptance; requires installed verified profile."""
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
console.log(JSON.stringify(importBimCampus(JSON.parse(readFileSync('examples/bim-portal-synthetic.json','utf8'))).plan));"""
    plan=json.loads(subprocess.check_output(['node','--input-type=module','-e',cmd],cwd=root,text=True))
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)
        service=Ward(profile,path)
        def call(action,**kw):
            return service(dict(action=action,role='tester',**kw))
        result=call('validate',plan=plan)
        assert not (path/'.hospital-demo').exists()
        link=result['links'][0]
        assert len(result['links'])==1 and link['portalDepthCm']==25
        assert link['door']=='IFC-0000000000000000000005'
        # Explicit geometry gives one weighted edge, unchanged under reversal.
        kw={'plan':plan,'mode':'walk','flow':'patient'}
        route=call('flow_route',**kw,**{'from':link['from'],'to':link['to']})
        reverse=call('flow_route',**kw,**{'from':link['to'],'to':link['from']})
        assert route['reachable'] and reverse['reachable']
        assert route['seconds']==reverse['seconds']
        assert route['steps'][0]['via']==link['door']
        call('flow_close',connector=link['door'],reason='test',commandId='portal-close')
        assert not call('flow_route',**kw,**{'from':link['from'],'to':link['to']})['reachable']
        broken=copy.deepcopy(plan)
        next(o for o in broken['items'] if o['kind']=='door')['portalDepthCm']=24
        try: call('validate',plan=broken)
        except ValueError: pass
        else: raise AssertionError('Expected invalid portal rejection')
        print('H15b.2 native portal graph, reversal, closure and invalid geometry PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
