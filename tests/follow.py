"""Read the committed run while a separate writer is preparing the next command."""
from pathlib import Path
import json
import sqlite3
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from headless import Ward

profile = Path(sys.argv[1]).resolve()
plan = json.loads((root/'examples/ward.json').read_text())
with tempfile.TemporaryDirectory() as tmp:
    project = Path(tmp)
    tester = Ward(profile, project)
    desk = Ward(profile, project)
    start = dict(action='start', plan=plan, role='tester')
    tester(dict(start, revision=0))
    read = dict(action='read', role='coordinator', run=1, since=0)
    marker = dict(unchanged=True, run=1, seq=0)
    assert desk(read) == marker
    with sqlite3.connect(project/'.hospital-demo/foundation.sqlite') as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('UPDATE runs SET seq=123 WHERE id=1')
        assert desk(read) == marker
        db.rollback()
    route = dict(action='route', run=1, role='tester', commandId='cross', id='Badge',
                 door='DOOR-1', path=['R204', 'C1'])
    tester(route)
    assert desk(read) == desk(dict(action='read', role='coordinator'))
    assert 'walk' not in desk(read)['state']['devices']['Badge']
    assert 'recent' not in desk(read)
    assert 'walk' in tester(dict(read, role='tester'))['state']['devices']['Badge']
    assert desk(dict(read, since=1)) == dict(marker, seq=1)
    assert desk(dict(read, role='observer', since=1)) == dict(marker, seq=1)
    tester(dict(start, revision=1))
    assert desk(read)['run'] == 2 and desk(read)['seq'] == 0
    assert desk(dict(read, run=2)) == dict(marker, run=2)
    for cmd in [dict(read, since=-1), dict(read, role='invalid'), dict(route, commandId='old')]:
        try:
            desk(cmd)
        except ValueError:
            continue
        raise AssertionError(cmd)
    assert tester(dict(action='replay', run=1, role='tester'))['seq'] == 1
    assert tester(dict(action='replay', run=2, role='tester'))['seq'] == 0
    db.close()
print('Concurrent reader, rollback, role filtering, run replacement, stale commands and replay passed')
