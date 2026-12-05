"""Hospital signage as textures, never as text geometry.

Every in-scene sign (room numbers, nurse station, reception, entrances,
helipad, parking and ambulance markings) is a flat quad whose material is
named ``HospitalSign:<key>``. The exporter maps the quad into one shared atlas
per project (``content/hospital-signs.png``), so each texture is stored once.
All scene text is English. Layout needs no imaging library; rasterising uses
Pillow (already required by the export) and the engine UI font.
"""
import json
import math
import os
from pathlib import Path

MATERIAL_PREFIX = 'HospitalSign:'
ATLAS = 'hospital-signs.png'
CELL = {'plate': (512, 128), 'number': (256, 128), 'square': (256, 256)}
ATLAS_WIDTH = 2048
GREEN = (24, 128, 72, 255)
INK = (32, 52, 50, 255)
PLATE = (236, 230, 216, 255)


def room_number(code):
    digits = code[1:] if code[:1] in ('R', 'W') and code[1:].isdigit() else code
    return dict(key='room-' + safe(code), text=digits, shape='number', icon='')


# English texts for every fixed sign. Keys are stable; never derived from the UI language.
FIXED = {
    'nurse-station': dict(text='Nurse Station', shape='plate', icon='cross'),
    'reception': dict(text='Reception', shape='plate', icon=''),
    'entrance': dict(text='Entrance', shape='plate', icon='arrow'),
    'emergency': dict(text='Emergency', shape='plate', icon='cross'),
    'helipad': dict(text='H', shape='square', icon='helipad'),
    'parking': dict(text='P', shape='square', icon='parking'),
    'parking-staff': dict(text='Staff Parking', shape='plate', icon=''),
    'parking-visitor': dict(text='Visitor Parking', shape='plate', icon=''),
    'parking-ambulance': dict(text='Ambulance Only', shape='plate', icon=''),
    'ambulance-bay': dict(text='Ambulance', shape='plate', icon='cross'),
}


def safe(value):
    out = ''.join(c if c.isascii() and (c.isalnum() or c in '-_') else '-' for c in value)
    return out.strip('-')[:48] or 'x'


def sign(key, **override):
    if key not in FIXED:
        raise ValueError('Unknown sign ' + key)
    return dict(key=key, **{**FIXED[key], **override})


def check_english(text):
    if not text or not all(32 <= ord(c) < 127 for c in text):
        raise ValueError('Scene signs use English ASCII text only: ' + repr(text))
    return text


def layout(signs):
    """Deterministic atlas layout: {key: [u0, v0, u1, v1]} in glTF UV space (v down), and size."""
    unique = {}
    for s in signs:
        check_english(s['text'])
        if s['key'] in unique and unique[s['key']] != s:
            raise ValueError('Sign key reused with different content: ' + s['key'])
        unique[s['key']] = s
    x = y = row = 0
    cells = {}
    for key in sorted(unique, key=lambda k: (unique[k]['shape'] != 'square', k)):
        w, h = CELL[unique[key]['shape']]
        if x + w > ATLAS_WIDTH:
            x, y, row = 0, y + row, 0
        cells[key] = (x, y, w, h)
        x += w
        row = max(row, h)
    height = 1 << max(7, math.ceil(math.log2(max(1, y + row))))
    uv = {k: [round((cx + .5) / ATLAS_WIDTH, 6), round((cy + .5) / height, 6), round((cx + w - .5) / ATLAS_WIDTH, 6),
              round((cy + h - .5) / height, 6)] for k, (cx, cy, w, h) in cells.items()}
    return dict(width=ATLAS_WIDTH, height=height, cells=cells, uv=uv, signs=unique)


def font_path():
    engine = os.environ.get('ENGINE')
    if engine and (Path(engine) / 'engine/assets/fonts/ui.ttf').is_file():
        return Path(engine) / 'engine/assets/fonts/ui.ttf'
    raise ValueError('Set ENGINE to the AIVERSE checkout to render sign textures with its UI font')


