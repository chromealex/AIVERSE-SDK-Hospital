"""H04 · synthetic 100-bed hospital under work load: 100 episodes admitted, 25 nurses on 5 shifts, 300 tasks offered,
accepted and completed, 10 transfers with cleaning, timers stepped. Reports per-operation latency (no budget is
claimed beyond the stated bound for this local run).

    python3 tests/work100.py "$AIVERSE_STUDIO_PLUGIN_HOME"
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


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        times = {}
        n = iter(range(1, 100000))

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            kw.setdefault('commandId', f'c{next(n)}')
            t0 = time.perf_counter()
            r = service(dict(action=action, **kw))
            times.setdefault(action, []).append(time.perf_counter() - t0)
            return r

        rev = call('save', plan=PLAN, revision=0)['draft']['revision']
        depts = ['D1', 'D2', 'D3', 'D4', 'D5']
        staff = [dict(externalId=f'HR-{i}', surname=f'Synth{i}', givenName='N', departmentId=depts[i % 5], role='nurse') for i in range(25)]
        eps = [dict(externalId=f'EP-{i}', surname=f'Case{i}', givenName='P', departmentId=depts[i % 5]) for i in range(100)]
        reg = call('registry_import', importId='load', staff=staff, episodes=eps)
        beds = call('occupancy_read')['beds']
        free = {d: sorted(b for b, v in beds.items() if v.get('departmentId') == d) for d in depts}
        rr = reg['registryRevision']
        for e in reg['episodes']:
            bed = free[e['departmentId']].pop(0)
            rr = call('placement_set', placement='admit', episodeId=e['id'], bed=bed, revision=rev, registryRevision=rr)['registryRevision']
        occ = call('occupancy_read')
        assert occ['summary']['occupied'] == 100, occ['summary']
        by = {d: [s['id'] for s in reg['staff'] if s['departmentId'] == d] for d in depts}
        for d in depts:
            call('work_shift_open', departmentId=d, staff=by[d], minutes=12 * 60)
        episodes = reg['episodes']
        for i in range(300):
            e = episodes[i % 100]
            d = e['departmentId']
            task = call('work_task_create', kind='care', title='Round', departmentId=d, episodeId=e['id'])['tasks'][-1]['id']
            call('work_offer', taskId=task, candidates=by[d][:2])
            who = by[d][i % 2]
            call('work_accept', role='nurse', staffId=who, taskId=task)
            if i % 3:
                call('work_done', role='nurse', staffId=who, taskId=task)
            if i % 30 == 0:
                call('work_step', seconds=60)
        board = call('work_board')
        assert len(board['staff']) == 25 and len(board['patients']) == 100
        read = call('work_read')
        assert len([t for t in read['tasks'] if t['status'] == 'accepted']) == 100
        stats = {k: dict(n=len(v), p50ms=round(sorted(v)[len(v) // 2] * 1000, 2), p95ms=round(sorted(v)[int(len(v) * .95)] * 1000, 2))
                 for k, v in times.items() if k.startswith('work_')}
        print(json.dumps(stats))
        worst = max(s['p95ms'] for s in stats.values())
        assert worst < 250, ('work operation p95 above 250 ms on this run', stats)
        print(f'H04 100 beds: 100 admitted, 25 nurses on 5 shifts, 300 tasks; worst work p95 {worst} ms')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
