"""Site outlines follow rooms, not bounding boxes: two L-shaped buildings whose boxes overlap but whose rooms do not
are not reported as overlapping, real overlap still is, and the Cooper pitch campus (OSM outlines rasterised into
rooms) validates with no site issues.

    python3 tests/site_outline.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward


def room(code, building, x, y, w, d):
    extra = {} if building == 'main' else dict(building=building)
    return dict(id=code, code=code, kind='room', use='hall', name=code, x=x, y=y, w=w, d=d, angle=0, level=1, **extra)


def plan(shift):
    # main: an L (top bar + left leg); B: an L placed in the notch, its box overlapping main's box.
    items = [room('A1', 'main', 0, 0, 3000, 1000), room('A2', 'main', 0, 1000, 1000, 2000),
             room('B1', 'B', 1500 - shift, 1500, 1500, 500), room('B2', 'B', 2500 - shift, 1100, 500, 400)]
    return dict(schema=1, seed=1, items=items,
                buildings=[dict(id='main', name='Main', site=dict(x=0, y=0, angle=0)),
                           dict(id='B', name='B', site=dict(x=0, y=0, angle=0))],
                site=dict(connections=[]))


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        site_issues = lambda p: [i for i in service(dict(action='validate', plan=p, role='coordinator'))['issues'] if i.get('site')]
        assert not any('пересекаются' in i['message'] for i in site_issues(plan(0))), site_issues(plan(0))
        clash = site_issues(dict(plan(0), items=plan(0)['items'] + [room('B3', 'B', 500, 1200, 400, 400)]))
        assert any('пересекаются' in i['message'] for i in clash), clash
        cooper = json.loads((root / 'examples/pitch/cooper-camden.json').read_text())
        assert site_issues(cooper) == [], site_issues(cooper)
        print('Site outlines: L-shaped neighbours inside each other\'s boxes pass, real overlap reported, Cooper campus 0 site issues')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
