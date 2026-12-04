"""Native status of an absent/incomplete/ready revision export (synthetic marker)."""
import json
from pathlib import Path
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward
from sync_scene import target_dir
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
    (native/'hospital-scene-bindings.json').write_text('{}')
    (target/'ready.json').write_text(json.dumps(dict(schema=1,exporterVersion=1,revision=1,building='main',level=1,entities=42,projectFile='Foundation/Foundation.aiverse')))
    assert status()['ready'] and status()['entities']==42
    call('save',plan=plan,revision=1)
    assert status()==dict(revision=2,ready=False)
    print('H02 scene status: current immutable revision and incomplete marker')
