"""Export an immutable saved Hospital revision to a real native Studio project.

Run with Python that has bpy 4.3, numpy and Pillow; ENGINE must point to the
compatible AIVERSE checkout. Only the local synthetic project's SQLite is read.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
from scene_ids import entity_id
from portal_mesh import build_portal_walls, solid_boxes
EXPORTER_VERSION=3

def read_snapshot(project,revision=None,published=False):
    db=project/'.hospital-demo/foundation.sqlite'
    if db.is_symlink() or db.parent.is_symlink():
        raise ValueError('Invalid project database')
    from contextlib import closing
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        con.execute('BEGIN')
        def read(key):
            row=con.execute('SELECT data FROM documents WHERE id=?',(key,)).fetchone()
            return row[0] if row else None
        raw=read('draft')
        if not raw: raise ValueError('Save a Hospital draft first')
        current=json.loads(raw)
        if published:
            value=read('layout:published')
            if not value: raise ValueError('No published layout')
            revision=int(value)
        if revision is None or revision==current['revision']:
            return current
        if not 1<=revision<=10_000_000: raise ValueError('Invalid revision')
        raw=read('layout:revision:'+str(revision))
        if not raw: raise ValueError('Unknown layout revision')
        record=json.loads(raw)
        if record['revision']!=revision: raise ValueError('Invalid revision record')
        return dict(revision=revision,plan=record['plan'])

def floor_items(plan,building,level):
    if not isinstance(building,str) or not building or len(building.encode('utf-8'))>96:
        raise ValueError('Invalid building ID')
    if not 0<=level<=31: raise ValueError('Invalid floor')
    known={'main'}|{b['id'] for b in plan.get('buildings',[])}
    if building not in known: raise ValueError('Unknown building')
    items=[o for o in plan['items'] if o.get('building','main')==building and o.get('level',1)==level]
    if any('ifcConnectorId' in o or 'ifcLandingCount' in o or str(o.get('connectorId','')).startswith('ifc-vertical-') for o in items):
        raise ValueError('Imported vertical connector geometry is not yet supported')
    build_portal_walls(items)
    if len({o['id'] for o in items})!=len(items) or len({o['code'] for o in items})!=len(items):
        raise ValueError('Fix duplicate object identifiers and codes before export')
    if sum(o['kind']=='room' for o in items)<2:
        raise ValueError('Native player export requires at least two rooms on the selected floor')
    return items

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def target_dir(project,revision,building,level):
    return project/'.hospital-demo'/'scene-cache'/f'v{EXPORTER_VERSION}'/f'r{revision}'/('b'+building.encode('utf-8').hex())/f'f{level}'

def check_path(project,path):
    # Reject symlinks inside the owned cache, including components not yet created.
    for p in (path,*path.parents):
        if p==project: return
        if p.is_symlink(): raise ValueError('Symlink in scene cache')
    raise ValueError('Scene cache outside project')

def file_sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda:src.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()

def export_hashes(folder):
    files={}
    for path in sorted((folder/'Foundation').rglob('*')):
        check_path(folder,path)
        if path.is_file():
            files[path.relative_to(folder).as_posix()]=file_sha256(path)
    return files

def verify_export(folder,items):
    project=folder/'Foundation'
    manifest=json.loads((project/'hospital-scene-bindings.json').read_text())
    game=json.loads((project/'game.json').read_text())
    rules=json.loads((project/'rules.json').read_text())
    scene=json.loads((project/'maps/floor.json').read_text())
    actual=scene['entities']
    expected={o['id'] for o in items}
    rows=manifest['entities']
    if manifest['schema']!=2 or manifest['map']!='maps/floor.json' or len(rows)!=len(actual):
        raise ValueError('Invalid native scene bindings')
    if {r['planId'] for r in rows}!=expected or {r['entityIndex'] for r in rows}!=set(range(len(actual))):
        raise ValueError('Missing or duplicated plan-to-entity bindings')
    checked=set()
    native_ids=set()
    primary=set()
    expected_walls={(p['id'],p['part']) for g in build_portal_walls(items) for p in solid_boxes(g) if not p['primary']}
    actual_walls=set()
    kinds={o['id']:o['kind'] for o in items}
    for r in rows:
        entity=actual[r['entityIndex']]
        asset=r['asset']
        native_id=entity_id(r['planId'],r['part'])
        if r['entityId']!=native_id or entity.get('id')!=native_id or native_id in native_ids:
            raise ValueError('Invalid native entity ID')
        native_ids.add(native_id)
        if r['part'].startswith('portal-wall:'):
            actual_walls.add((r['planId'],r['part']))
        if r['part']==('floor' if kinds[r['planId']]=='room' else kinds[r['planId']]):
            if r['planId'] in primary: raise ValueError('Duplicate primary assembly')
            primary.add(r['planId'])
        if entity['type']!=r['type'] or entity['pos']!=r['pos'] or rules['types'][r['type']]['view']['model']!=asset or entity['components']['StaticModel']['asset']!=asset:
            raise ValueError('Binding disagrees with native map')
        path=project/asset
        if not path.resolve().is_relative_to(project.resolve()) or path.is_symlink() or not path.is_file():
            raise ValueError('Invalid native model path')
        if asset not in checked:
            with path.open('rb') as f:
                if f.read(4)!=b'glTF': raise ValueError('Invalid GLB asset')
            checked.add(asset)
    if primary!=expected: raise ValueError('Missing primary native assembly')
    if actual_walls!=expected_walls: raise ValueError('Missing or unexpected portal wall assembly')
    if not (project/'Foundation.aiverse').is_file() or game['maps'][0]['file']!='maps/floor.json':
        raise ValueError('Invalid native project')
    return len(rows)

def read_marker(project,target):
    path=target/'ready.json'
    check_path(project,path)
    return path.read_text()

def sync(project,building='main',level=1,revision=None,published=False,*,runner=subprocess.run):
    project=project.resolve()
    snapshot=read_snapshot(project,revision,published)
    plan=snapshot['plan']; rev=snapshot['revision']
    items=floor_items(plan,building,level)
    target=target_dir(project,rev,building,level)
    check_path(project,target)
    fingerprint=digest(items)
    def marker(count,folder):
        return dict(schema=2,exporterVersion=EXPORTER_VERSION,revision=rev,building=building,level=level,
                    floorSha256=fingerprint,entities=count,projectFile='Foundation/Foundation.aiverse',
                    files=export_hashes(folder))
    def verify_cache(folder):
        source=folder/'Foundation/hospital-source-floor.json'
        check_path(folder,source)
        if json.loads(source.read_text())!=items: raise ValueError('Source floor changed')
        return marker(verify_export(folder,items),folder)
    if target.exists():
        saved=json.loads(read_marker(project,target))
        if saved!=verify_cache(target):
            raise ValueError('Existing cache does not match the saved revision')
        return saved, target, False
    target.parent.mkdir(parents=True,exist_ok=True)
    check_path(project,target)
    with tempfile.TemporaryDirectory(prefix='.scene-stage-',dir=target.parent) as tmp:
        stage=Path(tmp)/'output'
        stage.mkdir()
        source=Path(tmp)/'snapshot.json'
        source.write_text(json.dumps(plan,ensure_ascii=False))
        runner([sys.executable,str(ROOT/'tools/model.py'),str(source),str(stage),str(level),building],check=True)
        (stage/'Foundation/hospital-source-floor.json').write_text(json.dumps(items,ensure_ascii=False,separators=(',',':'))+'\n')
        record=verify_cache(stage)
        # The intermediate GLB is not required by the native project.
        (stage/'ward.glb').unlink(missing_ok=True)
        (stage/'ready.json').write_text(json.dumps(record,ensure_ascii=False)+'\n')
        # A concurrent worker may have finished the same immutable export first.
        try:
            stage.rename(target)
        except OSError:
            if not target.is_dir(): raise
            saved=json.loads(read_marker(project,target))
            if saved!=verify_cache(target): raise ValueError('Concurrent export mismatch')
            return saved,target,False
    return record,target,True

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path)
    parser.add_argument('--building',default='main')
    parser.add_argument('--level',type=int,default=1)
    select=parser.add_mutually_exclusive_group()
    select.add_argument('--revision',type=int)
    select.add_argument('--published',action='store_true')
    parser.add_argument('--watch',action='store_true',help='Run locally until Ctrl-C; export newly saved revisions')
    args=parser.parse_args()
    if args.watch and args.revision is not None: parser.error('Watch requires a moving revision')
    last=None
    try:
        while True:
            try:
                record,target,built=sync(args.project,args.building,args.level,args.revision,args.published)
                if record['revision']!=last:
                    print(json.dumps({**{k:v for k,v in record.items() if k!='files'},'built':built,'relativeProject':str((target/record['projectFile']).relative_to(args.project.resolve()))},ensure_ascii=False),flush=True)
                    last=record['revision']
            except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError) as e:
                if not args.watch: raise SystemExit('Native scene export failed') from None
                if last!='error': print('Native scene export unavailable; waiting for a valid saved revision',flush=True)
                last='error'
            if not args.watch: break
            time.sleep(2)
    except KeyboardInterrupt:
        pass
if __name__=='__main__': main()
