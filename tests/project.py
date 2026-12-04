"""Check the native sample's shared Studio and player assets and AA profile."""
import json
from pathlib import Path
import struct

project = Path(__file__).resolve().parents[1] / 'examples/Foundation'
game = json.loads((project / 'game.json').read_text())
rules = json.loads((project / game['rules']).read_text())
floor = json.loads((project / game['maps'][0]['file']).read_text())
fx = game['postfx']
effects = {e['type']: e for e in fx['effects']}
assert fx['hdr'] == 'on' and 'fxaa' not in effects
assert effects['smaa'] == dict(type='smaa', threshold=.055, searchSteps=32, cornerRounding=.2)
assert {'screenSpaceReflections', 'rayTracedReflections'} <= effects.keys()
assert fx['localFog']['enabled'] and len(fx['localFog']['volumes']) == 2
assert all(0 < v['density'] < .15 for v in fx['localFog']['volumes'])
assert 'ambientOcclusion' in effects
assert len(floor['entities']) == 42
# The T between the wards must not split a straight corridor into two
# independently rasterized faces. Its top and skirting follow the same run.
assert sum('.Wall' in t['name'] for t in rules['types'].values()) == 10
tiles = []
windows = []
origin = None
for entity in floor['entities']:
    view = rules['types'][entity['type']]['view']
    assert not view['center'] and not view['fit'] and view['forward'] == '-z'
    assert view['model'] == entity['components']['StaticModel']['asset']
    path = (project / view['model']).resolve()
    assert path.is_relative_to(project)
    data = path.read_bytes()
    magic, version, size, length, kind = struct.unpack_from('<5I', data)
    assert (magic, version, size, kind) == (0x46546c67, 2, len(data), 0x4e4f534a)
    gltf = json.loads(data[20:20+length])
    assert gltf['buffers'][0]['byteLength'] + length + 28 == size
    assert gltf['meshes'][0]['primitives']
    name = rules['types'][entity['type']]['name']
    if name.startswith('WINDOW-'):
        windows.append(name)
        materials = {m.get('name'):m for m in gltf['materials']}
        for finish in ('c8dab9','c3d1bd','738d58','adb978'):
            assert max(materials[finish]['emissiveFactor']) > 0, (name,finish)
    if gltf['nodes'][0]['name'].endswith('.Floor'):
        tiles.append(gltf['nodes'][0]['name'])
        assert len(gltf['images']) == 1 and gltf['images'][0]['mimeType'] == 'image/png'
        image = gltf['bufferViews'][gltf['images'][0]['bufferView']]
        assert data[28+length+image['byteOffset']:][:8] == b'\x89PNG\r\n\x1a\n'
        prim, = [q for q in gltf['meshes'][0]['primitives'] if 'TEXCOORD_0' in q['attributes']]
        pbr = gltf['materials'][prim['material']]['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index'] == 0 and pbr['metallicFactor'] == 0
        assert pbr['roughnessFactor'] == .135

        def values(key, fmt):
            accessor = gltf['accessors'][prim['attributes'][key]]
            view = gltf['bufferViews'][accessor['bufferView']]
            start = 28 + length + view['byteOffset']
            return struct.iter_unpack(fmt, data[start:start+view['byteLength']])
        for (x, _, z), (u, v) in zip(values('POSITION','<3f'), values('TEXCOORD_0','<2f'), strict=True):
            ox, oz = entity['pos']
            if origin is None:
                origin = (ox+x-u*1.5, oz+z-v*1.5)
            assert abs(ox+x-u*1.5-origin[0]) < .001 and abs(oz+z-v*1.5-origin[1]) < .001
    for chunk in gltf['bufferViews']:
        assert chunk['byteOffset'] + chunk['byteLength'] <= gltf['buffers'][0]['byteLength']
assert len(tiles) == 3 and len(windows) == 2
print('42 paired model bindings, GLB buffers and shared SMAA, reflections and volume settings passed')
