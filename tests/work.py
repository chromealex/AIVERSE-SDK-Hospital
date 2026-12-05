"""H04 acceptance (B5–B6, B8, C2, C7) and W2 board on synthetic data with a virtual clock:
two candidates and one assignee, a coordinator notice after 5 minutes without acceptance, a handover proposal 15
minutes before the shift ends, a lost connection blocking writes until reconciliation, and a transfer that creates
exactly one cleaning task after the receiving department confirms. Run with a built profile:

    python3 tests/work.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

PLAN = json.loads((root / 'examples/hospital100.json').read_text())
STAFF = [dict(externalId=f'HR-{i}', surname=s, givenName=g, departmentId=d, role='nurse') for i, (s, g, d) in
         enumerate([('Brook', 'Ada', 'D1'), ('Cole', 'Bea', 'D1'), ('Dane', 'Cy', 'D1'), ('Vance', 'Lea', 'D2')], 1)]
EPISODES = [dict(externalId='EP-1', surname='Marlow', givenName='Iris', departmentId='D1')]
NAMES = {'Brook', 'Cole', 'Dane', 'Vance', 'Marlow', 'Iris', 'Ada', 'Bea', 'Lea'}


def expect(error, fn, *a, **kw):
    try:
        fn(*a, **kw)
    except ValueError as e:
        assert error in str(e), (error, str(e))
    else:
        raise AssertionError('expected ' + error)


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        ids = iter(range(1, 10000))

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            if action not in ('work_read', 'work_board', 'work_sync', 'work_client', 'occupancy_read', 'save', 'registry_import',
                              'registry_read', 'placement_set', 'occupancy_set', 'device_list'):
                kw.setdefault('commandId', f'c{next(ids)}')
            return service(dict(action=action, **kw))

        def nurse(sid, action, **kw):
            return call(action, role='nurse', staffId=sid, **kw)

        rev = call('save', plan=PLAN, revision=0)['draft']['revision']
        reg = call('registry_import', importId='hr', staff=STAFF, episodes=EPISODES)
        s = {x['externalId']: x['id'] for x in reg['staff']}
        a1, a2, a3, b1 = s['HR-1'], s['HR-2'], s['HR-3'], s['HR-4']
        ep = reg['episodes'][0]['id']
        beds = call('occupancy_read')['beds']
        d1 = sorted(b for b, v in beds.items() if v.get('departmentId') == 'D1')
        d2 = sorted(b for b, v in beds.items() if v.get('departmentId') == 'D2')
        call('placement_set', placement='admit', episodeId=ep, bed=d1[0], commandId='adm', revision=rev,
             registryRevision=reg['registryRevision'])

        # Shift: two hours, A1 and A2 on duty in D1.
        call('work_shift_open', departmentId='D1', staff=[a1, a2], minutes=120)
        expect('belong to the department', call, 'work_shift_open', departmentId='D1', staff=[b1], minutes=60)

        # B5: two candidates, one assignee.
        w = call('work_task_create', kind='care', title='Vitals round', departmentId='D1', episodeId=ep)
        task = w['tasks'][0]['id']
        call('work_offer', taskId=task, candidates=[a1, a2])
        expect('Not a candidate', nurse, a3, 'work_accept', taskId=task)
        nurse(a1, 'work_accept', taskId=task)
        expect('already taken', nurse, a2, 'work_accept', taskId=task)
        t = next(x for x in call('work_read')['tasks'] if x['id'] == task)
        assert t['status'] == 'accepted' and t['assignee'] == a1
        nurse(a1, 'work_accept', taskId=task)  # the winner repeating is harmless
        expect('Command ID conflict', call, 'work_accept', role='nurse', staffId=a1, taskId=task, commandId='c1')
        print('B5: two candidates, one assignee; repeat and conflicting command IDs handled')

        # B6: an offer without acceptance for 5 minutes notifies the coordinator once.
        w = call('work_task_create', kind='delivery', title='Linen', departmentId='D1')
        late = w['tasks'][-1]['id']
        call('work_offer', taskId=late, candidates=[a2])
        call('work_step', seconds=299)
        assert not [n for n in call('work_read')['notices'] if n['kind'] == 'unaccepted']
        call('work_step', seconds=1)
        notes = [n for n in call('work_read')['notices'] if n['kind'] == 'unaccepted']
        assert len(notes) == 1 and notes[0]['taskId'] == late and notes[0]['atMs'] == 300000
        call('work_step', seconds=600)
        assert len([n for n in call('work_read')['notices'] if n['kind'] == 'unaccepted']) == 1
        assert not [n for n in nurse(b1, 'work_read')['notices'] if n['kind'] == 'unaccepted']  # D2 does not see D1 notices
        print('B6: one coordinator notice at exactly 5 minutes without acceptance')

        # C2: a client that lost its connection cannot write until it reconciles.
        nurse(a2, 'work_client', clientId='phone-a2', online=True)
        nurse(a2, 'work_accept', taskId=late, clientId='phone-a2')
        nurse(a2, 'work_client', clientId='phone-a2', online=False)
        expect('Reconcile', nurse, a2, 'work_start', taskId=late, clientId='phone-a2')
        assert next(x for x in call('work_read')['tasks'] if x['id'] == late)['status'] == 'accepted'
        nurse(a2, 'work_sync', clientId='phone-a2')
        nurse(a2, 'work_start', taskId=late, clientId='phone-a2')
        # Silence longer than the client timeout also requires reconciliation.
        call('work_step', seconds=120)
        expect('Reconcile', nurse, a2, 'work_done', taskId=late, clientId='phone-a2')
        nurse(a2, 'work_sync', clientId='phone-a2')
        nurse(a2, 'work_done', taskId=late, clientId='phone-a2')
        expect('Only the assignee', nurse, a1, 'work_done', taskId=late)
        print('C2: lost connection and timeout block writes until work_sync')

        # B8: 15 minutes before the end, open tasks of each leaving nurse are proposed for handover.
        w = call('work_task_create', kind='care', title='Wound dressing', departmentId='D1', episodeId=ep)
        open_task = w['tasks'][-1]['id']
        call('work_offer', taskId=open_task, candidates=[a2])
        nurse(a2, 'work_accept', taskId=open_task)
        now = call('work_read')['nowMs']
        call('work_step', seconds=(120 * 60 - 15 * 60) - now // 1000 - 1)
        assert not [n for n in call('work_read')['notices'] if n['kind'] == 'handover']
        call('work_step', seconds=1)
        hand = [n for n in call('work_read')['notices'] if n['kind'] == 'handover']
        assert {(n['from'], tuple(n['tasks'])) for n in hand} == {(a1, (task,)), (a2, (open_task,))}, hand
        expect('another staff member', nurse, a2, 'work_handover_accept', shiftId=hand[0]['shiftId'], **{'from': a2})
        expect('Access denied', nurse, b1, 'work_handover_accept', shiftId=hand[0]['shiftId'], **{'from': a2})
        nurse(a3, 'work_handover_accept', shiftId=hand[0]['shiftId'], **{'from': a2})
        t = next(x for x in call('work_read')['tasks'] if x['id'] == open_task)
        assert t['assignee'] == a3 and t['status'] == 'accepted'
        expect('No open handover', nurse, a3, 'work_handover_accept', shiftId=hand[0]['shiftId'], **{'from': a2})
        print('B8: handover proposed at end - 15 min with each nurse\'s open tasks; incoming nurse takes them')

        # C7: transfer to D2 is placed only when D2 confirms, then exactly one cleaning task holds the old bed.
        reg_rev = call('registry_read')['registryRevision']
        nurse(a1, 'work_transfer_request', episodeId=ep, bed=d2[0])
        tr = next(x for x in call('work_read')['tasks'] if x['kind'] == 'transfer')
        assert tr['status'] == 'requested' and tr['fromBed'] == d1[0] and tr['toDepartment'] == 'D2'
        expect('already open', nurse, a1, 'work_transfer_request', episodeId=ep, bed=d2[1])
        assert call('occupancy_read')['beds'][d1[0]]['status'] == 'occupied'  # nothing moves before confirmation
        expect('receiving department confirms', nurse, a1, 'work_transfer_confirm', taskId=tr['id'])
        nurse(b1, 'work_transfer_confirm', taskId=tr['id'], commandId='confirm-1')
        nurse(b1, 'work_transfer_confirm', taskId=tr['id'], commandId='confirm-1')  # repeat: no second cleaning task
        expect('not awaiting confirmation', nurse, b1, 'work_transfer_confirm', taskId=tr['id'], commandId='confirm-2')
        tasks = call('work_read')['tasks']
        cleaning = [x for x in tasks if x['kind'] == 'cleaning']
        assert len(cleaning) == 1 and cleaning[0]['bed'] == d1[0] and cleaning[0]['sourceTaskId'] == tr['id']
        occ = call('occupancy_read')['beds']
        assert occ[d1[0]]['status'] == 'closed' and occ[d2[0]]['status'] == 'occupied'
        assert occ[d2[0]]['episode']['id'] == ep and call('registry_read')['registryRevision'] == reg_rev + 1
        orev = call('occupancy_read')['revision']
        expect('being cleaned', call, 'occupancy_set', id=d1[0], status='free', commandId='occ', revision=rev, occupancyRevision=orev)
        call('work_offer', taskId=cleaning[0]['id'], candidates=[a3])
        nurse(a3, 'work_accept', taskId=cleaning[0]['id'])
        nurse(a3, 'work_done', taskId=cleaning[0]['id'])
        assert call('occupancy_read')['beds'][d1[0]]['status'] == 'free'
        print('C7: transfer after receiver confirmation, one cleaning task, bed closed until cleaned')

        # W2 board: who is on duty and what they are doing, filtered by role.
        board = call('work_board')
        rows = {r['id']: r for r in board['staff']}
        assert rows[a1]['onDuty'] and not rows[a3]['onDuty'] and [t['id'] for t in rows[a3]['tasks']] == [open_task]
        assert [t['id'] for t in rows[a1]['tasks']] == [task]
        nb = nurse(b1, 'work_board')
        assert {r['id'] for r in nb['staff']} == {b1} and [p['id'] for p in nb['patients']] == [ep]
        ob = call('work_board', role='observer')
        assert not any(n in json.dumps(ob, ensure_ascii=False) for n in NAMES)
        expect('Read-only role', call, 'work_step', role='observer', seconds=1)
        expect('Read-only role', nurse, a1, 'work_step', seconds=1)
        assert 'journal' not in call('work_read')  # the ID-only journal is not part of the role view
        reopened = Ward(profile, Path(scratch))(dict(action='work_read', role='tester'))
        assert reopened == call('work_read', role='tester')
        print('W2 board and persistence: duty, current tasks, department filter, masked observer, reopen identical')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
