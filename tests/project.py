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
assert len(floor['entities']) == 46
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
    for chunk in gltf['bufferViews']:
        assert chunk['byteOffset'] + chunk['byteLength'] <= gltf['buffers'][0]['byteLength']
print('46 paired model bindings, GLB buffers and shared SMAA, reflections and volume settings passed')
