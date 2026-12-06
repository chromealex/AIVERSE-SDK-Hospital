"""H13c full-profile integration fixture; requires installed Hospital SDK."""
from pathlib import Path
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)
        service=Ward(profile,path)
        scenario=dict(horizonMs=40,pools=[dict(id=1,capacity=1)],
                      jobs=[dict(id=i,arrivalMs=(i-1)*10,steps=[dict(pool=1,durationMs=8)]) for i in (1,2,3)])
        req=dict(action='process_optimize',role='tester',scenario=scenario,
                 choices=[dict(pool=1,options=[dict(id=1,capacity=1,cost=0),dict(id=2,capacity=3,cost=1)])],
                 limits=dict(budget=1,fixedCost=0,minCompleted=3,maxMeanWaitMs=0,maxGroupMeanWaitMs=0,
                             repeats=3,top=5,seed=7,objective='lowestCost',
                             holdout=dict(repeats=20,arrivalJitterMs=0,peakPermille=4000)))
        before=sorted(str(p.relative_to(path)) for p in path.rglob('*'))
        result=service(req)
        assert result==service(req) and result['holdoutCandidates']==2
        a,b=result['ranked']
        assert a['cost']==0 and b['cost']==1
        assert a['holdout']['nominal']['passed']==20 and a['holdout']['peak']['passed']==0
        assert b['holdout']['peak']['passed']==20 and result['writesToWorkingJournal']==0
        without={**req,'limits':{k:v for k,v in req['limits'].items() if k!='holdout'}}
        old=service(without)
        assert [{k:v for k,v in row.items() if k!='holdout'} for row in result['ranked']]==old['ranked']
        assert sorted(str(p.relative_to(path)) for p in path.rglob('*'))==before
        print('H13c independent holdout, original rank and plugin isolation PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
