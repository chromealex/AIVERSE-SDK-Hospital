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
# Facade tones per building (neutral, for the model only).
FACADE = {'main': 'e4ddd2', 'MDA': 'd7dde0', 'SHP': 'dcd6cc', 'ERB': 'd2c8b8', 'CMS': 'c9b9a6', 'G1': 'bdbab4', 'G3': 'bdbab4', 'RMH': 'd8c7b2', 'TWA': 'cfe0e2'}
LEVELS = {'main': 11, 'MDA': 4, 'SHP': 8, 'ERB': 5, 'CMS': 6, 'G1': 7, 'G3': 8, 'RMH': 2, 'TWA': 10}
# Tower A (planned, 2028): "corner of MLK and Haddon Avenue, across from MD Anderson" (press release, Jan 2025).
# Its outline here is a placeholder on the free corner west of Haddon Avenue, south of MLK Blvd.
TOWER_A = ('Tower A · 2028', [[236, 54], [218, 92], [184, 74], [202, 36]])   # rotated with Haddon Ave
HELIPAD = [[93, 73], [92, 90], [106, 91], [107, 74]]   # OSM "Cooper Medical Center Heliport", on the main roof


def inside(poly, x, y):
    hit = False
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i - 1], poly[i]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def rot(deg, x, y):
    t = math.radians(deg)
    return x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)


def orient(poly):
    """Whole-degree clockwise angle of the building's own grid: the minimum-area bounding rectangle."""
    def area(deg):
        pts = [rot(-deg, x, y) for x, y in poly]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (max(xs) - min(xs)) * (max(ys) - min(ys))
    best = min(range(90), key=area)
    return 0 if best in (0, 1, 89) else best


def raster(poly, cell, exclude=()):
    """Cells whose centre lies inside the (local) outline and that touch no excluded rectangle, merged into
    rectangles of at most 50 m: runs per row, equal runs stacked."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, y0 = math.floor(min(xs) / cell) * cell, math.floor(min(ys) / cell) * cell
    cols, rows = math.ceil((max(xs) - x0) / cell), math.ceil((max(ys) - y0) / cell)

    def keep(c, r):
        cx, cy = x0 + c * cell, y0 + r * cell
        if any(cx < e['x'] + e['w'] and e['x'] < cx + cell and cy < e['y'] + e['d'] and e['y'] < cy + cell for e in exclude):
            return False
        return inside(poly, cx + cell / 2, cy + cell / 2)
    grid = [[keep(c, r) for c in range(cols)] for r in range(rows)]
    limit = 5000 // cell
    runs = []
    for r in range(rows):
        c = 0
        while c < cols:
            if grid[r][c]:
                s0 = c
                while c < cols and grid[r][c] and c - s0 < limit:
                    c += 1
                runs.append((r, s0, c))
            else:
                c += 1
    rects, open_ = [], {}
    for r, a, b in runs:
        key = (a, b)
        if key in open_ and open_[key][1] == r and r + 1 - open_[key][0] <= limit:
            open_[key][1] = r + 1
        else:
            if key in open_:
                rects.append((key, open_.pop(key)))
            open_[key] = [r, r + 1]
    rects += list(open_.items())
    return [dict(x=int(x0 + a * cell), y=int(y0 + r0 * cell), w=int((b - a) * cell), d=int((r1 - r0) * cell))
            for (a, b), (r0, r1) in rects]


def node(p):
    x, y = site(p)
    return round(x / 100, 1), round(y / 100, 1)


ENGLISH = {'Дверь': 'Door', 'Капельница': 'IV stand', 'Коляска': 'Wheelchair', 'Кресло': 'Chair', 'Кровать': 'Bed',
           'Окно': 'Window', 'Пост': 'Nurse station', 'Тумба': 'Bedside table', 'Шкаф': 'Wardrobe', 'Шлюз': 'Gateway',
           'Северная галерея': 'North corridor', 'Южная галерея': 'South corridor', 'Санузел': 'Bathroom'}


def english(name):
    for ru, en in (('Палата ', 'Room '), ('Санузел ', 'Bathroom '), ('Служебная ', 'Utility ')):
        if name.startswith(ru):
            return en + name[len(ru):]
    return ENGLISH.get(name, name)


def unit(level, ox, oy, prefix):
    """The Ocean B inpatient block (12 rooms with bathrooms, two corridors, central station), moved to (ox, oy) on
    the given level with English names: an example unit, not Cooper's layout."""
    block = json.loads((ROOT / 'examples/ocean-b.json').read_text())
    out = []
    for o in block['items']:
        o = dict(o, id=prefix + o['id'], code=prefix + o['code'] if o['kind'] != 'room' else o['code'].replace('3', str(level), 1) if o['code'][1:2] == '3' else prefix + o['code'],
                 name=english(o.get('name', '')), x=o['x'] + ox, y=o['y'] + oy, level=level)
        o.pop('building', None)
        out.append(o)
    return out, dict(x=ox, y=oy, w=3240, d=2360)


