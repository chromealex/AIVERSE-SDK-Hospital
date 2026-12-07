"""Export a saved Hospital campus as one native AIVERSE project.

Every floor of every building placed on the site is exported by sync_scene.py
(the same bpy pipeline and immutable cache), then composed into maps/site.json:
floors are rotated and translated by the building placement and lifted by the
level height, the site roads become the engine's own roadNetwork (drop-off bays
as road stops), and helipads, parking lots and canopies become simple flat
models. Nothing is invented: unplaced buildings and floors with fewer than two
rooms are listed as skipped in hospital-site.json.

    python3 tools/site_scene.py "$PROJECT" [--revision N | --published]
"""
import argparse
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import signs
import sync_scene
from floor_elevation import anchors_for, base_cm
from portal_mesh import has_portal, build_portal_walls
from scene_ids import entity_id

SITE_EXPORTER_VERSION = 3


def glb(quads, color, *, name='Site', uvs=None, texture=None, mask=False):
    """A minimal binary glTF from quads (metres, y up). With ``uvs`` and ``texture`` (an external
    image URI) the quads are textured, e.g. a sign cell of the shared atlas."""
    pos, nor, idx, tex = [], [], [], []
    for quad in quads:
        a, b, c, d = quad
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (d[i] - a[i] for i in range(3))
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
        base = len(pos)
        pos += [a, b, c, d]
        nor += [(nx / length, ny / length, nz / length)] * 4
        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    for cell in uvs or []:
        u0, v0, u1, v1 = cell
        # Vertex order of flat(): (x0,z0) (x0,z1) (x1,z1) (x1,z0); image v runs south.
        tex += [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
    p = b''.join(struct.pack('<3f', *v) for v in pos)
    n = b''.join(struct.pack('<3f', *v) for v in nor)
    t = b''.join(struct.pack('<2f', *v) for v in tex)
    i = b''.join(struct.pack('<I', v) for v in idx)
    lo = [min(v[k] for v in pos) for k in range(3)]
    hi = [max(v[k] for v in pos) for k in range(3)]
    material = dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(
        baseColorFactor=color, metallicFactor=0, roughnessFactor=.9))
    attributes = dict(POSITION=0, NORMAL=1)
    if uvs:
        material['name'] = signs.MATERIAL_PREFIX + name
        material['pbrMetallicRoughness']['baseColorTexture'] = dict(index=0)
        if mask:
            material.update(alphaMode='MASK', alphaCutoff=.5)
        attributes['TEXCOORD_0'] = 3
    doc = dict(asset=dict(version='2.0', generator='Hospital SDK site'), scene=0, scenes=[dict(nodes=[0])],
               nodes=[dict(name=name, mesh=0)],
               meshes=[dict(primitives=[dict(attributes=attributes, indices=2, material=0)])],
               materials=[material],
               accessors=[dict(bufferView=0, componentType=5126, count=len(pos), type='VEC3', min=lo, max=hi),
                          dict(bufferView=1, componentType=5126, count=len(nor), type='VEC3'),
                          dict(bufferView=2, componentType=5125, count=len(idx), type='SCALAR')],
               bufferViews=[dict(buffer=0, byteOffset=0, byteLength=len(p)),
                            dict(buffer=0, byteOffset=len(p), byteLength=len(n)),
                            dict(buffer=0, byteOffset=len(p) + len(n), byteLength=len(i))],
               buffers=[dict(byteLength=len(p) + len(n) + len(i) + len(t))])
    if uvs:
        doc['accessors'].append(dict(bufferView=3, componentType=5126, count=len(tex), type='VEC2'))
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(p) + len(n) + len(i), byteLength=len(t)))
        doc.update(images=[dict(uri=texture)], textures=[dict(source=0, sampler=0)],
                   samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)])
    blob = json.dumps(doc, separators=(',', ':')).encode()
    blob += b' ' * (-len(blob) % 4)
    data = p + n + i + t
    data += b'\0' * (-len(data) % 4)
    return (struct.pack('<5I', 0x46546c67, 2, 28 + len(blob) + len(data), len(blob), 0x4e4f534a) + blob +
            struct.pack('<II', len(data), 0x004e4942) + data)


