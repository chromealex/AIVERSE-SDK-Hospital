"""Check all floor-object orientations without a Blender dependency."""
from pathlib import Path
import re
from PIL import Image

panel = Path(__file__).resolve().parents[1] / 'panel'
names = {p.stem for p in (panel / 'art').glob('*.webp')
         if p.stem[:-1] not in {'lift', 'stairs', 'entrance', 'door', 'window', 'picture', 'rail'}}
index = (panel / 'shadows.js').read_text()
entries = re.findall(r'  (\w+): \[(\w+), (-?\d+), (-?\d+), (\d+), (\d+)\]', index)
assert len(entries) == len(names)
assert {p.stem for p in (panel / 'shadows').glob('*.webp')} == names
for name, imported, x, y, width, height in entries:
    names.remove(name)
    assert name == imported and f"import {name} from './shadows/{name}.webp'" in index
    with Image.open(panel / 'shadows' / (name + '.webp')) as sprite:
        assert sprite.size == (int(width), int(height)), name
        alpha = sprite.getchannel('A')
        assert alpha.getbbox() == (0, 0, *sprite.size), name
        assert alpha.getextrema()[1] <= 119, name
        if name == 'plant0':
            # Leftward foliage, soft intermediate samples, firmer contact at the pot.
            u, v = -int(x), -int(y)
            assert 0 < v < sprite.height and u > .7 * sprite.width
            assert alpha.getpixel((u, v)) > 100
            leaf = alpha.crop((0, 0, u - 50, sprite.height))
            assert 30 < leaf.getextrema()[1] < 95
            assert sum(n > 0 for n in leaf.histogram()[1:]) > 25
assert not names
print(len(entries), 'plan shadow sprites, registration and leaf falloff passed')
