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
        for i,o in enumerate(items):
            key=f'part{i:03}'
            pos=[o['x']/100,o['y']/100]
            asset='content/a.glb'
            rows.append(dict(planId=o['id'],part=o['kind'],entityIndex=i,type=key,asset=asset,pos=pos))
            entities.append(dict(type=key,pos=pos,components=dict(StaticModel=dict(asset=asset))))
            types[key]=dict(view=dict(model=asset))
        def write(p,v): (project/p).write_text(json.dumps(v))
        write('hospital-scene-bindings.json',dict(schema=1,map='maps/floor.json',entities=rows))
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

    def test_failure_does_not_publish(self):
        def fail(*a,**kw): raise RuntimeError('failed renderer')
        with self.assertRaises(RuntimeError): sync_scene.sync(self.project,runner=fail)
        self.assertFalse(sync_scene.target_dir(self.project,1,'main',1).exists())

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