def flat(x0, z0, x1, z1, y=0.02):
    return [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]


def degrees(at):
    """Clockwise rotation of a building placement: free whole degrees in 'deg', else quarter turns."""
    return at['deg'] if 'deg' in at else 90 * at.get('angle', 0)


def turn(deg, x, y):
    """Rotate a local point clockwise on the site (x east, y south) by whole degrees."""
    if deg % 90:
        t = math.radians(deg)
        return x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)
    for _ in range(deg // 90 % 4):
        x, y = -y, x
    return x, y



DRAFTING_SHADES = ([.012, .038, .064, 1], [.021, .061, .088, 1])


def strip_drafting_base(data):
    """Remove the dark drafting surface (and its grid) that a single-floor export puts under its first floor:
    on the site it would float as a large plane at every level. Other primitives and buffers stay as they are."""
    if data[:4] != b'glTF':
        return data
    length = struct.unpack('<I', data[12:16])[0]
    doc = json.loads(data[20:20 + length])
    mats = doc.get('materials', [])
    base = {i for i, m in enumerate(mats) if 'name' not in m
            and m.get('pbrMetallicRoughness', {}).get('baseColorFactor') in DRAFTING_SHADES}
    if not base:
        return data
    for mesh in doc.get('meshes', []):
        mesh['primitives'] = [p for p in mesh['primitives'] if p.get('material') not in base]
    blob = json.dumps(doc, separators=(',', ':')).encode()
    blob += b' ' * (-len(blob) % 4)
    rest = data[20 + length:]
    return struct.pack('<5I', 0x46546C67, 2, 20 + len(blob) + len(rest), len(blob), 0x4E4F534A) + blob + rest


# Floors below a cutaway: one opaque pale massing per building level.
MUTED = [.56, .61, .67, 1]


def site_signs(site):
    """English site signage, all as textures: helipad marking, parking signs, ambulance bay."""
    wanted = []
    if site.get('helipads'):
        wanted.append(signs.sign('helipad'))
    for lot in site.get('parking', []):
        wanted += [signs.sign('parking'), signs.sign('parking-' + lot['kind'])]
    if any(d.get('canopy') for d in site.get('dropoffs', [])):
        wanted.append(signs.sign('ambulance-bay'))
    return wanted


def compose(plan, revision, floors, out, *, skipped=(), render_signs=signs.render, cutaway=None):
    """floors: {(building, level): exported folder containing Foundation/}. Writes out/ (must not exist)."""
    profiles = plan.get('site', {}).get('profiles', {})
    nominal_cm = profiles.get('levelHeightCm', 360)
    level_height = nominal_cm / 100
    anchors = {b['id']: anchors_for(plan, b['id']) for b in plan.get('buildings', []) if 'site' in b}

    def elevation(building, level):
        return base_cm(anchors[building], level, nominal_cm) / 100
    placements = {b['id']: b['site'] for b in plan.get('buildings', []) if 'site' in b}
    site = plan.get('site', {})
    # Site bounds in metres, then shift everything to positive map cells with a margin.
    pts = []
    for (building, level), folder in floors.items():
        at = placements[building]
        rooms = [o for o in plan['items'] if o['kind'] == 'room' and o.get('building', 'main') == building]
        for r in rooms:
            for x, y in ((r['x'], r['y']), (r['x'] + r['w'], r['y']), (r['x'], r['y'] + r['d']), (r['x'] + r['w'], r['y'] + r['d'])):
                tx, ty = turn(degrees(at), x, y)
                pts.append(((tx + at['x']) / 100, (ty + at['y']) / 100))
    for node in site.get('roads', {}).get('network', {}).get('nodes', []):
        pts.append((node['x'], node['z']))
    for lot in site.get('parking', []):
        pts += [(lot['x'] / 100, lot['y'] / 100), ((lot['x'] + lot['w']) / 100, (lot['y'] + lot['d']) / 100)]
    for h in site.get('helipads', []):
        if h['placement'] == 'ground':
            half = h['sizeCm'] / 200
            pts += [(h['x'] / 100 - half, h['y'] / 100 - half), (h['x'] / 100 + half, h['y'] / 100 + half)]
    if not pts:
        raise ValueError('Place at least one building on the site before export')
    margin = 24
    ox = margin - math.floor(min(p[0] for p in pts))
    oz = margin - math.floor(min(p[1] for p in pts))
    width = int(math.ceil(max(p[0] for p in pts))) + ox + margin
    height = int(math.ceil(max(p[1] for p in pts))) + oz + margin
    if width > 2048 or height > 2048:
        raise ValueError('Site larger than 2 km is not exported')

    out.mkdir(parents=True)
    (out / 'maps').mkdir()
    (out / 'content').mkdir()
    # One sign atlas for the whole site: every floor's signs plus the site's own.
    floor_signs = {}
    for key, folder in floors.items():
        manifest = folder / 'Foundation' / 'hospital-signs.json'
        floor_signs[key] = json.loads(manifest.read_text()) if manifest.is_file() else []
    atlas = signs.layout([s for lst in floor_signs.values() for s in lst] + site_signs(site))
    if atlas['signs']:
        render_signs(atlas, out / 'content' / signs.ATLAS)
    types, entities, lights, bindings = {}, [], [], []
    ids = set()
    game = None

    def add(kind, ident, part, asset, pos, transform, extra=None, owner=0):
        native = entity_id(ident, part)
        if native in ids:
            raise ValueError('Duplicate stable native entity ID')
        ids.add(native)
        key = f'site{len(types):04}'
        types[key] = dict(name=f'{kind}:{ident}', view=dict(model=asset, scale=1, forward='-z', center=False,
                                                            fit=False, team='none'), sight=24)
        entities.append(dict(id=native, type=key, owner=owner, pos=[round(pos[0], 4), round(pos[1], 4)],
                             components=dict(Transform=transform, StaticModel=dict(asset=asset))))
        bindings.append(dict(kind=kind, planId=ident, part=part, entityId=native, entityIndex=len(entities) - 1,
                             type=key, asset=asset, pos=entities[-1]['pos'], **(extra or {})))

    def solid(name, prisms, color):
        """Closed prisms (4 corners, bottom, top) as one opaque model, relative to the map origin."""
        quads = []
        for corners, y0, y1 in prisms:
            quads.append([(x, y1, z) for x, z in corners])
            for (ax, az), (bx, bz) in zip(corners, corners[1:] + corners[:1]):
                quads.append([(ax, y0, az), (ax, y1, az), (bx, y1, bz), (bx, y0, bz)])
        path = f'content/site/{name}.glb'
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        (out / path).write_bytes(glb(quads, color, name=name))
        return path

    for (building, level), folder in sorted(floors.items()):
        if cutaway and level > cutaway:
            continue
        # Cutaway: the chosen level is shown whole; every level below it is a calm opaque massing of its rooms,
        # topped just under the slab above, so nothing below shows through or floats.
        if cutaway and level < cutaway:
            at = placements[building]
            prisms = []
            for r in plan['items']:
                if r['kind'] != 'room' or r.get('building', 'main') != building or r.get('level', 1) != level:
                    continue
                corners = []
                for x, y in ((r['x'], r['y']), (r['x'] + r['w'], r['y']), (r['x'] + r['w'], r['y'] + r['d']), (r['x'], r['y'] + r['d'])):
                    tx, ty = turn(degrees(at), x, y)
                    corners.append(((tx + at['x']) / 100 + ox, (ty + at['y']) / 100 + oz))
                base = elevation(building, level)
                prisms.append((corners, base, elevation(building, level+1) - .12))
            floor_items = [o for o in plan['items'] if o.get('building','main')==building and o.get('level',1)==level]
            for g in build_portal_walls(floor_items):
                x,y,w,d=g['strip']
                corners=[]
                for px,py in ((x,y),(x+w,y),(x+w,y+d),(x,y+d)):
                    tx,ty=turn(degrees(at),px,py)
                    corners.append(((tx+at['x'])/100+ox,(ty+at['y'])/100+oz))
                prisms.append((corners,elevation(building,level),elevation(building,level+1)-.12))
            if prisms:
                key = 'b' + building.encode('utf-8').hex() + f'-l{level}'
                add('floor', f'{building}-{level}', 'massing', solid(f'massing-{key}', prisms, MUTED), (0, 0), dict(y=0),
                    dict(building=building, level=level))
            continue
        project = folder / 'Foundation'
        at = placements[building]
        angle = degrees(at)
        manifest = json.loads((project / 'hospital-scene-bindings.json').read_text())
        rules = json.loads((project / 'rules.json').read_text())
        floor_map = json.loads((project / 'maps/floor.json').read_text())
        game = game or json.loads((project / 'game.json').read_text())
        origin = manifest.get('origin', [0, 0])
        prefix = 'b' + building.encode('utf-8').hex() + f'-f{level}'
        copied = {}
        rows = {r['entityIndex']: r for r in manifest['entities']}

        def place(x, z):
            lx, lz = turn(angle, (x - origin[0]) * 100, (z - origin[1]) * 100)
            return (lx + at['x']) / 100 + ox, (lz + at['y']) / 100 + oz

        for index, entity in enumerate(floor_map['entities']):
            asset = entity['components']['StaticModel']['asset']
            row = rows[index]
            if cutaway and row['part'] == 'roof':
                continue
            if asset not in copied:
                target = f'content/{prefix}/{Path(asset).name}'
                (out / target).parent.mkdir(parents=True, exist_ok=True)
                data = strip_drafting_base((project / asset).read_bytes())
                if floor_signs[(building, level)] and asset.endswith('.glb'):
                    data = signs.retarget_glb(data, signs.layout(floor_signs[(building, level)]), atlas,
                                              '../' + signs.ATLAS)
                (out / target).write_bytes(data)
                copied[asset] = target
            transform = dict(entity['components'].get('Transform', {}))
            transform['y'] = round(transform.get('y', 0) + elevation(building, level), 4)
            # Transform yaw is counter-clockwise; a site quarter turn is clockwise on screen.
            transform['yaw'] = round((transform.get('yaw', 0) - angle) % 360, 4)
            # Keep player ownership (badge and band markers): a map without owned entities ends the match at once.
            add('floor', row['planId'], row['part'], copied[asset], place(*entity['pos']), transform,
                dict(building=building, level=level), owner=entity.get('owner', 0))
        for light in floor_map.get('lights', []):
            x, z = place(light['x'], light['z'])
            moved = dict(light, x=round(x, 4), z=round(z, 4), name=f'{prefix}.{light.get("name", "light")}',
                         height=round(light.get('height', 0) + elevation(building, level), 4))
            if 'yaw' in moved:
                moved['yaw'] = (moved['yaw'] + angle) % 360
            lights.append(moved)

    # Flat site models: helipads, parking lots, drop-off canopies.
    def model(name, quads, color):
        path = f'content/site/{name}.glb'
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        (out / path).write_bytes(glb(quads, color, name=name))
        return path

    def sign_model(key, quads, mask=False):
        path = f'content/site/sign-{key}.glb'
        if not (out / path).exists():
            (out / path).parent.mkdir(parents=True, exist_ok=True)
            (out / path).write_bytes(glb(quads, [1, 1, 1, 1], name=key, uvs=[atlas['uv'][key]] * len(quads),
                                         texture='../' + signs.ATLAS, mask=mask))
        return path

    helipads = []
    if cutaway:
        # No terrain, roads or site furniture in a cutaway: one drafting surface with a 5 m grid under the campus.
        span = max(width, height) * .8
        grid = []
        for k in range(int(-span / 5), int(span / 5) + 1):
            t = k * 5
            grid += [flat(t - .04, -span, t + .04, span, -.1), flat(-span, t - .04, span, t + .04, -.1)]
        add('base', 'drafting', 'surface', model('drafting-surface', [flat(-span, -span, span, span, -.6)], [.012, .038, .064, 1]),
            (width / 2, height / 2), dict(y=0))
        add('base', 'drafting', 'grid', model('drafting-grid', grid, [.021, .061, .088, 1]), (width / 2, height / 2), dict(y=0))
    for h in ([] if cutaway else site.get('helipads', [])):
        half = h['sizeCm'] / 200
        if h['placement'] == 'roof':
            at = placements.get(h['building'])
            if not at:
                continue
            top = max(o.get('level', 1) for o in plan['items'] if o.get('building', 'main') == h['building'])
            tx, ty = turn(degrees(at), h['x'], h['y'])
            x, z, y = (tx + at['x']) / 100 + ox, (ty + at['y']) / 100 + oz, elevation(h['building'], top+1) + .05
        else:
            x, z, y = h['x'] / 100 + ox, h['y'] / 100 + oz, 0
        add('helipad', h['id'], 'pad', model(f'helipad-{h["id"]}', [flat(-half, -half, half, half)], [.16, .2, .22, 1]),
            (x, z), dict(y=round(y, 4)))
        # The H marking is a texture of the shared atlas, never modelled letters.
        add('helipad', h['id'], 'marking', sign_model('helipad', [flat(-half * .9, -half * .9, half * .9, half * .9, .03)], True),
            (x, z), dict(y=round(y, 4)))
        helipads.append(dict(id=h['id'], placement=h['placement'], pos=[round(x, 4), round(z, 4)], elevation=round(y, 3)))
    for lot in ([] if cutaway else site.get('parking', [])):
        w, d = lot['w'] / 100, lot['d'] / 100
        stall = (profiles.get('parking', {}).get('stallWcm', 250) if lot['kind'] != 'ambulance'
                 else profiles.get('vehicle', {}).get('widthCm', 240) + 100) / 100
        along = d if lot.get('angle', 0) else w
        quads = [flat(0, 0, w, d)]
        for k in range(1, int(along / stall)):
            s = k * stall
            quads.append(flat(s - .05, 0, s + .05, d, .03) if not lot.get('angle', 0) else flat(0, s - .05, w, s + .05, .03))
        add('parking', lot['id'], 'lot', model(f'parking-{lot["id"]}', quads, [.23, .24, .25, 1]),
            (lot['x'] / 100 + ox, lot['y'] / 100 + oz), dict(y=0))
        # Painted P and the lot's purpose: textures lying on the surface at its corner.
        add('parking', lot['id'], 'sign-p', sign_model('parking', [flat(0, 0, 2.4, 2.4, .04)], True),
            (lot['x'] / 100 + ox + .4, lot['y'] / 100 + oz + .4), dict(y=0))
        add('parking', lot['id'], 'sign-kind', sign_model('parking-' + lot['kind'], [flat(0, 0, 4.8, 1.2, .04)]),
            (lot['x'] / 100 + ox + 3.2, lot['y'] / 100 + oz + .6), dict(y=0))

    # Roads: the engine's own network, shifted into map cells (1 cell = 1 metre).
    road_network = None
    if site.get('roads') and not cutaway:
        net = json.loads(json.dumps(site['roads']['network']))
        for node in net['nodes']:
            node['x'] += ox
            node['z'] += oz
        stops = {}
        for d in site.get('dropoffs', []):
            stops.setdefault(d['edge'], []).append(dict(at=d['at'] / 1000, side=d['side']))
        for e in net['edges']:
            for key in ('c1', 'c2'):
                if key in e:
                    e[key] = [e[key][0] + ox, e[key][1] + oz] + e[key][2:]
            if e['id'] in stops:
                e['stops'] = e.get('stops', []) + stops[e['id']]
        road_network = net
    canopies = []
    for d in site.get('dropoffs', []):
        if not d.get('canopy') or not road_network:
            continue
        canopies.append(d['id'])
        quads = [[(-3, 4, -2), (-3, 4, 2), (3, 4, 2), (3, 4, -2)], [(-3, 3.8, -2), (3, 3.8, -2), (3, 3.8, 2), (-3, 3.8, 2)]]
        edge = next(e for e in road_network['edges'] if e['id'] == d['edge'])
        a = next(n for n in road_network['nodes'] if n['id'] == edge['a'])
        b = next(n for n in road_network['nodes'] if n['id'] == edge['b'])
        t = d['at'] / 1000
        at = (a['x'] + (b['x'] - a['x']) * t, a['z'] + (b['z'] - a['z']) * t)
        add('canopy', d['id'], 'canopy', model(f'canopy-{d["id"]}', quads, [.82, .84, .86, 1]), at, dict(y=0))
        add('canopy', d['id'], 'sign', sign_model('ambulance-bay', [[(-2, 4.2, -2.05), (-2, 3.2, -2.05), (2, 3.2, -2.05), (2, 4.2, -2.05)]]),
            at, dict(y=0))

    write = lambda path, value: (out / path).write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n')
    road_types = dict(site.get('roads', {}).get('types', {}), cellMeters=1)
    write('Foundation.aiverse', dict(format=1, name='Hospital campus', manifest='game.json'))
    write('game.json', dict(name='Hospital campus', id='org.aiverse.hospital.campus', module='game', version='0.1.0',
                            rules='rules.json', maps=[dict(file='maps/site.json', title='Campus')],
                            **{k: dict(game[k], fogDensity=.0004) if k == 'lighting' else game[k]
                               for k in ('postfx', 'lighting') if game and k in game},
                            # A cutaway has no ground: the engine's map surface is off, the drafting surface is the floor.
                            **({'terrain': {'render': False}} if cutaway else {})))
    # The site has no player-owned markers, so 'noEntities' would end the match on the first frame; a long
    # survive timer keeps the campus open in the player.
    write('rules.json', dict(victory=dict(mode='survive', seconds=86400), types=types, roadTypes=road_types))
    site_map = dict(name='Campus', size=[width, height], players=[dict(name='Demo', team=1), dict(name='Staff', team=2)],
                    terrain=dict(rows=['.' * width] * height), entities=entities, lights=lights,
                    # Clear air over a campus several hundred metres across (the floor default fog greys it out).
                    lighting=dict(time=.5, sunDir=[.35, 1, -.3], fogDensity=.0004))
    if road_network:
        site_map['roadNetwork'] = road_network
    write('maps/site.json', site_map)
    write('hospital-site.json', dict(
        schema=1, exporterVersion=SITE_EXPORTER_VERSION, revision=revision, units='metres', origin=[ox, oz],
        map='maps/site.json', levelHeight=level_height,
        buildings=[dict(id=b, **placements[b]) for b in sorted({b for b, _ in floors})],
        floors=[dict(building=b, level=l) for b, l in sorted(floors)],
        floorElevations=[dict(building=b, level=l, elevationCm=base_cm(anchors[b],l,nominal_cm)) for b,l in sorted(floors)], skipped=list(skipped),
        helipads=helipads, canopies=canopies, roads=len(road_network['edges']) if road_network else 0,
        entities=bindings))
    return len(entities)


def site_dir(project, revision, cutaway=None):
    name = f'site-v{SITE_EXPORTER_VERSION}-l{cutaway}' if cutaway else f'site-v{SITE_EXPORTER_VERSION}'
    return project / '.hospital-demo' / 'scene-cache' / f'v{sync_scene.EXPORTER_VERSION}' / f'r{revision}' / name


def export(project, revision=None, published=False, *, runner=subprocess.run, render_signs=signs.render, cutaway=None):
    project = project.resolve()
    snapshot = sync_scene.read_snapshot(project, revision, published)
    plan, rev = snapshot['plan'], snapshot['revision']
    placed = [b['id'] for b in plan.get('buildings', []) if 'site' in b]
    if any(o.get('building','main') in placed and ('ifcConnectorId' in o or 'ifcLandingCount' in o or str(o.get('connectorId','')).startswith('ifc-vertical-')) for o in plan['items']):
        raise ValueError('Imported vertical connector geometry is not yet supported by campus export')
    floors, skipped = {}, []
    for b in plan.get('buildings', []):
        if 'site' not in b:
            skipped.append(dict(building=b['id'], reason='not placed on the site'))
    # Validate all portal geometry before starting any expensive floor export.
    for building in placed:
        for level in sorted({o.get('level',1) for o in plan['items'] if o.get('building','main')==building and has_portal(o)}):
            items=sync_scene.floor_items(plan,building,level)
            anchors=anchors_for(plan,building)
            nominal=plan.get('site',{}).get('profiles',{}).get('levelHeightCm',360)
            available=base_cm(anchors,level+1,nominal)-base_cm(anchors,level,nominal)
            if any(g['wallHeight']>available for g in build_portal_walls(items)):
                raise ValueError('Thick wall exceeds the available storey height')
    for building in placed:
        levels = sorted({o.get('level', 1) for o in plan['items'] if o.get('building', 'main') == building})
        for level in levels:
            if cutaway and level > cutaway:
                continue
            try:
                sync_scene.floor_items(plan, building, level)
            except ValueError as e:
                if any(has_portal(o) and o.get('building','main')==building and o.get('level',1)==level for o in plan['items']):
                    raise ValueError('Invalid thick-wall floor; campus export stopped') from e
                skipped.append(dict(building=building, level=level, reason=str(e)))
                continue
            _, folder, _ = sync_scene.sync(project, building, level, rev, runner=runner)
            floors[(building, level)] = folder
    target = site_dir(project, rev, cutaway)
    sync_scene.check_path(project, target)
    fingerprint = sync_scene.digest(dict(plan=plan, cutaway=cutaway, floors={f'{b}/{l}': json.loads(sync_scene.read_marker(project, f))
                                                            for (b, l), f in floors.items()}))
    if target.exists():
        marker = json.loads((target / 'ready.json').read_text())
        if marker.get('sha256') != fingerprint:
            raise ValueError('Existing site export does not match the saved revision')
        return marker, target, False
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.site-stage-', dir=target.parent) as tmp:
        stage = Path(tmp) / 'site'
        count = compose(plan, rev, floors, stage / 'Foundation', skipped=skipped, render_signs=render_signs, cutaway=cutaway)
        marker = dict(schema=1, exporterVersion=SITE_EXPORTER_VERSION, revision=rev, sha256=fingerprint, entities=count,
                      projectFile='Foundation/Foundation.aiverse', files=sync_scene.export_hashes(stage))
        (stage / 'ready.json').write_text(json.dumps(marker, ensure_ascii=False) + '\n')
        stage.rename(target)
    return marker, target, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    select = parser.add_mutually_exclusive_group()
    select.add_argument('--revision', type=int)
    select.add_argument('--published', action='store_true')
    parser.add_argument('--level', type=int, help='Cutaway: this floor of every building, the floors below muted, '
                                                  'nothing above, no terrain or roads')
    args = parser.parse_args()
    if args.level is not None and not 1 <= args.level <= 31:
        parser.error('--level must be 1..31')
    marker, target, built = export(args.project, args.revision, args.published, cutaway=args.level)
    print(json.dumps(dict(built=built, project=str(target.relative_to(args.project.resolve()) / marker['projectFile']),
                          entities=marker['entities'], revision=marker['revision']), ensure_ascii=False))


if __name__ == '__main__':
    main()
