"""Write examples/pitch/cooper-camden.json: the Cooper University Hospital campus in Camden, NJ, as a Hospital SDK
site for a sales discussion.

Source: building outlines, streets, entrances and the heliport come from OpenStreetMap
(© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright), read on 2026-12-05.
OSM points are stored here in 1e-5 degree units relative to 39.94 N, -75.117 E ([lat, lon]).

Each outline is rasterised into axis-aligned rooms on the ground floor, so a diagonal building keeps its shape.
Floors above the ground, heights, the ED drop-off and Tower A (planned, 2028) are assumptions for discussion, not
survey data; the deck marks the schematic as approximate. No Cooper data or drawings were used.

    python3 tools/pitch/cooper_campus.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'examples/pitch/cooper-camden.json'

LAT0, LON0 = 120, 20            # origin of the site: the middle of the main hospital block
CM_LAT = 111.2                  # cm per 1e-5 degree of latitude
CM_LON = 111.2 * math.cos(math.radians(39.9412))   # ≈ 85.2 cm per 1e-5 degree of longitude
CELL = 400                      # raster cell, cm
SIDE = 1                        # drop-off side of the courtyard drive (east, towards the building)


def site(p):
    lat, lon = p
    return ((lon - LON0) * CM_LON, (LAT0 - lat) * CM_LAT)


# Outlines from OpenStreetMap ([lat, lon] in 1e-5 degrees from 39.94, -75.117).
OSM = {
    'main': ('Cooper University Hospital', [[177, 27], [177, 48], [176, 70], [175, 103], [160, 103], [139, 103], [139, 119], [125, 119], [125, 102], [89, 102], [90, 69], [90, 40], [136, 40], [136, -25], [105, -37], [104, 0], [90, 1], [90, -44], [106, -43], [109, -54], [141, -41], [146, -40], [169, -39], [178, -43], [184, -45], [199, -52], [207, -26], [214, -5], [212, 30], [202, 30], [202, 27], [177, 27]]),
    'MDA': ('MD Anderson', [[203, 199], [199, 192], [189, 201], [174, 174], [179, 169], [176, 163], [194, 146], [216, 123], [220, 132], [223, 141], [225, 151], [232, 198], [212, 218], [207, 209], [203, 199]]),
    'SHP': ('Sheridan Pavilion', [[140, 257], [119, 277], [111, 263], [94, 279], [99, 288], [81, 306], [77, 298], [59, 315], [67, 329], [45, 350], [27, 319], [64, 283], [71, 294], [81, 284], [91, 274], [85, 263], [122, 227], [140, 257]]),
    'ERB': ('Education & Research', [[[51, 147], [67, 176], [76, 190], [89, 176], [66, 136], [49, 136], [46, 139], [51, 147]], [[82, 211], [64, 179], [47, 151], [44, 147], [31, 160], [35, 167], [31, 172], [35, 178], [31, 182], [63, 236], [69, 230], [67, 226], [82, 211]]]),
    'CMS': ('Medical School', [[75, -298], [74, -255], [69, -255], [69, -246], [6, -248], [6, -252], [-2, -252], [-1, -294], [15, -293], [15, -305], [47, -304], [47, -293], [58, -293], [58, -298], [75, -298]]),
    'G1': ('Garage 1', [[143, -102], [144, -120], [145, -215], [100, -216], [98, -103], [143, -102]]),
    'G3': ('Garage 3', [[175, 315], [96, 344], [94, 337], [88, 305], [158, 280], [167, 277], [175, 315]]),
    'RMH': ('RMH', [[231, -122], [232, -148], [216, -149], [216, -161], [193, -162], [192, -146], [205, -145], [204, -123], [231, -122]]),
}
# Assumed floors above ground (discussion values, to be replaced by Cooper's drawings).
LEVELS = {'main': 11, 'MDA': 4, 'SHP': 8, 'ERB': 5, 'CMS': 6, 'G1': 7, 'G3': 8, 'RMH': 2, 'TWA': 10}
# Tower A (planned, 2028): "corner of MLK and Haddon Avenue, across from MD Anderson" (press release, Jan 2025).
# Its outline here is a placeholder on the free corner west of Haddon Avenue, south of MLK Blvd.
TOWER_A = ('Tower A · 2028', [[236, 40], [236, 96], [186, 118], [186, 40]])
HELIPAD = [[93, 73], [92, 90], [106, 91], [107, 74]]   # OSM "Cooper Medical Center Heliport", on the main roof


def inside(poly, x, y):
    hit = False
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i - 1], poly[i]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def raster(points):
    """Cells whose centre lies inside the outline, merged into rectangles (runs per row, then equal runs stacked)."""
    poly = [site(p) for p in points]
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, y0 = math.floor(min(xs) / CELL) * CELL, math.floor(min(ys) / CELL) * CELL
    cols, rows = math.ceil((max(xs) - x0) / CELL), math.ceil((max(ys) - y0) / CELL)
    grid = [[inside(poly, x0 + (c + .5) * CELL, y0 + (r + .5) * CELL) for c in range(cols)] for r in range(rows)]
    runs = []
    for r in range(rows):
        c = 0
        while c < cols:
            if grid[r][c]:
                s = c
                while c < cols and grid[r][c] and c - s < 5000 // CELL:
                    c += 1
                runs.append([r, s, c])
            else:
                c += 1
    rects, open_ = [], {}
    for r, a, b in runs:
        key = (a, b)
        if key in open_ and open_[key][1] == r and (r + 1 - open_[key][0]) * CELL <= 5000:
            open_[key][1] = r + 1
        else:
            if key in open_:
                rects.append((key, open_[key]))
            open_[key] = [r, r + 1]
    rects += list(open_.items())
    return [dict(x=int(x0 + a * CELL), y=int(y0 + r0 * CELL), w=int((b - a) * CELL), d=int((r1 - r0) * CELL))
            for (a, b), (r0, r1) in rects]


def node(p):
    x, y = site(p)
    return round(x / 100, 1), round(y / 100, 1)


def campus():
    items, buildings, levels = [], [], []
    hubs = [0]

    def add(o):
        items.append({'angle': 0, **o})

    outlines = dict(OSM, TWA=TOWER_A)
    for bid, (name, pts) in outlines.items():
        building = {} if bid == 'main' else dict(building=bid)
        parts = [r for poly in (pts if isinstance(pts[0][0], list) else [pts]) for r in raster(poly)]
        for i, r in enumerate(parts, 1):
            code = f'{bid}-G{i:02d}'
            add(dict(id=code, code=code, kind='room', name=f'{name} · ground {i}', use='hall', level=1, **r, **building))
        # A lift on the ground and top level makes the height explicit; the roof lobby serves the helipad.
        top = LEVELS[bid]
        core = max(parts, key=lambda r: r['w'] * r['d'])
        if bid == 'main':
            hx, hy = (sum(site(p)[0] for p in HELIPAD) / 4, sum(site(p)[1] for p in HELIPAD) / 4)
            core = min(parts, key=lambda r: abs(r['x'] + r['w'] / 2 - hx) + abs(r['y'] + r['d'] / 2 - hy))
        if bid == 'main':
            # Roof lobby centred on the OSM heliport, with the lift core on its east side.
            roof = dict(x=int(hx - 1500), y=int(hy - 1500), w=3000, d=3000)
            add(dict(id='main-ROOF', code='main-ROOF', kind='room', name='Helipad lobby', use='hall', level=top, **roof))
            lift = dict(x=roof['x'] + 3000, y=roof['y'] + 1300, w=400, d=400)
        else:
            lift = dict(x=core['x'], y=core['y'], w=min(400, core['w']), d=min(400, core['d']))
        # The top floor carries the building height (floors are assumptions until Cooper's drawings are in).
        add(dict(id=f'{bid}-LIFT-{top}', code=f'{bid}-LIFT-{top}', kind='room', name=f'{name} · lift', use='other',
                 level=top, connector='lift', connectorId=f'{bid}-LIFT', **lift, **building))
        entry = dict(id=bid, name=name, site=dict(x=0, y=0, angle=0))
        if bid == 'main':
            entry['roofLoadT'] = 8
        if bid != 'main':
            buildings.append(entry)
        else:
            buildings.insert(0, entry)
        for level in range(2, top + 1):
            levels.append(dict(level=level, **building))
    # Interior hallway from the One Cooper Plaza garage to the main lobby (Cooper's parking page).
    g1 = max((o for o in items if o.get('building') == 'G1' and o['level'] == 1), key=lambda r: r['x'] + r['w'])
    mains = [o for o in items if o.get('building') is None and o['level'] == 1 and o['kind'] == 'room']
    near = min(mains, key=lambda r: abs(r['x'] - (g1['x'] + g1['w'])) + abs(r['y'] + r['d'] / 2 - (g1['y'] + g1['d'] / 2)))
    g1['passageId'] = near['passageId'] = 'HALL-G1'
    # Ground entrance of the main building on the MLK side (OSM entrance "main" at 207, -26).
    ex, ey = site([207, -26])
    main_rooms = [o for o in items if o.get('building') is None and o['level'] == 1 and o['kind'] == 'room']
    door_room = min(main_rooms, key=lambda r: abs(r['y'] - ey) + abs(r['x'] + r['w'] / 2 - ex))
    add(dict(id='ENTRANCE-MAIN', code='ENTRANCE-MAIN', kind='entrance', name='Main entrance', level=1,
             x=door_room['x'] + door_room['w'] // 2 - 110, y=door_room['y'], w=220, d=0))

    # Emergency entrance (assumed): the west wall of the main building facing the open courtyard off Benson St.
    tx, ty = site([110, 40])
    wall = min((r for r in main_rooms if r['y'] <= ty - 110 and ty + 110 <= r['y'] + r['d'] and r['x'] >= tx - CELL),
               key=lambda r: abs(r['x'] - tx))
    add(dict(id='ENTRANCE-ED', code='ENTRANCE-ED', kind='entrance', name='Emergency entrance', level=1,
             x=wall['x'], y=int(ty) - 110, w=0, d=220))

    hx, hy = (sum(site(p)[0] for p in HELIPAD) / 4, sum(site(p)[1] for p in HELIPAD) / 4)
    # Streets (OSM): MLK Blvd, Haddon Ave, Broadway, Benson St, Stevens St, S 6th St and the Cooper Plaza drive.
    pts = {
        'mlk_w': [242, -225], 'mlk_6': [240, -105], 'mlk_m': [239, -48], 'mlk_h': [254, 61], 'mlk_e': [271, 317],
        'had_n': [352, 16], 'had_c': [102, 213], 'had_s': [5, 310],
        'bro_st': [157, -226], 'bro_be': [83, -227], 'bro_s': [-77, -231],
        'ben_6': [82, -105], 'ben_e': [81, 120], 'plaza': [120, 194], 'plaza_n': [143, 232],
        'st_6': [158, -105], 'ben_ed': [82, 18], 'ed_in': [128, 18],
    }
    ids = {k: i for i, k in enumerate(pts, 1)}
    nodes = [dict(id=ids[k], x=node(p)[0], z=node(p)[1]) for k, p in pts.items()]
    edges = []

    def road(a, b, kind):
        edges.append(dict(id=len(edges) + 1, a=ids[a], b=ids[b], type=kind))
    for a, b in [('mlk_w', 'mlk_6'), ('mlk_6', 'mlk_m'), ('mlk_m', 'mlk_h'), ('mlk_h', 'mlk_e')]:
        road(a, b, 'avenue_4')
    for a, b in [('had_n', 'mlk_h'), ('mlk_h', 'had_c'), ('had_c', 'had_s')]:
        road(a, b, 'avenue_4')
    for a, b in [('mlk_w', 'bro_st'), ('bro_st', 'bro_be'), ('bro_be', 'bro_s')]:
        road(a, b, 'avenue_4')
    for a, b in [('bro_be', 'ben_6'), ('ben_6', 'ben_ed'), ('ben_ed', 'ben_e'), ('ben_e', 'plaza'), ('bro_st', 'st_6'), ('st_6', 'mlk_6'),
                 ('st_6', 'ben_6')]:
        road(a, b, 'street_2')
    road('plaza', 'had_c', 'street_2')
    road('plaza', 'plaza_n', 'alley')
    road('ben_ed', 'ed_in', 'alley')
    network = dict(nodes=nodes, edges=edges)
    bay = next(e['id'] for e in edges if (e['a'], e['b']) == (ids['ben_ed'], ids['ed_in']))

    def lot(code, name, kind, p0, p1, spaces, accessible=0, access='ben_6'):
        (ax, ay), (bx, by) = site(p0), site(p1)
        return dict(id=code, code=code, name=name, kind=kind, x=int(min(ax, bx)), y=int(min(ay, by)),
                    w=int(abs(bx - ax)), d=int(abs(by - ay)), spaces=spaces, accessible=accessible, access=ids[access])

    return dict(
        schema=1, seed=663,
        buildings=buildings, levels=levels, items=items,
        site=dict(
            profiles=dict(walkCmS=130, trolleyCmS=90, liftWaitS=30, liftSPerLevel=6, levelHeightCm=420,
                          vehicle=dict(lengthCm=700, widthCm=240, turnRadiusCm=600, speedCmS=500, handoverS=180),
                          helipad=dict(safetyMarginCm=300, approachLengthCm=6000, approachSlopePct=12, handoverS=120)),
            connections=[dict(id='HALL-G1', kind='corridor', widthCm=300)],
            helipads=[dict(id='HP-K', code='HP-K', name='Rooftop helipad', placement='roof', building='main',
                           x=int(hx), y=int(hy), sizeCm=1500, loadT=6, approachDeg=135, room=f"main-LIFT-{LEVELS['main']}")],
            roads=dict(network=network),
            gates=[dict(id='GATE-MLK', name='MLK Blvd', node=ids['mlk_6']), dict(id='GATE-BEN', name='Benson St', node=ids['bro_be'])],
            dropoffs=[dict(id='ED-BAY', code='ED-BAY', kind='ambulance', edge=bay, at=700, side=SIDE,
                           canopy=True, room=wall['code'])],
            parking=[lot('P-ED', 'Short-term ED parking', 'visitor', [118, 23], [93, 38], 8, 1, 'ed_in')]))


if __name__ == '__main__':
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(campus(), ensure_ascii=False, indent=1) + '\n')
    plan = json.loads(OUT.read_text())
    print(OUT.relative_to(ROOT), len(plan['items']), 'items,', len(plan['buildings']), 'buildings')
