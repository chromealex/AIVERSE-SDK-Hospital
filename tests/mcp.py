import json,os,sys,subprocess,shutil,tempfile
from pathlib import Path
exe,engine,profile=map(Path,sys.argv[1:])
ward=json.loads((Path(__file__).resolve().parents[1]/'examples/ward.json').read_text())

def run(home,project,ops):
    messages=[("initialize",dict(protocolVersion="2024-11-05",capabilities={},clientInfo=dict(name="foundation",version="1"))),("tools/list",{})]
    messages.extend(("tools/call",dict(name=k,arguments=v)) for k,v in ops)
    lines=[json.dumps(dict(id=i,jsonrpc="2.0",method=m,params=p)) for i,(m,p) in enumerate(messages)]
    lines.insert(1,'{"jsonrpc":"2.0","method":"notifications/initialized","params":{}}')
    p=subprocess.run([exe,"--engine",engine,"--game",project,"--port","0","--no-editor"],
        input="\n".join(lines)+"\n",env={**os.environ,'AIVERSE_STUDIO_PLUGIN_HOME':str(home)},
        text=True,capture_output=True,timeout=120,check=True)
    run.stderr=p.stderr
    r={x['id']:x['result'] for x in map(json.loads,p.stdout.splitlines()) if 'id' in x}
    return {x['name'] for x in r[1]['tools']},[json.loads(r[i+2]['content'][0]['text']) for i in range(len(ops))]

with tempfile.TemporaryDirectory() as path:
    project=Path(path)/'ward'
    home=Path(path)/'profile'
    shutil.copytree(engine/'tests/checksums/games/triggerlab',project)
    op='hospital_foundation'
    med='anatomy_atlas_preview'
    for packages in [[],['hospital-sdk'],['medical-sdk'],['medical-sdk','hospital-sdk']]:
        current=home/str(len(list(home.glob('*'))))
        current.mkdir(parents=True)
        for name in packages:shutil.copytree(profile/name,current/name)
        tools,replies=run(current,project,[('studio_plugins_status',{})])
        # The host reports a disabled package only on stderr; show it on failure.
        why='\n'.join(l for l in run.stderr.splitlines() if 'disabled' in l or 'Incompatible' in l or 'Damaged' in l)
        if not why: why='\n'.join(run.stderr.splitlines()[-20:])
        print('Packages',packages,'medical tool',med in tools,'hospital tool',op in tools)
        if why: print(why)
        print('Status',json.dumps(replies[0],ensure_ascii=False)[:600])
        assert (op in tools)==(len(packages)==2),(packages,why)
        assert (med in tools)==('medical-sdk' in packages),(packages,why)
        assert bool(replies[0].get('dependent',{}).get('active'))==(len(packages)==2)
        print('Registry',packages,len(tools))
    tools,replies=run(current,project,[(op,dict(action='start',revision=0,plan=ward)),(op,dict(action='read'))])
    assert replies[0]['state']==replies[1]['state']
    assert len(replies[0]['state']['links'])==1
    walk=dict(action='route',id='Badge',door='DOOR-1',path=['R204','C1'],role='tester',run=1,commandId='walk')
    step=dict(action='step',seconds=5,role='tester',run=1,commandId='cross')
    _,states=run(current,project,[(op,walk),(op,step),(op,dict(action='read',role='coordinator')),
                                  (op,dict(action='replay',role='tester'))])
    badge=states[1]['state']['devices']['Badge']
    assert badge['walk']['point']==dict(x=370,y=450) and badge['status']=='uncertain'
    assert 'walk' not in states[2]['state']['devices']['Badge']
    assert states[3]['state']==states[1]['state']
    print('MCP door walk at 5 s, coordinator view and replay passed')
    _,changes=run(current,project,[(op,dict(action='read',role='coordinator',run=1,since=2)),
                                   (op,dict(action='read',role='coordinator',run=1,since=1))])
    assert changes[0]==dict(unchanged=True,run=1,seq=2)
    assert changes[1]==states[2]
    print('MCP conditional polling and full refresh passed')
    def manage(action):
        return subprocess.run([sys.executable,engine/'tools/medical-sdk/manager.py','--json',action],
            capture_output=True,text=True,env={**os.environ,'AIVERSE_STUDIO_PLUGIN_HOME':str(current)})
    assert manage('remove').returncode!=0
    assert manage('removeDependent').returncode==0
    assert op not in run(current,project,[])[0]
    assert manage('remove').returncode==0
    assert med not in run(current,project,[])[0]
    assert (project/'.hospital-demo/foundation.sqlite').exists()
    print('MCP start/read and dependency removal passed')
