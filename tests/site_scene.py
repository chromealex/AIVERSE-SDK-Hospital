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
import signs
import struct
import zlib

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
    # Room-number signs as a textured quad on the floor's own atlas, like project.publish.
    numbers = [signs.room_number(o['code']) for o in items if o['kind'] == 'room']
    floor_atlas = signs.layout(numbers)
    signs.write_manifest(project / 'hospital-signs.json', numbers)
    first = numbers[0]['key']
    (project / 'content/sign.glb').write_bytes(site_scene.glb([site_scene.flat(0, 0, 1, 1)], [1, 1, 1, 1], name=first,
                                                              uvs=[floor_atlas['uv'][first]], texture=signs.ATLAS))
    sign_part = dict(planId=items[0]['id'], part='number', type='sign', asset='content/sign.glb', pos=list(ORIGIN))
    rows.append(dict(sign_part, entityId=entity_id(items[0]['id'], 'number'), entityIndex=len(entities)))
    entities.append(dict(id=rows[-1]['entityId'], type='sign', pos=list(ORIGIN),
                         components=dict(Transform=dict(y=0, scale=1), StaticModel=dict(asset='content/sign.glb'))))
    types['sign'] = dict(view=dict(model='content/sign.glb'))
    window = [dict(name='W.Pane1', type='spot', x=ORIGIN[0], z=ORIGIN[1], height=1.78, yaw=106)]
    write = lambda p, v: (project / p).write_text(json.dumps(v))
    write('hospital-scene-bindings.json', dict(schema=2, origin=ORIGIN, map='maps/floor.json', entities=rows))
    write('game.json', dict(maps=[dict(file='maps/floor.json')], lighting=dict(time=.42)))
    write('rules.json', dict(types=types))
    write('maps/floor.json', dict(entities=entities, lights=window))


