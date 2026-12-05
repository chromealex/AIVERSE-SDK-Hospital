"""Site export protocol without bpy: fake per-floor exports, real composition.

    python3 tests/site_scene.py [--headless PATH/TO/aiverse_headless]

With --headless the composed campus project is also loaded by the engine
(road types, roadNetwork, entities and models).
"""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import site_scene
import sync_scene
from campus_example import campus
from scene_ids import entity_id

ORIGIN = [3.5, 2.25]


def fake_export(command, check):
    """Stands in for tools/model.py: one entity per object at its plan position, valid tiny GLBs."""
    assert check
    plan = json.loads(Path(command[2]).read_text())
    stage = Path(command[3])
    items = sync_scene.floor_items(plan, command[5], int(command[4]))
    project = stage / 'Foundation'
    (project / 'maps').mkdir(parents=True)
    (project / 'content').mkdir()
    (project / 'content/a.glb').write_bytes(site_scene.glb([site_scene.flat(0, 0, 1, 1)], [1, 1, 1, 1]))
    (project / 'Foundation.aiverse').write_text('{}')
    rows, entities, types = [], [], {}
    for i, o in enumerate(items):
        key = f'part{i:03}'
        pos = [o['x'] / 100 + ORIGIN[0], o['y'] / 100 + ORIGIN[1]]
        part = 'floor' if o['kind'] == 'room' else o['kind']
        native = entity_id(o['id'], part)
        rows.append(dict(planId=o['id'], part=part, entityId=native, entityIndex=i, type=key, asset='content/a.glb', pos=pos))
        entities.append(dict(id=native, type=key, pos=pos, components=dict(Transform=dict(y=0, scale=1),
                                                                           StaticModel=dict(asset='content/a.glb'))))
        types[key] = dict(view=dict(model='content/a.glb'))
    window = [dict(name='W.Pane1', type='spot', x=ORIGIN[0], z=ORIGIN[1], height=1.78, yaw=106)]
    write = lambda p, v: (project / p).write_text(json.dumps(v))
    write('hospital-scene-bindings.json', dict(schema=2, origin=ORIGIN, map='maps/floor.json', entities=rows))
    write('game.json', dict(maps=[dict(file='maps/floor.json')], lighting=dict(time=.42)))
    write('rules.json', dict(types=types))
    write('maps/floor.json', dict(entities=entities, lights=window))


def main(headless=None):
    plan = campus()
    with tempfile.TemporaryDirectory() as scratch:
        project = Path(scratch)
        (project / '.hospital-demo').mkdir()
        db = sqlite3.connect(project / '.hospital-demo/foundation.sqlite')
        db.execute('CREATE TABLE documents(id TEXT PRIMARY KEY,data TEXT)')
        db.execute('INSERT INTO documents VALUES(?,?)', ('draft', json.dumps(dict(revision=4, plan=plan))))
        db.commit()
        marker, target, built = site_scene.export(project, runner=fake_export)
        assert built and marker['revision'] == 4
        out = target / 'Foundation'
        info = json.loads((out / 'hospital-site.json').read_text())
        assert info['floors'] == [dict(building='B2', level=1), dict(building='B2', level=2), dict(building='B2', level=3),
                                  dict(building='main', level=1), dict(building='main', level=2)], info['floors']
        site_map = json.loads((out / 'maps/site.json').read_text())
        rules = json.loads((out / 'rules.json').read_text())
        floor_items = sum(len(sync_scene.floor_items(plan, b, l)) for b, l in
                          [('B2', 1), ('B2', 2), ('B2', 3), ('main', 1), ('main', 2)])
        kinds = [e['kind'] for e in info['entities']]
        assert kinds.count('floor') == floor_items and kinds.count('helipad') == 2 and kinds.count('parking') == 2
        assert kinds.count('canopy') == 1
        assert len(site_map['entities']) == marker['entities'] == len(info['entities'])
        assert len({e['id'] for e in site_map['entities']}) == len(site_map['entities'])
        assert all(rules['types'][e['type']]['view']['model'] == e['components']['StaticModel']['asset'] for e in site_map['entities'])
        ox, oz = info['origin']
        # A rotated building: H3-B local (0,0) of B2 (x=5000, angle 1) lands at site (50, 0) m, level 3 at 7.2 m.
        row = next(r for r in info['entities'] if r['planId'] == 'H3-B')
        entity = site_map['entities'][row['entityIndex']]
        assert entity['pos'] == [50 + ox, 0 + oz], (entity, ox, oz)
        assert entity['components']['Transform']['y'] == 7.2 and entity['components']['Transform']['yaw'] == 270
        r204 = site_map['entities'][next(r for r in info['entities'] if r['planId'] == 'R204')['entityIndex']]
        assert r204['pos'] == [ox, oz] and r204['components']['Transform']['yaw'] == 0
        roof = next(h for h in info['helipads'] if h['id'] == 'HP-R')
        assert roof['pos'] == [38 + ox, 12 + oz] and roof['elevation'] == round(3 * 3.6 + .05, 3), roof
        net = site_map['roadNetwork']
        assert [(n['x'] - ox, n['z'] - oz) for n in net['nodes']] == [(-40, 4), (-10, 4), (-10, 40)]
        assert net['edges'][1]['stops'] == [dict(at=.1, side=-1)]
        assert rules['roadTypes'] == dict(cellMeters=1)
        assert site_map['size'][0] > 90 and site_map['size'][1] > 100
        for glb in out.rglob('*.glb'):
            assert glb.read_bytes()[:4] == b'glTF'
        texts = ''.join(p.read_text() for p in out.rglob('*.json'))
        assert scratch not in texts and str(Path.home()) not in texts, 'no local paths in the export'
        assert site_scene.export(project, runner=fake_export)[2] is False, 'immutable cache is reused'
        (target / 'ready.json').write_text(json.dumps(dict(marker, sha256='0' * 64)))
        try:
            site_scene.export(project, runner=fake_export)
        except ValueError:
            pass
        else:
            raise AssertionError('Tampered site marker must be rejected')
        if headless:
            result = subprocess.run([headless, '--project', str(out), '--map', 'maps/site.json', '--max-seconds', '5', '--quiet'], capture_output=True,
                                    text=True, timeout=300)
            print(result.stdout[-2000:], result.stderr[-2000:])
            assert result.returncode == 0, result.returncode
            print('Engine loaded the composed campus map')
        print(f"Site export: {len(info['floors'])} floors of 2 buildings, {marker['entities']} entities, "
              f"{len(net['edges'])} engine road edges, 2 helipads, 2 parking lots, 1 canopy")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--headless')
    main(parser.parse_args().headless)
