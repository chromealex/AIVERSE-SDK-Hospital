"""Measure GLB supports and tabletop occlusion on mini, Valley lower and main."""
import json
import struct
import sys
from collections import Counter
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

examples = Path(__file__).resolve().parents[1] / 'examples'
supports = Counter()
surfaces = Counter()
required = {'desk': 2, 'reception': 2, 'table': 1, 'window': 1, 'workdesk': 1,
            'labbench': 1, 'galley': 1, 'coffee': 1, 'meeting': 1, 'cafe': 1}


def check(project, preset, level):
    plan = json.loads((examples / preset).read_text())
    objects = {q['code']: q for q in plan['items'] if q.get('level', 1) == level}
    types = json.loads((project / 'rules.json').read_text())['types']
    scene = json.loads((project / 'maps/floor.json').read_text())
    assert scene['lighting']['sunDir'] == [.65, 1, -.22]
    seen = set()
    for entity in scene['entities']:
        desc = types[entity['type']]
        code = desc['name']
        if code not in objects:
            continue
        kind = objects[code]['kind']
        if kind in {'room', 'door', 'entrance', 'wall'}:
            continue
        seen.add(code)
        data = (project / desc['view']['model']).read_bytes()
        size = struct.unpack_from('<I', data, 12)[0]
        doc = json.loads(data[20:20+size])

        def view(index):
            buf = doc['bufferViews'][index]
            start = 28 + size + buf.get('byteOffset', 0)
            return data[start:start+buf['byteLength']]

        def points(attrs, name, dims):
            accessor = doc['accessors'][attrs[name]]
            return np.frombuffer(view(accessor['bufferView']), '<f4').reshape(-1, dims)

        geometry = {}
        planes = []
        for prim in doc['meshes'][0]['primitives']:
            attrs = prim['attributes']
            mat = doc['materials'][prim['material']]
            xyz = points(attrs, 'POSITION', 3)
            geometry[mat['name']] = xyz
            if 'occlusionTexture' not in mat:
                continue
            plane = mat['name']
            planes.append(plane)
            uv = points(attrs, 'TEXCOORD_0', 2)
            assert len(uv) == len(xyz) and uv.min() >= 0 and uv.max() <= 1
            texture = doc['textures'][mat['occlusionTexture']['index']]
            image = doc['images'][texture['source']]
            with Image.open(BytesIO(view(image['bufferView']))) as im:
                lo, hi = im.convert('L').getextrema()
                assert lo < 190 and hi == 255, (code, plane, lo, hi)
        assert len(planes) == required.get(kind, 0), (code, planes)
        surfaces[kind] += len(planes)
        if kind == 'window':
            continue
        xyz = np.vstack(list(geometry.values()))
        if kind in ('desk', 'reception'):
            # Projected placement bounds include cabinet backs and foliage, in centimetres.
            xz = xyz[:, [0, 2]] * 100
            np.testing.assert_array_equal(np.floor(xz.min(axis=0)), [-256, -129])
            np.testing.assert_array_equal(np.ceil(xz.max(axis=0)), [256, 101])
        gap = xyz[:, 1].min() - .14
        assert abs(gap) < .0005, (code, gap)
        # Check each support separately. A pair of rear tyres can otherwise
        # hide front casters suspended above the floor.
        feet = xyz[xyz[:, 1] < .1405][:, [0, 2]]
        if kind in {'chair', 'wheelchair', 'bed', 'coffee', 'sofa', 'visitor', 'berry', 'stool'}:
            assert len(set(map(tuple, feet > 0))) == 4, (code, 'missing corner')
        if kind in ('iv', 'stand', 'swivel'):
            radius = np.linalg.norm(feet, axis=1)
            assert radius.min() > .10, code
            angles = np.sort(np.arctan2(feet[:, 0], feet[:, 1]))
            gaps = np.diff(np.r_[angles, angles[0] + 2*np.pi])
            assert sum(gaps > .55) == (3 if kind == 'stand' else 5), (code, gaps.max())
        if kind in ('desk', 'reception', 'table'):
            plane = 'f0e2ce' if kind == 'table' else 'eee6d7'
            assert abs(geometry['e3dcca'][:, 1].min() - geometry[plane][:, 1].max()) < .0005, code
        supports[kind] += 1
    assert seen == {code for code, q in objects.items() if q['kind'] not in {'room','door','entrance','wall'}}


if __name__ == '__main__':
    mini, lower, main = map(Path, sys.argv[1:])
    check(mini, 'mini.json', 1)
    check(lower, 'valley.json', 0)
    check(main, 'valley.json', 1)
    assert len(supports) == 32 and all(surfaces[k] for k in required)
    print(sum(supports.values()), 'grounded assemblies,', len(supports), 'kinds,',
          sum(surfaces.values()), 'contact maps')
