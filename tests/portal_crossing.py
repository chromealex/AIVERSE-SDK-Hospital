"""Installed-profile acceptance of two-face Badge trajectory and replay."""
from pathlib import Path
import copy
import json
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

def main(profile):
    plan=json.loads((root/'examples/ward.json').read_text())
    # Shift the corridor and its contents by 25 cm. The ward and doorway
    # lower face stay at the original positions.
    for o in plan['items']:
        if o['kind']!='door' and o['y']>=450:
            o['y']+=25
        if o['kind']=='door':
            o.update(portalDepthCm=25,portalRooms=['R204','C1'],
                     portalHeightCm=210,portalWallHeightCm=300)
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)
        service=Ward(profile,path)
        serial=0
        def call(action,role='tester',**args):
            nonlocal serial
            serial+=1
            return service(dict(action=action,role=role,run=1,commandId=str(serial),**args))['state']['devices']['Badge']
        call('start',revision=0,plan=plan)
        cross=dict(id='Badge',path=['R204','C1'],door='DOOR-1')
        b=call('route',**cross)
        points=[]
        for t in range(21):
            if t:
                b=call('step',seconds=1)
            w=b['walk']
            assert w['elapsed']==t and w['level']==1 and w['portalDepthCm']==25
            assert w['fromFace']==dict(x=370,y=475)
            assert w['toFace']==dict(x=370,y=450)
            assert w['gate']==dict(x=370,y=462)
            assert w['start']['y']>=495 and w['end']['y']<=430
            assert w['point']['x']==370
            assert b['truth']==('R204' if 5<=t<15 else 'C1')
            if t in (5,15):
                assert w['point']==w['gate']
            points.append(w['point'])
            if t==8:
                service=Ward(profile,path)
                assert call('read')==b==call('replay')
            for role in ('coordinator','observer'):
                assert not set(call('read',role=role)).intersection({'walk','truth','route','due'})
        assert points==list(reversed(points))
        assert call('replay')==b
        call('move',id='Badge',zone='R204')
        reverse=call('route',id='Badge',path=['C1','R204'],door='DOOR-1')['walk']
        assert reverse['fromFace']==dict(x=370,y=450)
        assert reverse['toFace']==dict(x=370,y=475)
        assert reverse['gate']==dict(x=370,y=462)
        assert reverse['start']['y']<=430 and reverse['end']['y']>=495
        assert 'walk' not in call('duty',enabled=False)
        call('duty',enabled=True)
        call('route',id='Badge',path=['C1','R204'],door='DOOR-1')
        assert 'walk' not in call('revoke',id='Badge')
        assert call('replay')==call('read')
    # A furnishing 10 cm inside the far room must obstruct the approach.
    blocked=copy.deepcopy(plan)
    blocked['items'].append(dict(id='BLOCK',code='BLOCK',name='Synthetic obstacle',kind='chair',
                                 x=329,y=485,w=82,d=84,angle=0))
    with tempfile.TemporaryDirectory() as scratch:
        service=Ward(profile,Path(scratch))
        service(dict(action='start',role='tester',run=1,revision=0,plan=blocked))
        try:
            service(dict(action='route',role='tester',run=1,commandId='blocked',**cross))
        except ValueError as exc:
            assert 'недостаточно места' in str(exc),str(exc)
        else:
            raise AssertionError('Expected blocked approach')
    print('H15b.4 two-face scripted crossing, reverse, replay, role filters and obstructed approach PASS')

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