def render(plan, path, font=None):
    """Rasterise the atlas to PNG with Pillow and the engine UI font."""
    from PIL import Image, ImageDraw, ImageFont
    font = font or font_path()
    image = Image.new('RGBA', (plan['width'], plan['height']), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for key, (x, y, w, h) in plan['cells'].items():
        s = plan['signs'][key]
        icon = s.get('icon', '')
        if icon == 'helipad':
            draw.ellipse((x + 8, y + 8, x + w - 8, y + h - 8), outline=(250, 250, 250, 255), width=10)
            fill = (250, 250, 250, 255)
        elif icon == 'parking':
            draw.rounded_rectangle((x + 6, y + 6, x + w - 6, y + h - 6), radius=28, fill=(28, 84, 160, 255))
            fill = (250, 250, 250, 255)
        else:
            draw.rounded_rectangle((x + 4, y + 4, x + w - 4, y + h - 4), radius=14, fill=PLATE, outline=INK, width=3)
            fill = INK
        left = x + 18
        if icon == 'cross':
            c, arm = h // 2, h // 3
            draw.rectangle((left, y + c - arm, left + 2 * arm, y + c + arm), fill=GREEN)
            draw.rectangle((left + arm * 2 // 3, y + c - arm + 8, left + arm * 4 // 3, y + c + arm - 8), fill=PLATE)
            draw.rectangle((left + 8, y + c - arm // 3, left + 2 * arm - 8, y + c + arm // 3), fill=PLATE)
            left += 2 * arm + 18
        elif icon == 'arrow':
            c = y + h // 2
            draw.polygon([(left, c - 26), (left + 40, c), (left, c + 26)], fill=GREEN)
            left += 58
        size = int(h * (.62 if s['shape'] == 'square' else .5))
        face = ImageFont.truetype(str(font), size)
        while face.getlength(s['text']) > x + w - 18 - left and size > 12:
            size -= 2
            face = ImageFont.truetype(str(font), size)
        if s['shape'] == 'square':
            tx = x + (w - face.getlength(s['text'])) / 2
        else:
            tx = left if icon else x + (w - face.getlength(s['text'])) / 2
        draw.text((tx, y + h / 2), s['text'], font=face, fill=fill, anchor='lm')
    image.save(path, optimize=True)
    return path


def write_manifest(path, signs):
    """Sidecar written by the floor exporter: the signs its quads use."""
    Path(path).write_text(json.dumps(sorted(signs, key=lambda s: s['key']), ensure_ascii=True, indent=1) + '\n')


def remap(uv, cell):
    """Map a quad's 0..1 UVs into its atlas cell."""
    u0, v0, u1, v1 = cell
    return [(u0 + u * (u1 - u0), v0 + v * (v1 - v0)) for u, v in uv]


def retarget_glb(data, old, new, uri):
    """Move the sign UVs of a GLB from one atlas layout to another and point it at ``uri``."""
    import struct
    magic, version, size, length, kind = struct.unpack_from('<5I', data)
    if (magic, version, kind) != (0x46546c67, 2, 0x4e4f534a):
        raise ValueError('Expected a binary glTF 2.0 file')
    doc = json.loads(data[20:20 + length])
    blob = bytearray(data[28 + length:])
    if not any(im.get('uri') == ATLAS or im.get('uri') == uri for im in doc.get('images', [])):
        return data
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            name = doc['materials'][prim['material']].get('name', '')
            if not name.startswith(MATERIAL_PREFIX) or 'TEXCOORD_0' not in prim['attributes']:
                continue
            key = name[len(MATERIAL_PREFIX):].split('.')[0]
            (a0, b0, a1, b1), (c0, d0, c1, d1) = old['uv'][key], new['uv'][key]
            acc = doc['accessors'][prim['attributes']['TEXCOORD_0']]
            view = doc['bufferViews'][acc['bufferView']]
            start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
            for i in range(acc['count']):
                u, v = struct.unpack_from('<2f', blob, start + 8 * i)
                u = c0 + (u - a0) / (a1 - a0) * (c1 - c0)
                v = d0 + (v - b0) / (b1 - b0) * (d1 - d0)
                struct.pack_into('<2f', blob, start + 8 * i, u, v)
    for im in doc['images']:
        if im.get('uri') == ATLAS:
            im['uri'] = uri
    text = json.dumps(doc, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    return struct.pack('<5I', magic, 2, 28 + len(text) + len(blob), len(text), kind) + text + \
        struct.pack('<II', len(blob), 0x004e4942) + bytes(blob)
