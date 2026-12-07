"""Test immutable scene-sync protocol without bpy; optional real export separately."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import sync_scene
from scene_ids import entity_id
from portal_mesh import build_portal_walls, solid_boxes

class SyncSceneTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project=Path(self.temp.name)
        home=self.project/'.hospital-demo'
        home.mkdir()
        self.db=sqlite3.connect(home/'foundation.sqlite')
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE documents(id TEXT PRIMARY KEY,data TEXT)')
        self.plan=json.loads((ROOT/'examples/ward.json').read_text())
        self.save(1,self.plan)
        self.calls=0

    def save(self,rev,plan):
        data=json.dumps(dict(revision=rev,plan=plan))
        self.db.execute('INSERT OR REPLACE INTO documents VALUES(?,?)',('draft',data))
        self.db.execute('INSERT INTO documents VALUES(?,?)',(f'layout:revision:{rev}',data))
        self.db.commit()

    def fake_export(self,command,check):
        self.calls+=1
        self.assertTrue(check)
        plan=json.loads(Path(command[2]).read_text())
        stage=Path(command[3])
        items=sync_scene.floor_items(plan,command[5],int(command[4]))
        project=stage/'Foundation'
        (project/'maps').mkdir(parents=True)
        (project/'content').mkdir()
        (project/'content/a.glb').write_bytes(b'glTF')
        (project/'Foundation.aiverse').write_text('{}')
        rows=[]; entities=[]; types={}
        parts=[dict(o,part='floor' if o['kind']=='room' else o['kind']) for o in items]
        for g in build_portal_walls(items):
            for p in solid_boxes(g):
                if not p['primary']:
                    x,y,_,w,d,_=p['boxes'][0]
                    parts.append(dict(id=p['id'],kind='room',part=p['part'],x=x+w/2,y=y+d/2))
        for i,o in enumerate(parts):
            key=f'part{i:03}'
            pos=[o['x']/100,o['y']/100]
            asset='content/a.glb'
            part=o['part']
            native_id=entity_id(o['id'],part)
            rows.append(dict(planId=o['id'],part=part,entityId=native_id,entityIndex=i,type=key,asset=asset,pos=pos))
            entities.append(dict(id=native_id,type=key,pos=pos,components=dict(StaticModel=dict(asset=asset))))
            types[key]=dict(view=dict(model=asset))
        def write(p,v): (project/p).write_text(json.dumps(v))
        write('hospital-scene-bindings.json',dict(schema=2,map='maps/floor.json',entities=rows))
        write('game.json',dict(maps=[dict(file='maps/floor.json')]))
        write('rules.json',dict(types=types))
        write('maps/floor.json',dict(entities=entities))

    def test_revision_cache_and_old_snapshot(self):
        a,path,built=sync_scene.sync(self.project,runner=self.fake_export)
        self.assertTrue(built)
        self.assertEqual(a['revision'],1)
        self.assertEqual(sync_scene.sync(self.project,runner=self.fake_export)[2],False)
        changed=json.loads(json.dumps(self.plan))
        next(o for o in changed['items'] if o['kind']=='bed')['x']+=25
        self.save(2,changed)
        b,new,_=sync_scene.sync(self.project,runner=self.fake_export)
        self.assertNotEqual(a['floorSha256'],b['floorSha256'])
        self.assertNotEqual(path,new)
        self.assertTrue(path.is_dir())
        self.assertEqual(sync_scene.sync(self.project,revision=1,runner=self.fake_export)[0],a)
        self.assertEqual(self.calls,2)

    def test_stable_ids_and_checksum_tamper(self):
        _,a,_=sync_scene.sync(self.project,runner=self.fake_export)
        changed=json.loads(json.dumps(self.plan))
        bed=next(o for o in changed['items'] if o['kind']=='bed')
        bed['code']='RENAMED'
        changed['items'].reverse()
        self.save(2,changed)
        _,b,_=sync_scene.sync(self.project,runner=self.fake_export)
        def ids(folder):
            rows=json.loads((folder/'Foundation/hospital-scene-bindings.json').read_text())['entities']
            return {r['planId']:r['entityId'] for r in rows}
        self.assertEqual(ids(a),ids(b))
        self.assertEqual(ids(b)[bed['id']],entity_id(bed['id'],'bed'))
        (b/'Foundation/content/a.glb').write_bytes(b'glTFtampered')
        with self.assertRaises(ValueError): sync_scene.sync(self.project,runner=self.fake_export)

    def test_failure_does_not_publish(self):
        def fail(*a,**kw): raise RuntimeError('failed renderer')
        with self.assertRaises(RuntimeError): sync_scene.sync(self.project,runner=fail)
        self.assertFalse(sync_scene.target_dir(self.project,1,'main',1).exists())

    def test_portal_export_requires_full_wall_bindings(self):
        plan=dict(schema=1,seed=204,items=[
            dict(id='a',code='A',kind='room',x=0,y=0,w=400,d=400,angle=0,use='other'),
            dict(id='b',code='B',kind='room',x=0,y=425,w=400,d=400,angle=0,use='other'),
            dict(id='d',code='D',kind='door',x=100,y=400,w=100,d=0,angle=0,
                 portalDepthCm=25,portalRooms=['a','b'],portalHeightCm=210,portalWallHeightCm=300)])
        self.save(2,plan)
        marker,target,built=sync_scene.sync(self.project,runner=self.fake_export)
        self.assertTrue(built)
        self.assertEqual(marker['exporterVersion'],3)
        self.assertEqual(marker['entities'],5)
        self.assertEqual(sync_scene.sync(self.project,runner=self.fake_export)[2],False)
        # A runner that emits only the legacy primary parts must not publish.
        def incomplete(command,check):
            self.fake_export(command,check)
            native=Path(command[3])/'Foundation'
            manifest=json.loads((native/'hospital-scene-bindings.json').read_text())
            scene=json.loads((native/'maps/floor.json').read_text())
            manifest['entities']=manifest['entities'][:3]
            scene['entities']=scene['entities'][:3]
            (native/'hospital-scene-bindings.json').write_text(json.dumps(manifest))
            (native/'maps/floor.json').write_text(json.dumps(scene))
        self.save(3,plan)
        with self.assertRaisesRegex(ValueError,'portal wall assembly'):
            sync_scene.sync(self.project,runner=incomplete)
        self.assertFalse(sync_scene.target_dir(self.project,3,'main',1).exists())

    def test_unmodeled_ifc_vertical_geometry_is_not_published(self):
        plan=json.loads(json.dumps(self.plan))
        room=next(o for o in plan['items'] if o['kind']=='room')
        gid='0000000000000000000020'
        room.update(connector='stairs',connectorId='ifc-vertical-'+gid,ifcConnectorId=gid,ifcLandingCount=2)
        self.save(2,plan)
        with self.assertRaisesRegex(ValueError,'Imported vertical connector geometry'):
            sync_scene.sync(self.project,runner=self.fake_export)
        self.assertEqual(self.calls,0)
        self.assertFalse(sync_scene.target_dir(self.project,2,'main',1).exists())

    def test_building_path_and_floor_filter(self):
        plan=json.loads(json.dumps(self.plan))
        plan['buildings']=[dict(id='../B',name='Synthetic')]
        plan['items']+= [dict(o,building='../B',id=o['id']+'2',code=o['code']+'2') for o in self.plan['items']]
        self.save(2,plan)
        result,target,_=sync_scene.sync(self.project,building='../B',runner=self.fake_export)
        self.assertTrue(target.is_relative_to(self.project))
        self.assertEqual(result['entities'],len(self.plan['items']))
        self.assertNotIn('..',target.relative_to(self.project).parts)
        with self.assertRaises(ValueError): sync_scene.sync(self.project,level=2,runner=self.fake_export)

if __name__=='__main__': unittest.main()
