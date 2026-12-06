"""H13 full-profile integration fixture; requires an installed verified SDK."""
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
        scenario=dict(horizonMs=20,pools=[dict(id=1,capacity=1)],
                      jobs=[dict(id=i,arrivalMs=0,steps=[dict(pool=1,durationMs=5)]) for i in (1,2)])
        request=dict(action='process_optimize',role='tester',scenario=scenario,
                     choices=[dict(pool=1,options=[dict(id=1,capacity=1,cost=10),
                             dict(id=2,capacity=2,cost=20),
                             dict(id=3,capacity=1,calendar=[dict(atMs=0,capacity=0)],cost=0)])],
                     limits=dict(budget=20,fixedCost=0,minCompleted=2,maxMeanWaitMs=0,maxGroupMeanWaitMs=0,
                                 repeats=3,top=5,seed=7,objective='lowestCost'))
        before=sorted(str(p.relative_to(path)) for p in path.rglob('*'))
        result=service(request)
        assert result==service(request) and result['feasible']==1 and result['infeasible']==2
        assert result['ranked'][0]['cost']==20 and result['ranked'][0]['worstCompleted']==2
        assert result['ranked'][0]['selection'][0]['capacity']==2
        assert result['writesToWorkingJournal']==0
        assert sorted(str(p.relative_to(path)) for p in path.rglob('*'))==before
        request['limits']['budget']=5
        assert service(request)['ranked']==[]
        for change in (dict(role='observer'),dict(source='pilot')):
            try:
                service({**request,**change})
            except ValueError:
                pass
            else:
                raise AssertionError('Invalid optimizer admission')
        print('H13 optimizer plugin integration PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
