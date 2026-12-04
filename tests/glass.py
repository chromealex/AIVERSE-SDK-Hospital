"""Check sightlines through the actual exported door meshes on all three floors."""
import json
from pathlib import Path
import struct
import sys

examples = Path(__file__).resolve().parents[1] / 'examples'


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def blocked(point, normal, triangle):
    a, b, c = triangle
    u, v = sub(b, a), sub(c, a)
    h = cross(normal, v)
    det = dot(u, h)
    if abs(det) < 1e-10:
        return False
    s = sub(point, a)
    i, j = dot(s, h)/det, dot(normal, cross(s, u))/det
    return min(i, j, 1-i-j) >= -1e-6 and abs(dot(v, cross(s, u))/det) < .09


def inspect(path, count):
    raw = path.read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])

    def values(index, fmt):
        view = doc['bufferViews'][doc['accessors'][index]['bufferView']]
        offset = 28 + size + view['byteOffset']
        return list(struct.iter_unpack(fmt, raw[offset:offset+view['byteLength']]))

    glass, opaque = [], []
    for prim in doc['meshes'][0]['primitives']:
        mat = doc['materials'][prim['material']]
        target = opaque
        if mat.get('name') == 'VisionGlass':
            assert mat['alphaMode'] == 'BLEND' and mat['doubleSided']
            pbr = mat['pbrMetallicRoughness']
            assert 0.1 < pbr['baseColorFactor'][3] < 0.5 and pbr['roughnessFactor'] < .2
            target = glass
        vertices = values(prim['attributes']['POSITION'], '<3f')
        points = [vertices[i] for i, in values(prim['indices'], '<I')]
        target.extend(zip(points[::3], points[1::3], points[2::3]))
    assert len(glass) == count*2, path.name
    for a, b, c in glass:
        n = cross(sub(b, a), sub(c, a))
        length = dot(n, n)**.5
        assert length > .1 and abs(n[1]) < .001
        normal = tuple(t/length for t in n)
        # Test both sides of the pane, away from the entrance safety stripe.
        point = tuple(sum(axis)/3 for axis in zip(a, b, c))
        assert not any(blocked(point, normal, t) for t in opaque), path.name


if len(sys.argv) != 4:
    raise SystemExit('Expected mini, lower and main project directories')
for folder, plan, level in zip(sys.argv[1:], ['mini', 'valley', 'valley'], [1, 0, 1]):
    project = Path(folder)
    items = json.loads((examples / (plan+'.json')).read_text())['items']
    types = json.loads((project/'rules.json').read_text())['types']
    paths = {q['name']: project/q['view']['model'] for q in types.values()}
    openings = [o for o in items if o.get('level', 1) == level and o['kind'] in ('door', 'entrance')]
    assert openings
    for o in openings:
        inspect(paths[o['code']], 2 if o['kind'] == 'entrance' else 1)
    print(plan, level, len(openings), 'glazed assemblies with clear sightlines')
