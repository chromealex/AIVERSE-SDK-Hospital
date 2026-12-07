"""H15b.1 native plan and campus summary acceptance with installed profile."""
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
console.log(JSON.stringify(importBimCampus(JSON.parse(readFileSync('examples/bim-campus-synthetic.json','utf8'))).plan));"""
    plan=json.loads(subprocess.check_output(['node','--input-type=module','-e',cmd],cwd=root,text=True))
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)
        service=Ward(profile,path)
        def validate(p):
            return service(dict(action='validate',role='tester',plan=p))
        result=validate(plan)
        assert not (path/'.hospital-demo').exists()
        assert len(result['links'])==3
        buildings={b['id']:b for b in result['site']['buildings']}
        assert buildings['main']['heightCm']==690  # floor 2 at 330cm, nominal top 360cm
        second=plan['buildings'][1]['id']
        assert buildings[second]['heightCm']==510  # floor 1 at 150cm
        broken=copy.deepcopy(plan)
        broken['levels'][1]['elevationCm']=199
        try:
            validate(broken)
        except ValueError:
            pass
        else:
            raise AssertionError('Expected invalid elevation rejection')
        assert not (path/'.hospital-demo').exists()
        print('H15b.1 native campus height and no false links PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
