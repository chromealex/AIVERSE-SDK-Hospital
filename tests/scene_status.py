"""Native status of an absent/incomplete/ready revision export (synthetic marker)."""
import json
from pathlib import Path
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward
from sync_scene import target_dir, export_hashes
from scene_ids import entity_id
plan=json.loads((root/'examples/ward.json').read_text())
with tempfile.TemporaryDirectory() as scratch:
    project=Path(scratch)
    service=Ward(Path(sys.argv[1]).resolve(),project)
    def call(action,**kw): return service(dict(action=action,role='tester',**kw))
    def status(): return call('layout_scene_status',building='main',level=1)
    assert status()==dict(revision=0,ready=False)
    call('save',plan=plan,revision=0)
    assert status()==dict(revision=1,ready=False)
    target=target_dir(project,1,'main',1)
    native=target/'Foundation'
    native.mkdir(parents=True)
    (native/'Foundation.aiverse').write_text('{}')
    assert not status()['ready']
    (native/'maps').mkdir()
    (native/'content').mkdir()
    for name in ('game.json','rules.json','maps/floor.json'):
        (native/name).write_text('{}')
    (native/'content/fixture.glb').write_bytes(b'glTF')
    (native/'hospital-source-floor.json').write_text(json.dumps(plan['items']))
    bed=next(o for o in plan['items'] if o['kind']=='bed')
    eid=entity_id(bed['id'],'bed')
    (native/'hospital-scene-bindings.json').write_text(json.dumps(dict(schema=2,entities=[dict(planId=bed['id'],entityId=eid)])))
    marker=dict(schema=2,exporterVersion=3,revision=1,building='main',level=1,entities=1,projectFile='Foundation/Foundation.aiverse',files=export_hashes(target))
    (target/'ready.json').write_text(json.dumps(marker))
    assert status()['ready'] and not status()['integrityChecked']
    checked=call('layout_scene_status',building='main',level=1,verify=True,id=bed['id'])
    assert checked['ready'] and checked['integrityChecked'] and checked['selectedEntityIds']==[eid]
    (native/'content/fixture.glb').write_bytes(b'glTFchanged')
    assert not call('layout_scene_status',building='main',level=1,verify=True)['ready']
    call('save',plan=plan,revision=1)
    assert status()==dict(revision=2,ready=False)
    print('H02 scene status: current immutable revision and incomplete marker')
