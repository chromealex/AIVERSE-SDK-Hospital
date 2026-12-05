"""H06 acceptance (A4–A5, C8, C12) on synthetic data: an anonymized day of history with a snapshot every 5 minutes and
one before a window, 10 history points each read within 2 s, response metrics (waits 1, 3, 8 min and one miss →
median 3 min, 25 % unanswered), and a forecast where cleaning 30 → 15 min shortens the wait by 15 min in all 10
repeats without writing to the working state. Run with a built profile:

    python3 tests/history.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
from pathlib import Path
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

PLAN = json.loads((root / 'examples/hospital100.json').read_text())
MIN = 60000


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        ids = iter(range(1, 100000))

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            if action.startswith('work_') and action not in ('work_read', 'work_board'):
                kw.setdefault('commandId', f'c{next(ids)}')
            return service(dict(action=action, **kw))

        rev = call('save', plan=PLAN, revision=0)['draft']['revision']
        reg = call('registry_import', importId='hr',
                   staff=[dict(externalId=f'HR-{i}', surname=f'Synth{i}', givenName='N', departmentId='D1', role='nurse') for i in range(4)],
                   episodes=[dict(externalId=f'EP-{i}', surname=f'Case{i}', givenName='P', departmentId='D1') for i in range(5)])
        staff = [s['id'] for s in reg['staff']]
        beds = sorted(b for b, v in call('occupancy_read')['beds'].items() if v.get('departmentId') == 'D1')
        rr = reg['registryRevision']
        for e, bed in zip(reg['episodes'], beds):
            rr = call('placement_set', placement='admit', episodeId=e['id'], bed=bed, commandId='a' + e['id'], revision=rev, registryRevision=rr)['registryRevision']
        call('work_shift_open', departmentId='D1', staff=staff[:2], minutes=24 * 60)

        # C12: offers answered after 1, 3 and 8 minutes and one never answered.
        def offered(title):
            t = call('work_task_create', kind='care', title=title, departmentId='D1')['tasks'][-1]['id']
            call('work_offer', taskId=t, candidates=staff[:2])
            return t
        a, b, c, d = (offered(x) for x in ('A', 'B', 'C', 'D'))
        for minutes, task in ((1, a), (2, b), (5, c)):  # cumulative clock: accept a at 1, b at 3, c at 8
            call('work_step', seconds=minutes * 60)
            call('work_accept', role='nurse', staffId=staff[0], taskId=task)
        m = call('metrics_read', fromMs=0, toMs=10 * MIN)
        assert m['answered'] == 3 and m['unanswered'] == 1 and m['medianMs'] == 3 * MIN and m['unansweredPercentTenths'] == 250, m
        print('C12: waits 1, 3, 8 min and one miss -> median 3 min, 25 % unanswered')

        # A4: the rest of a day in hourly steps; one snapshot per 5-minute boundary and one before a window.
        mark = call('history_mark', reason='before-window')
        assert mark['reason'] == 'before-window' and mark['atMs'] == 8 * MIN
        while call('work_read')['nowMs'] < 24 * 60 * MIN:
            call('work_step', seconds=3600)
        listing = call('history_list')['snapshots']
        interval = [s['atMs'] for s in listing if s['reason'] == 'interval']
        assert interval == list(range(5 * MIN, interval[-1] + 1, 5 * MIN)) and interval[-1] >= 24 * 60 * MIN, interval[:5]
        assert len(interval) >= 288 and [s for s in listing if s['reason'] == 'before-window'], len(interval)
        snap = call('history_at', atMs=12 * 60 * MIN)
        text = json.dumps(snap)
        assert not any(x in text for x in ['Synth', 'Case'] + staff + [e['id'] for e in reg['episodes']]), 'snapshot not anonymized'
        assert sum(1 for v in snap['beds'].values() if v == 'occupied') == 5
        print(f'A4: {len(interval)} anonymized 5-minute snapshots over 24 h plus one before the window')

        # A5: 10 points, each answered within 2 s.
        worst = 0
        for k in range(10):
            t0 = time.perf_counter()
            s = call('history_at', atMs=k * 137 * MIN + 7 * MIN)
            worst = max(worst, time.perf_counter() - t0)
            assert s['atMs'] <= k * 137 * MIN + 7 * MIN
        assert worst < 2.0, worst
        print(f'A5: 10 history points, slowest {worst * 1000:.1f} ms (limit 2 s)')

        # C8: forecast cleaning 30 -> 15 min, 10 repeats, no write to the working state.
        before = call('work_read', role='tester')
        disch = [dict(bed=b, atMs=60 * MIN + i * 20 * MIN) for i, b in enumerate(beds[:5])]
        arr = [dict(atMs=60 * MIN + i * 20 * MIN) for i in range(5)]
        f = call('forecast_run', cleaningMs=15 * MIN, repeats=10, seed=7, jitterMs=10 * MIN, discharges=disch, arrivals=arr)
        assert f['baselineCleaningMs'] == 30 * MIN and len(f['runs']) == 10
        assert all(r['deltaMeanWaitMs'] == -15 * MIN for r in f['runs']), [r['deltaMeanWaitMs'] for r in f['runs']]
        assert len({r['baseline']['meanWaitMs'] for r in f['runs']}) > 1  # seeds really vary the arrivals
        assert call('work_read', role='tester') == before and f['writesToWorkingJournal'] == 0
        print('C8: cleaning 30 -> 15 min gives -15 min mean wait in all 10 repeats; working state unchanged')
        assert Ward(profile, Path(scratch))(dict(action='history_list', role='observer')) == call('history_list', role='observer')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
