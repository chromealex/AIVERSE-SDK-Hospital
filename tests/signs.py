"""Signs are textures, never text geometry, and all scene text is English.

Runs without bpy: checks the exporters' sources, the atlas layout, and (when
numpy is present) that a sign quad becomes a textured primitive in the shared
atlas. With Pillow and ENGINE set it also renders the atlas.
"""
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import signs

# 1. No exporter builds text geometry (Blender text objects or font curves).
for name in ('model.py', 'furniture.py', 'project.py', 'site_scene.py'):
    source = (ROOT / 'tools' / name).read_text()
    assert not re.search(r"text_add|'FONT'|curves\.new\([^)]*FONT|\.body\s*=", source), name
    assert not re.search(r"'[^'\n]*[Ѐ-ӿ][^'\n]*'\s*\)?\s*$", source, re.M) or name == 'furniture.py', name
assert not re.search(r"desk\('[^a-z]", (ROOT / 'tools/furniture.py').read_text()), 'desk titles are sign keys'

# 2. Every fixed sign is English ASCII; Cyrillic or other text is rejected.
for key, spec in signs.FIXED.items():
    signs.check_english(spec['text'])
for bad in ('Пост медсестры', 'Регистрация', ''):
    try:
        signs.check_english(bad)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted non-English sign text ' + repr(bad))
assert signs.room_number('R204') == dict(key='room-R204', text='204', shape='number', icon='')
assert signs.room_number('C-1/2')['key'] == 'room-C-1-2'

# 3. Deterministic atlas: squares first, cells inside the texture, one entry per key.
wanted = [signs.sign('nurse-station'), signs.sign('reception'), signs.room_number('R204'), signs.room_number('R205'),
          signs.sign('helipad'), signs.sign('entrance'), signs.sign('nurse-station')]
plan = signs.layout(wanted)
assert plan == signs.layout(list(reversed(wanted)))
assert list(plan['cells'])[0] == 'helipad' and len(plan['cells']) == 6
for key, (u0, v0, u1, v1) in plan['uv'].items():
    assert 0 < u0 < u1 < 1 and 0 < v0 < v1 < 1, key
boxes = list(plan['cells'].values())
for i, (x, y, w, h) in enumerate(boxes):
    assert x + w <= plan['width'] and y + h <= plan['height']
    for (x2, y2, w2, h2) in boxes[i + 1:]:
        assert x + w <= x2 or x2 + w2 <= x or y + h <= y2 or y2 + h2 <= y, 'cells overlap'
try:
    signs.layout([signs.sign('reception'), dict(signs.sign('reception'), text='Front Desk')])
except ValueError:
    pass
else:
    raise AssertionError('One key, two texts')
u0, v0, u1, v1 = plan['uv']['reception']
assert signs.remap([(0, 0), (1, 1)], plan['uv']['reception']) == [(u0, v0), (u1, v1)]

# 4. A sign quad in a floor GLB becomes a textured primitive using the shared atlas.
try:
    import numpy  # noqa: F401
except ImportError:
    print('Sign GLB mapping NOT RUN: numpy unavailable')
else:
    sys.modules.setdefault('finish', type(sys)('finish'))
    sys.modules['finish'].apply_contact = lambda *a, **k: None
    sys.modules['finish'].apply_floor = lambda *a, **k: None
    import project

    def glb(doc, blob):
        text = json.dumps(doc).encode()
        text += b' ' * (-len(text) % 4)
        blob += b'\0' * (-len(blob) % 4)
        return struct.pack('<5I', 0x46546c67, 2, 28 + len(text) + len(blob), len(text), 0x4e4f534a) + text + \
            struct.pack('<II', len(blob), 0x004e4942) + blob

    quad = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    pos = b''.join(struct.pack('<3f', *p) for p in quad)
    nor = b''.join(struct.pack('<3f', 0, 0, 1) for _ in quad)
    uv = b''.join(struct.pack('<2f', *p) for p in [(0, 1), (1, 1), (1, 0), (0, 0)])
    idx = b''.join(struct.pack('<I', i) for i in (0, 1, 2, 0, 2, 3))
    blob = pos + nor + uv + idx
    offsets = [0, len(pos), len(pos) + len(nor), len(pos) + len(nor) + len(uv)]
    doc = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0])],
               nodes=[dict(name='DESK-1', children=[1, 2]), dict(mesh=0), dict(mesh=1)],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3, material=0)]),
                       dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1), indices=3, material=1)])],
               materials=[dict(name='HospitalSign:nurse-station'), dict(name='9aa58e', pbrMetallicRoughness={})],
               accessors=[dict(bufferView=0, componentType=5126, count=4, type='VEC3'),
                          dict(bufferView=1, componentType=5126, count=4, type='VEC3'),
                          dict(bufferView=2, componentType=5126, count=4, type='VEC2'),
                          dict(bufferView=3, componentType=5125, count=6, type='SCALAR')],
               bufferViews=[dict(buffer=0, byteOffset=o, byteLength=n) for o, n in
                            zip(offsets, [len(pos), len(nor), len(uv), len(idx)])],
               buffers=[dict(byteLength=len(blob))])
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / 'ward.glb'
        path.write_bytes(glb(doc, blob))
        name, x, z, data = next(project.pieces(path, plan))
        length = struct.unpack_from('<I', data, 12)[0]
        out = json.loads(data[20:20 + length])
        sign_prim = next(p for p in out['meshes'][0]['primitives'] if 'TEXCOORD_0' in p['attributes'])
        material = out['materials'][sign_prim['material']]
        assert material['name'] == 'HospitalSign:nurse-station'
        assert out['images'] == [dict(uri=signs.ATLAS)], out['images']
        assert out['textures'][material['pbrMetallicRoughness']['baseColorTexture']['index']]['source'] == 0
        acc = out['accessors'][sign_prim['attributes']['TEXCOORD_0']]
        view = out['bufferViews'][acc['bufferView']]
        start = 28 + length + view['byteOffset']
        u0, v0, u1, v1 = plan['uv']['nurse-station']
        for u, v in struct.iter_unpack('<2f', data[start:start + view['byteLength']]):
            assert u0 - 1e-6 <= u <= u1 + 1e-6 and v0 - 1e-6 <= v <= v1 + 1e-6, (u, v)
        assert any('TEXCOORD_0' not in p['attributes'] for p in out['meshes'][0]['primitives'])
        try:
            next(project.pieces(path, signs.layout([signs.sign('reception')])))
        except ValueError as e:
            assert 'missing from the atlas' in str(e)
        else:
            raise AssertionError('Sign without an atlas cell must fail')
    print('Sign GLB mapping: textured quad in the shared atlas, no text geometry')

# 5. Rasterise the atlas when Pillow and the engine font are available.
try:
    import PIL  # noqa: F401
    font = signs.font_path()
except (ImportError, ValueError) as e:
    print('Sign atlas raster NOT RUN:', e)
else:
    with tempfile.TemporaryDirectory() as scratch:
        png = Path(scratch) / signs.ATLAS
        signs.render(plan, png, font)
        from PIL import Image
        image = Image.open(png)
        assert image.size == (plan['width'], plan['height']) and image.mode == 'RGBA'
        x, y, w, h = plan['cells']['nurse-station']
        crop = image.crop((x, y, x + w, y + h))
        greens = sum(1 for r, g, b, a in (crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()) if a and g > 100 and r < 60)
        assert greens > 500, 'nurse station sign carries the green cross'
    print('Sign atlas rendered with the engine UI font')
print(f"Signs: {len(signs.FIXED)} English fixed signs, atlas {plan['width']}x{plan['height']}, textures only")
