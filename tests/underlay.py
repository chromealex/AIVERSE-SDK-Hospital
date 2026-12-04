"""Native underlay persistence and invalid-request regression (synthetic raster)."""
import base64
import copy
import json
from pathlib import Path
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

# Synthetic 1x1 PNG; no external file paths or hospital records.
data='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZsAAAAASUVORK5CYII='
asset='a'*32
profile=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as scratch:
    service=Ward(profile,Path(scratch))
    def call(action,**kw):
        return service(dict(action=action,role='tester',**kw))
    def reject(action,**kw):
        try: call(action,**kw)
        except ValueError: return
        raise AssertionError('Accepted '+action)
    raster=dict(assetId=asset,mime='image/png',pixelWidth=1,pixelHeight=1,count=1,index=0,data=data)
    assert call('underlay_put',**raster)['stored']
    assert call('underlay_put',**raster)['stored']
    reject('underlay_put',**dict(raster,data=data[:-4]+'AAAA'))
    reject('underlay_put',**dict(raster,assetId='b'*32,mime='image/svg+xml'))
    plan=json.loads((root/'examples/ward.json').read_text())
    plan['underlays']=[dict(assetId=asset,pixelWidth=1,pixelHeight=1,x=0,y=0,widthCm=1000,level=1,opacity=55,calibrated=True)]
    assert call('save',plan=plan,revision=0)['draft']['plan']==plan
    assert Ward(profile,Path(scratch))(dict(action='underlay_get',assetId=asset,index=0))['data']==data
    assert call('read')['draft']['plan']==plan
    bad=copy.deepcopy(plan)
    bad['underlays'][0]['assetId']='c'*32
    reject('save',plan=bad,revision=1)
    bad=copy.deepcopy(plan)
    bad['underlays'].append(bad['underlays'][0])
    reject('validate',plan=bad)
    state=call('start',plan=plan,revision=1)['state']
    assert state['plan']==plan
    assert 'data' not in state['plan']['underlays'][0]
    print('H02 underlay: local raster, immutable ID, validation and draft/run round trip')
