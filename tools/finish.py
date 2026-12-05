"""Metric, seamless finishes for the Foundation floor assemblies."""
from functools import lru_cache
from io import BytesIO

TILE_METRES = .75
REPEAT = 2


@lru_cache(maxsize=1)
def ceramic():
    import numpy as np
    from PIL import Image

    # Two tiles per axis. Filter the 4 mm joint across the wrap boundary.
    tile = 192
    n = REPEAT * tile
    rng = np.random.default_rng(204)
    y, x = np.indices((n, n))
    edge = np.minimum(x % tile, y % tile)
    distance = np.minimum(edge + .5, tile - .5 - np.maximum(x % tile, y % tile))
    grout = np.clip(1.1 - distance, 0, 1)
    tone = np.array([[0, -3], [-5, -1]])[y // tile, x // tile]
    grain = rng.normal(0, 3.3, (n, n))
    value = 251 + tone + grain - 48 * grout
    data = BytesIO()
    Image.fromarray(value.clip(0, 255).astype('uint8')).convert('RGB').save(data, 'PNG')
    return data.getvalue()


@lru_cache(maxsize=2)
def interior(color):
    import numpy as np
    from PIL import Image

    n = 384
    y, x = np.indices((n, n))
    rng = np.random.default_rng(205)
    if color == 'b3704a':
        row = y // 48
        seam = (y % 48 == 0) | ((x - row * 93) % n == 0)
        grain = np.sin(y * 1.8 + 1.4 * np.sin(2 * np.pi * x / n + row))
        tone = 239 + rng.integers(-10, 12, 8)[row] + 6 * grain - 35 * seam
        value = tone + rng.normal(0, 3, x.shape)
    else:
        thread = np.where((x // 96 + y // 96) % 2, x, y)
        value = 237 + 10 * np.sin(thread * np.pi / 3) + rng.normal(0, 10, x.shape)
    data = BytesIO()
    Image.fromarray(value.clip(0, 255).astype('uint8')).convert('RGB').save(data, 'PNG')
    return data.getvalue()


def apply_floor(doc, block, pbr, points, origin, attributes, emit, color='d6ccbd'):
    # Use plan coordinates so adjacent rooms share the same pattern phase.
    uv = (points[:, [0, 2]] + origin) / (TILE_METRES * REPEAT)
    attributes['TEXCOORD_0'] = emit(uv, 'VEC2')
    png = ceramic() if color == 'd6ccbd' else interior(color)
    doc['images'] = [dict(bufferView=len(doc['bufferViews']), mimeType='image/png')]
    doc['bufferViews'].append(dict(buffer=0, byteOffset=len(block), byteLength=len(png)))
    block.extend(png)
    block.extend(bytes(-len(block) % 4))
    doc['samplers'] = [dict(wrapS=10497, wrapT=10497, minFilter=9987, magFilter=9729)]
    doc['textures'] = [dict(source=0, sampler=0)]
    pbr.update(baseColorTexture=dict(index=0), baseColorFactor=[.54, .48, .43, 1],
               metallicFactor=0, roughnessFactor=.135)
    if color != 'd6ccbd':
        pbr['baseColorFactor'] = [(int(color[i:i+2], 16)/255)**2.2 for i in (0, 2, 4)] + [1]
        pbr['roughnessFactor'] = .33 if color == 'b3704a' else .88


def apply_contact(doc, block, material, receiver, groups, points, attributes, emit):
    """Bake local contacts within one rigid assembly, in metres.

    Project only the supporting faces near the horizontal surface. An elevated
    monitor or flower head must not stamp its silhouette into the tabletop.
    """
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    plane = points[:, 1].max()
    xz = points[:, [0, 2]]
    scale = 320  # about 3 mm per texel
    lo = xz.min(axis=0) - .15
    size = np.ceil((xz.max(axis=0) + .15 - lo) * scale).astype(int)
    mask = Image.new('L', tuple(size))
    draw = ImageDraw.Draw(mask)
    for key, (positions, _, indices, *_) in groups.items():
        if key == receiver:
            continue
        xyz = np.concatenate(positions)
        index = np.concatenate(indices).reshape(-1, 3)
        heights = xyz[index, 1] - plane
        support = index[(heights.min(axis=1) >= -.007) & (heights.max(axis=1) <= .025)]
        if not len(support):
            continue
        pixels = np.rint((xyz[:, [0, 2]] - lo) * scale - .5).astype(int)
        for face in pixels[support]:
            draw.polygon(face.reshape(-1).tolist(), fill=255)
    if not mask.getbbox():
        return
    # A tight contact term plus a fainter skirt. The material's occlusion
    # channel affects indirect illumination only. Direct shadows remain live.
    close = np.asarray(mask.filter(ImageFilter.GaussianBlur(.012 * scale)), dtype=float)
    soft = np.asarray(mask.filter(ImageFilter.GaussianBlur(.048 * scale)), dtype=float)
    ao = np.clip(255 - 1.05 * close - .74 * soft, 28, 255).astype('uint8')
    data = BytesIO()
    Image.fromarray(ao).convert('RGB').save(data, 'PNG')
    png = data.getvalue()
    attributes['TEXCOORD_0'] = emit((xz - lo) * scale / size, 'VEC2')
    images = doc.setdefault('images', [])
    textures = doc.setdefault('textures', [])
    doc.setdefault('samplers', [dict(wrapS=33071, wrapT=33071, minFilter=9987, magFilter=9729)])
    material['occlusionTexture'] = dict(index=len(textures), strength=1)
    textures.append(dict(source=len(images), sampler=0))
    images.append(dict(bufferView=len(doc['bufferViews']), mimeType='image/png'))
    doc['bufferViews'].append(dict(buffer=0, byteOffset=len(block), byteLength=len(png)))
    block.extend(png)
    block.extend(bytes(-len(block) % 4))
