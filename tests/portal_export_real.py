"""H15b.3 actual Blender -> GLB -> native floor/campus acceptance.
Run with the same Python/bpy/ENGINE environment as tools/model.py.
"""
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import sync_scene
import site_scene
from scene_ids import entity_id

def bounds(path):
    raw=path.read_bytes()
    magic,version,size,length,kind=struct.unpack_from('<5I',raw)
    assert (magic,version,size,kind)==(0x46546c67,2,len(raw),0x4e4f534a)
    doc=json.loads(raw[20:20+length])
    return [(doc['accessors'][p['attributes']['POSITION']]['min'],
             doc['accessors'][p['attributes']['POSITION']]['max'])
            for mesh in doc['meshes'] for p in mesh['primitives']]

def near(a,b):
    return abs(a-b)<.002

def verify_floor(native):
    m=json.loads((native/'hospital-scene-bindings.json').read_text())
    rows=m['entities']
    portal=next(r for r in rows if r['planId']=='d' and r['part']=='door')
    assert portal['entityId']==entity_id('d','door')
    walls=[r for r in rows if r['part'].startswith('portal-wall:')]
    assert len(walls)==2
    # Position accessor bounds are baked in local metre space by project.pieces.
    # The normal floor/door surface has a shared +0.14m publisher offset.
    boxes=bounds(native/portal['asset'])
    assert len(boxes)==2,boxes
    boxes.sort(key=lambda pair:pair[0][1])
    threshold,lintel=boxes
    for lo,hi in boxes:
        assert near(hi[0]-lo[0],1.0) and near(hi[2]-lo[2],.25)
    assert near(threshold[0][1],.02) and near(threshold[1][1],.14)
    assert near(lintel[0][1],2.24) and near(lintel[1][1],3.14)
    for r in walls:
        for lo,hi in bounds(native/r['asset']):
            assert near(hi[2]-lo[2],.25)
            assert near(lo[1],.02) and near(hi[1],3.14)
    return portal

def main():
    plan=dict(schema=1,seed=204,buildings=[dict(id='main',name='Synthetic',site=dict(x=0,y=0,angle=0))],
              items=[dict(id='a',code='A',kind='room',name='A',use='other',x=0,y=0,w=400,d=400,angle=0),
                     dict(id='b',code='B',kind='room',name='B',use='other',x=0,y=425,w=400,d=400,angle=0),
                     dict(id='d',code='D',kind='door',name='D',x=100,y=400,w=100,d=0,angle=0,
                          portalDepthCm=25,portalRooms=['a','b'],portalHeightCm=210,portalWallHeightCm=300)])
    with tempfile.TemporaryDirectory() as tmp:
        project=Path(tmp)
        (project/'.hospital-demo').mkdir()
        with sqlite3.connect(project/'.hospital-demo/foundation.sqlite') as db:
            db.execute('CREATE TABLE documents(id TEXT PRIMARY KEY,data TEXT)')
            db.execute('INSERT INTO documents VALUES(?,?)',('draft',json.dumps(dict(revision=1,plan=plan))))
        marker,target,built=sync_scene.sync(project)
        assert built and marker['exporterVersion']==3
        portal=verify_floor(target/'Foundation')
        assert sync_scene.sync(project)[2] is False
        marker,campus,built=site_scene.export(project)
        assert built and marker['exporterVersion']==3
        info=json.loads((campus/'Foundation/hospital-site.json').read_text())
        rows=[r for r in info['entities'] if r['planId']=='d' and r['part']=='door']
        assert len(rows)==1 and rows[0]['entityId']==portal['entityId']
        assert not info['skipped']
        print('H15b.3 real GLB portal dimensions, native bindings and campus export PASS')

if __name__=='__main__':main()
