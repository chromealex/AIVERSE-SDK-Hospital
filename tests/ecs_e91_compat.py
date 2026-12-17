"""Cross-open synthetic SQLite snapshots with two verified Hospital profiles."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from headless import Ward


def documents(project):
    path = project / '.hospital-demo' / 'foundation.sqlite'
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        return dict(db.execute("SELECT id,data FROM documents WHERE id IN ('work','devices')"))


def run(before, after):
    def module(profile):
        return hashlib.sha256((profile / 'hospital-sdk/plugin.module').read_bytes()).digest()

    assert module(before) != module(after), 'Use distinct baseline and candidate modules'
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        old = Ward(before, project)
        plan = json.loads((ROOT / 'examples/hospital100.json').read_text())
        old(dict(action='save', plan=plan, revision=0, role='coordinator'))
        for i in range(12):
            old(dict(action='work_task_create', role='coordinator', commandId=f'task{i}',
                     departmentId='D1', title=f'Synthetic {i}', kind='custom'))
        old(dict(action='device_add', role='coordinator', devicesRevision=0, kind='badge', identity='synthetic'))
        old(dict(action='work_step', role='coordinator', seconds=7, commandId='tick1'))

        def read(host):
            return [host(dict(action=op, role='tester')) for op in ('work_read', 'device_list')]

        initial = read(old)
        raw = documents(project)
        assert set(raw) == {'work', 'devices'}
        current = Ward(after, project)
        assert read(current) == initial and documents(project) == raw
        assert [x['id'] for x in initial[0]['tasks']] == [f'T{i}' for i in range(1, 13)]
        tick = dict(action='work_step', role='coordinator', seconds=13, commandId='tick2')
        assert current(tick)['nowMs'] == 20000
        current(dict(action='device_update', role='coordinator', devicesRevision=1, id='DEV1', label='New'))
        committed = documents(project)
        assert committed['devices'] != raw['devices'] and committed['work'] != raw['work']
        assert current(tick)['nowMs'] == 20000 and documents(project) == committed
        try:
            current(dict(tick, seconds=17))
        except ValueError as exc:
            assert 'conflict' in str(exc).lower()
        else:
            raise AssertionError('Conflicting replay accepted')
        assert documents(project) == committed
        assert read(Ward(before, project)) == read(Ward(after, project))
        print('Legacy to ECS to legacy: 12 tasks, device, timer, replay and transaction rollback PASS')


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