# Interior programme of the two detailed floors per building (an example layout, not Cooper's).
PROGRAM = {'main': ('clinic', 'ward'), 'TWA': ('ward', 'ward'), 'RMH': ('ward', 'ward'), 'MDA': ('clinic', 'clinic'),
           'SHP': ('clinic', 'office'), 'ERB': ('lab', 'lab'), 'CMS': ('office', 'lab'), 'G1': ('garage', 'garage'),
           'G3': ('garage', 'garage')}
DETAILED = (1, 2)
SERIAL = [0]   # item numbers stay unique across every outline and floor
ROOM, CORRIDOR = 700, 260


def furniture(kind, w, d):
    """Pieces of one room type in room coordinates, door on the bottom edge: (kind, x, y, w, d, angle)."""
    if kind == 'ward':
        return [('bed', w // 2 - 57, 26, 115, 220, 0), ('chair', w - 120, 60, 84, 82, 0), ('cabinet', 20, 16, 74, 56, 0),
                ('iv', w // 2 - 130, 100, 48, 48, 0)]
    if kind == 'exam':
        return [('therapy', 50, 40, 110, 210, 0), ('workdesk', w - 200, 30, 154, 78, 0), ('swivel', w - 160, 120, 70, 70, 0),
                ('visitor', w - 270, 130, 70, 74, 0)]
    if kind == 'office':
        return [('workdesk', 50, 40, 154, 78, 0), ('swivel', 90, 130, 70, 70, 0), ('workdesk', w - 210, 40, 154, 78, 0),
                ('swivel', w - 170, 130, 70, 70, 0)]
    if kind == 'lab':
        return [('labbench', 60, 30, 280, 96, 0), ('stool', 110, 140, 54, 62, 0), ('stool', 230, 140, 54, 62, 0),
                ('utility', w - 220, 30, 180, 94, 0)]
    if kind == 'imaging':
        return [('mri', w // 2 - 118, 60, 236, 360, 0)]
    if kind == 'xray':
        return [('xray', w // 2 - 145, 80, 290, 150, 0), ('workdesk', 40, d - 200, 154, 78, 0)]
    if kind == 'waiting':
        return [('couch', 40, 40, 204, 80, 0), ('couch', w - 244, 40, 204, 80, 0), ('plant', w // 2 - 27, 60, 54, 54, 0)]
    if kind == 'station':
        return [('reception', w // 2 - 254, 120, 508, 224, 0)]
    return []


def room_kinds(programme, i):
    """Room type for the i-th room of a floor: wards and clinics get a station every eight rooms."""
    if programme == 'ward':
        return 'station' if i % 8 == 4 else 'ward'
    if programme == 'clinic':
        return ('station', 'exam', 'exam', 'waiting', 'exam', 'xray', 'exam', 'imaging')[i % 8]
    return programme


def layout(poly, level, building, bid, programme, exclude=()):
    """Bands of rooms on both sides of a corridor across the building's own grid, with doors to the corridor,
    windows on the outside and furniture by programme. Only cells fully inside the outline are used."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, y0 = math.floor(min(xs) / 100) * 100, math.floor(min(ys) / 100) * 100
    cols = int((max(xs) - x0) // ROOM)
    band = 2 * ROOM + CORRIDOR

    def ok(x, y, w, d):
        if any(x < e['x'] + e['w'] and e['x'] < x + w and y < e['y'] + e['d'] and e['y'] < y + d for e in exclude):
            return False
        return all(inside(poly, px, py) for px, py in ((x + 1, y + 1), (x + w - 1, y + 1), (x + 1, y + d - 1), (x + w - 1, y + d - 1)))
    out, n = [], SERIAL

    def item(kind, x, y, w, d, angle=0, **extra):
        n[0] += 1
        code = f'{bid}-{level}-{kind[:3].upper()}{n[0]:04d}'
        extra.setdefault('name', kind)
        out.append(dict(id=code, code=code, kind=kind, x=int(x), y=int(y), w=int(w), d=int(d), angle=angle,
                        level=level, **extra, **building))
        return out[-1]
    if programme == 'garage':
        cells = raster(poly, 1000, exclude)
        for r in cells:
            item('room', r['x'], r['y'], r['w'], r['d'], use='hall', name='Parking deck')
        # Double-loaded parking bays: 2.5 x 5 m stalls either side of a 6 m aisle, about four in five taken.
        for r in cells:
            for band in range(int(r['d'] // 1000)):
                for row, (dy, angle) in enumerate(((20, 0), (520, 2))):
                    y = r['y'] + band * 1000 + dy
                    for k in range(int((r['w'] - 20) // 250)):
                        if (r['x'] // 250 + k * 7 + y // 500 * 3 + level) % 5:
                            item('car', r['x'] + 30 + k * 250, y, 190, 460, angle, name='Parked car')
        return out
    rooms = 0
    by = y0
    while by + band <= max(ys) + 1:
        cy = by + ROOM
        run = []
        for c in range(cols + 1):
            cx = x0 + c * ROOM
            if c < cols and ok(cx, cy, ROOM, CORRIDOR):
                run.append(cx)
                continue
            if run:   # close a corridor run, split at 50 m
                start = run[0]
                while start <= run[-1]:
                    length = min(run[-1] + ROOM - start, 4900 // ROOM * ROOM)
                    item('room', start, cy, length, CORRIDOR, use='hall', name='Corridor')
                    start += length
                for rx in run:
                    for top in (True, False):
                        ry = by if top else cy + CORRIDOR
                        if not ok(rx, ry, ROOM, ROOM):
                            continue
                        kind = room_kinds(programme, rooms)
                        rooms += 1
                        room = item('room', rx, ry, ROOM, ROOM, use='ward' if kind == 'ward' else 'other',
                                    name=kind.capitalize())
                        door_y = ry + ROOM if top else ry
                        item('door', rx + ROOM // 2 - 55, door_y, 110, 0)
                        outer = ry if top else ry + ROOM
                        if not ok(rx, outer - ROOM if top else outer, ROOM, ROOM):
                            item('window', rx + ROOM // 2 - 90, outer, 180, 0)
                        for k, fx, fy, fw, fd, a in furniture(kind, ROOM, ROOM):
                            if top:
                                item(k, rx + fx, ry + fy, fw, fd, a)
                            else:   # mirror: door on the top edge
                                item(k, rx + ROOM - fx - fw, ry + ROOM - fy - fd, fw, fd, (a + 2) % 4)
                run = []
        by += band
    return out


def campus():
    items, buildings, levels = [], [], []

    def add(o):
        items.append({'angle': 0, **o})

    outlines = dict(OSM, TWA=TOWER_A)
    hx, hy = (sum(site(p)[0] for p in HELIPAD) / 4, sum(site(p)[1] for p in HELIPAD) / 4)
    for bid, (name, pts) in outlines.items():
        polys = pts if isinstance(pts[0][0], list) else [pts]
        world = [[site(p) for p in poly] for poly in polys]
        allpts = [p for poly in world for p in poly]
        deg = 0 if bid == 'main' else orient(allpts)
        cx = 0 if bid == 'main' else round(sum(p[0] for p in allpts) / len(allpts))
        cy = 0 if bid == 'main' else round(sum(p[1] for p in allpts) / len(allpts))
        local = [[rot(-deg, x - cx, y - cy) for x, y in poly] for poly in world]
        building = {} if bid == 'main' else dict(building=bid)
        top = LEVELS[bid]
        cell = 1000
        reserved = []
        if bid == 'main':
            # Top floor: an example inpatient unit in the north-east wing, the helipad lobby and its lift.
            # Top floor: the helipad lobby and its lift. The example unit is a separate interior project, so every
            # building on the campus keeps a closed roof.
            block = []
            roof = dict(x=int(hx - 1500), y=int(hy - 1500), w=3000, d=3000)
            lift = dict(x=roof['x'] + 3000, y=roof['y'] + 1300, w=400, d=400)
            reserved = [roof, lift]
        for level in range(1, top + 1):
            if level in DETAILED:
                detailed = [o for poly in local for o in layout(poly, level, building, bid, PROGRAM[bid][level - 1],
                                                                reserved if level == top else ())]
                if sum(o['kind'] == 'room' for o in detailed) >= 2:
                    for o in detailed:
                        items.append(o)
                    if level > 1:
                        levels.append(dict(level=level, **building))
                    continue
            parts = [r for poly in local for r in raster(poly, cell, reserved if level == top else ())]
            if len(parts) == 1:   # the native player needs two rooms per floor: split along the longer side
                r = parts[0]
                if r['w'] >= r['d']:
                    half = r['w'] // 2 // 100 * 100
                    parts = [dict(r, w=half), dict(r, x=r['x'] + half, w=r['w'] - half)]
                else:
                    half = r['d'] // 2 // 100 * 100
                    parts = [dict(r, d=half), dict(r, y=r['y'] + half, d=r['d'] - half)]
            for i, r in enumerate(parts, 1):
                code = f'{bid}-{level}-{i:02d}'
                # Massing floors: full-height facade walls; the top floor carries a roof, except where the main
                # building's example unit is left open to look into.
                add(dict(id=code, code=code, kind='room', name=f'{name} · level {level}', use='hall', level=level,
                         shell=405, facade=FACADE.get(bid, 'd9d2c6'), **({'roof': True} if level == top else {}),
                         **r, **building))
            if level > 1:
                levels.append(dict(level=level, **building))
        if bid == 'main':
            for o in block:
                items.append(o)
            add(dict(id='main-ROOF', code='main-ROOF', kind='room', name='Helipad lobby', use='hall', level=top, shell=405,
                     facade=FACADE['main'], roof=True, **roof))
        else:
            lift = None
        # The top-floor lift: on the main building it serves the roof pad (it sits beside the lobby).
        if lift:
            add(dict(id=f'{bid}-LIFT-{top}', code=f'{bid}-LIFT-{top}', kind='room', name=f'{name} · lift', use='other',
                     level=top, connector='lift', connectorId=f'{bid}-LIFT', shell=405, facade=FACADE[bid], roof=True,
                     **lift, **building))
        entry = dict(id=bid, name=name, site=dict(x=cx, y=cy, angle=0, **({'deg': deg} if deg else {})))
        if bid == 'main':
            entry['roofLoadT'] = 8
            buildings.insert(0, entry)
        else:
            buildings.append(entry)

    # Interior hallway from the One Cooper Plaza garage to the main lobby (Cooper's parking page).
    g1 = [o for o in items if o.get('building') == 'G1' and o['level'] == 1]
    g1_east = max(g1, key=lambda r: rot(next(b['site'].get('deg', 0) for b in buildings if b['id'] == 'G1'), r['x'] + r['w'], 0)[0])
    mains = [o for o in items if o.get('building') is None and o['level'] == 1 and o['kind'] == 'room']
    gx, gy = site([120, -100])
    near = min(mains, key=lambda r: abs(r['x'] - gx) + abs(r['y'] + r['d'] / 2 - gy))
    g1_east['passageId'] = near['passageId'] = 'HALL-G1'
    # Ground entrance of the main building on the MLK side (OSM entrance "main" at 207, -26).
    ex, ey = site([207, -26])
    door_room = min(mains, key=lambda r: abs(r['y'] - ey) + abs(r['x'] + r['w'] / 2 - ex))
    add(dict(id='ENTRANCE-MAIN', code='ENTRANCE-MAIN', kind='entrance', name='Main entrance', level=1,
             x=door_room['x'] + door_room['w'] // 2 - 110, y=door_room['y'], w=220, d=0))
    # Emergency entrance (assumed): the west wall of the main building facing the open courtyard off Benson St.
    tx, ty = site([110, 40])
    wall = min((r for r in mains if r['d'] >= 300), key=lambda r: abs(r['x'] - tx) + abs(r['y'] + r['d'] / 2 - ty))
    add(dict(id='ENTRANCE-ED', code='ENTRANCE-ED', kind='entrance', name='Emergency entrance', level=1,
             x=wall['x'], y=wall['y'] + wall['d'] // 2 - 110, w=0, d=220, angle=1))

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