def stub_render(plan, path):
    """A blank PNG of the atlas size when Pillow or the engine font is unavailable."""
    w, h = plan['width'], plan['height']
    raw = b''.join(b'\0' + b'\0\0\0\0' * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', w, h, 8, 6, 0, 0, 0)) +
                     chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def main(headless=None):
    plan = campus()
    with tempfile.TemporaryDirectory() as scratch:
        project = Path(scratch)
        (project / '.hospital-demo').mkdir()
        db = sqlite3.connect(project / '.hospital-demo/foundation.sqlite')
        db.execute('CREATE TABLE documents(id TEXT PRIMARY KEY,data TEXT)')
        db.execute('INSERT INTO documents VALUES(?,?)', ('draft', json.dumps(dict(revision=4, plan=plan))))
        db.commit()
        try:
            import PIL  # noqa: F401
            signs.font_path()
            render = signs.render
        except (ImportError, ValueError):
            render = stub_render
        marker, target, built = site_scene.export(project, runner=fake_export, render_signs=render)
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
        assert kinds.count('floor') == floor_items + 5, 'one sign part per fake floor'
        assert kinds.count('helipad') == 4 and kinds.count('parking') == 6 and kinds.count('canopy') == 2
        # Signs are textures from one site atlas, stored once; floor sign UVs moved into it.
        atlases = list(out.rglob(signs.ATLAS))
        assert atlases == [out / 'content' / signs.ATLAS], atlases
        site_atlas = signs.layout([s for f in info['floors'] for s in []] + json.loads(
            json.dumps([signs.room_number(o['code']) for b, l in [('B2', 1), ('B2', 2), ('B2', 3), ('main', 1), ('main', 2)]
                        for o in sync_scene.floor_items(plan, b, l) if o['kind'] == 'room'])) + site_scene.site_signs(plan['site']))
        for row in info['entities']:
            data = (out / row['asset']).read_bytes()
            length = struct.unpack_from('<I', data, 12)[0]
            doc = json.loads(data[20:20 + length])
            for image in doc.get('images', []):
                assert image['uri'] == '../' + signs.ATLAS, (row['asset'], image)
            for prim in doc['meshes'][0]['primitives']:
                name = doc['materials'][prim['material']]['name']
                assert not any(ord(c) > 127 for c in name)
                if 'TEXCOORD_0' not in prim['attributes']:
                    continue
                key = name[len(signs.MATERIAL_PREFIX):]
                u0, v0, u1, v1 = site_atlas['uv'][key]
                acc = doc['accessors'][prim['attributes']['TEXCOORD_0']]
                view = doc['bufferViews'][acc['bufferView']]
                start = 28 + length + view['byteOffset']
                for u, v in struct.iter_unpack('<2f', data[start:start + view['byteLength']]):
                    assert u0 - 1e-5 <= u <= u1 + 1e-5 and v0 - 1e-5 <= v <= v1 + 1e-5, (row['asset'], key, u, v)
        assert {r['part'] for r in info['entities'] if r['kind'] == 'helipad'} == {'pad', 'marking'}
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
        # Cutaway at level 2: no floor above 2, level 1 one opaque massing per building, no terrain or ground.
        cut_marker, cut_target, _ = site_scene.export(project, runner=fake_export, render_signs=render, cutaway=2)
        cut = cut_target / 'Foundation'
        cut_info = json.loads((cut / 'hospital-site.json').read_text())
        cut_map = json.loads((cut / 'maps/site.json').read_text())
        cut_game = json.loads((cut / 'game.json').read_text())
        levels = {r['level'] for r in cut_info['entities'] if r['kind'] == 'floor'}
        assert levels == {1, 2}, levels
        assert 'roadNetwork' not in cut_map and not cut_info['helipads']
        assert {r['kind'] for r in cut_info['entities']} == {'floor', 'base'}
        assert cut_game['terrain'] == {'render': False}, 'the engine map surface is off in a cutaway'
        assert cut_map['lighting']['fogDensity'] < .001
        lower = [r for r in cut_info['entities'] if r['kind'] == 'floor' and r['level'] == 1]
        assert lower and all(r['part'] == 'massing' for r in lower), lower
        assert len(lower) == len({r['building'] for r in lower}), 'one massing per building level'
        for row in lower:
            data = (cut / row['asset']).read_bytes()
            doc = json.loads(data[20:20 + struct.unpack_from('<I', data, 12)[0]])
            assert all(m.get('alphaMode', 'OPAQUE') == 'OPAQUE' and m['pbrMetallicRoughness']['baseColorFactor'] == site_scene.MUTED
                       for m in doc['materials'])
            top = doc['accessors'][0]['max'][1]
            assert top < cut_info['levelHeight'], 'the massing stays under the slab of the cut floor'
        assert 'terrain' not in json.loads((out / 'game.json').read_text()), 'the full site keeps its ground'
        assert cut_target != target
        # H15b.1: keep the original legacy acceptance and export a second
        # immutable revision with nonuniform and per-building floor offsets.
        raised = json.loads(json.dumps(plan))
        anchors = {'main': {1: 0, 2: 430}, 'B2': {1: 150, 2: 510, 3: 955}}
        raised['levels'] = [dict(building=b, level=l, elevationCm=e)
                            for b, levels in anchors.items() for l, e in levels.items()]
        db.execute("UPDATE documents SET data=? WHERE id='draft'", (json.dumps(dict(revision=5, plan=raised)),))
        db.commit()
        _, raised_target, _ = site_scene.export(project, runner=fake_export, render_signs=render)
        raised_out = raised_target / 'Foundation'
        raised_info = json.loads((raised_out / 'hospital-site.json').read_text())
        raised_map = json.loads((raised_out / 'maps/site.json').read_text())
        assert raised_info['exporterVersion'] == 2
        assert {(r['building'], r['level']): r['elevationCm'] for r in raised_info['floorElevations']} == {
            (b,l): e for b, levels in anchors.items() for l,e in levels.items()}
        for row in raised_info['entities']:
            if row['kind'] == 'floor':
                entity = raised_map['entities'][row['entityIndex']]
                assert abs(entity['components']['Transform']['y'] - anchors[row['building']][row['level']]/100) < 1e-6
        roof = next(h for h in raised_info['helipads'] if h['placement']=='roof')
        roof_source = next(h for h in raised['site']['helipads'] if h['id']==roof['id'])
        expected_roof = max(anchors[roof_source['building']].values())/100 + raised_info['levelHeight'] + .05
        assert abs(roof['elevation'] - expected_roof) < .001
        _, raised_cut_target, _ = site_scene.export(project, runner=fake_export, render_signs=render, cutaway=2)
        raised_cut = raised_cut_target / 'Foundation'
        raised_cut_info = json.loads((raised_cut / 'hospital-site.json').read_text())
        for row in raised_cut_info['entities']:
            if row['kind']=='floor' and row['part']=='massing':
                data=(raised_cut / row['asset']).read_bytes()
                doc=json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
                assert abs(doc['accessors'][0]['max'][1]-(anchors[row['building']][2]/100-.12)) < .001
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
