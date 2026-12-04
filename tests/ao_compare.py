"""Compare the same fixed-camera RGB captures along three floor contacts."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root = Path(sys.argv[1])


def frame(name):
    with Image.open(root/(name+'.png')) as im:
        assert im.size == (1280, 800)
        return np.asarray(im.convert('RGB'), dtype=float).mean(axis=-1)


base = frame('baseline')
before, after = base-frame('before'), base-frame('after')
for x0, x1, y0, slope in [(235,418,517,-.222), (795,958,397,-.224), (990,1220,350,-.224)]:
    def metrics(diff):
        band = np.array([np.interp(y0+slope*(x-x0)+np.arange(-14,14), np.arange(len(diff)), diff[:, x])
                         for x in range(x0, x1)])
        return band.mean(), band.std(axis=0).mean(), np.abs(np.diff(band, axis=0)).mean()
    old, new = metrics(before), metrics(after)
    print(x0, 'mean, spread, adjacent', np.round(old, 3), '->', np.round(new, 3))
    assert old[0] > 5 and .8*old[0] < new[0] < 1.25*old[0]
    assert new[1] < old[1] and new[2] < .5
