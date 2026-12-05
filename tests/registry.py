"""H03 native registry, placements and role scopes on synthetic data only.

A6  re-import keeps two people with the same surname apart by external ID; same importId with
    other records is a conflict.
B3  a Band leaving the room frees no bed; only an explicit release does.
B4  a transfer must name the episode that is in the source bed.
B7  a department nurse, an observer with masked names and a coordinator get the same filter on
    read, conditional polling, history, export and placement commands.
"""
import copy
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from headless import Ward


def beds_by_department(plan):
    rooms = [o for o in plan['items'] if o['kind'] == 'room' and o.get('use') == 'ward']
    out = {}
    for b in (o for o in plan['items'] if o['kind'] == 'bed'):
        inside = [r for r in rooms if r.get('level', 1) == b.get('level', 1) and r.get('building', 'main') == b.get('building', 'main')
                  and r['x'] <= b['x'] and r['y'] <= b['y'] and b['x'] + b['w'] <= r['x'] + r['w'] and b['y'] + b['d'] <= r['y'] + r['d']]
        if len(inside) == 1 and inside[0].get('departmentId'):
            out.setdefault(inside[0]['departmentId'], []).append(b['id'])
    return out


STAFF = [
    dict(kind='staff', externalId='N-17', name='Dana Reed', role='nurse', departmentId='D1'),
    dict(kind='staff', externalId='N-18', name='Mia Reed', role='nurse', departmentId='D2'),
    dict(kind='staff', externalId='C-01', name='Olga Hart', role='coordinator', departmentId='D1'),
]
EPISODES = [
    dict(kind='episode', externalId='EP-1001', name='John Carter', departmentId='D1'),
    dict(kind='episode', externalId='EP-1002', name='Paul Carter', departmentId='D1'),
    dict(kind='episode', externalId='EP-2001', name='Anna Lake', departmentId='D2'),
]


def main(profile):
    plan = json.loads((ROOT / 'examples/hospital100.json').read_text())
    by_dep = beds_by_department(plan)
    d1, d2 = by_dep['D1'], by_dep['D2']
    assert len(d1) >= 3 and len(d2) >= 2, {k: len(v) for k, v in by_dep.items()}
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        serial = [0]

        def call(action, role='coordinator', **kw):
            return service(dict(action=action, role=role, **kw))

        def reject(text, action, **kw):
            try:
                call(action, **kw)
            except ValueError as e:
                assert text in str(e), (text, str(e))
                return
            raise AssertionError('Accepted ' + action + ' ' + json.dumps(kw))

        def command():
            serial[0] += 1
            return f'cmd-{serial[0]}'

        reject('Save the plan first', 'registry_import', importId='early', records=STAFF)
        call('save', plan=plan, revision=0, role='tester')
        occ = call('occupancy_read')
        for bed in d1[:3] + d2[:2]:
            occ = call('occupancy_set', id=bed, status='free', revision=1, occupancyRevision=occ['revision'],
                       commandId='free-' + bed)

        # A6 · import by external ID, idempotent re-import, conflict on changed content.
        first = call('registry_import', importId='seed-1', records=STAFF + EPISODES)
        assert first == dict(added=6, updated=0, revision=1), first
        again = call('registry_import', importId='seed-1', records=STAFF + EPISODES)
        assert again == dict(duplicate=True, revision=1), again
        changed = copy.deepcopy(EPISODES)
        changed[0]['name'] = 'Jon Carter'
        reject('Import ID conflict', 'registry_import', importId='seed-1', records=STAFF + changed)
        reject('Repeated externalId', 'registry_import', importId='twice', records=EPISODES + EPISODES[:1])
        reject('Unknown department', 'registry_import', importId='bad-dep', records=[dict(EPISODES[0], departmentId='D99')])
        reject('Read-only role', 'registry_import', role='observer', importId='obs', records=EPISODES)
        renamed = call('registry_import', importId='seed-2', records=changed)
        assert renamed == dict(added=0, updated=1, revision=2), renamed
        full = call('registry_read')
        carters = sorted((e['id'], e['name']) for e in full['episodes'] if e['name'].endswith('Carter'))
        assert carters == [('E-EP-1001', 'Jon Carter'), ('E-EP-1002', 'Paul Carter')], carters
        reeds = sorted(s['id'] for s in full['staff'] if s['name'].endswith('Reed'))
        assert reeds == ['S-N-17', 'S-N-18'], reeds
        print('A6 import: two Carters and two Reeds stay distinct, duplicate import, conflict, update')

        # Placements change the bed status and the episode together.
        rev = full['occupancyRevision']
        def place(action, role='coordinator', **kw):
            nonlocal rev
            result = call(action, role=role, revision=1, occupancyRevision=rev, commandId=command(), **kw)
            rev = result['occupancyRevision']
            return result
        place('placement_admit', episodeId='E-EP-1001', bed=d1[0])
        place('placement_admit', episodeId='E-EP-1002', bed=d1[1])
        reject('Bed is not free', 'placement_admit', episodeId='E-EP-2001', bed=d1[1], revision=1,
               occupancyRevision=rev, commandId='busy')
        place('placement_admit', episodeId='E-EP-2001', bed=d2[0])
        reject('already in bed', 'placement_admit', episodeId='E-EP-1001', bed=d1[2], revision=1,
               occupancyRevision=rev, commandId='again')
        reject('Occupancy changed', 'placement_release', episodeId='E-EP-1001', bed=d1[0], revision=1,
               occupancyRevision=rev - 1, commandId='stale')
        # A placed bed changes only through placement commands.
        reject('Release or transfer episode E-EP-1001', 'occupancy_set', id=d1[0], status='free', revision=1,
               occupancyRevision=rev, commandId='free-placed')
        reject('Discharge occupied bed first', 'occupancy_set', id=d1[0], status='closed', revision=1,
               occupancyRevision=rev, commandId='close-placed')
        occ = call('occupancy_read')
        assert occ['beds'][d1[0]]['status'] == 'occupied' and occ['revision'] == rev

        # B4 · a transfer must name the episode that is in the source bed.
        reject('is not in bed', 'placement_transfer', episodeId='E-EP-1002', **{'from': d1[0]}, to=d1[2],
               revision=1, occupancyRevision=rev, commandId='wrong-episode')
        cmd = command()
        moved = call('placement_transfer', episodeId='E-EP-1001', **{'from': d1[0]}, to=d1[2], revision=1,
                     occupancyRevision=rev, commandId=cmd)
        assert call('placement_transfer', episodeId='E-EP-1001', **{'from': d1[0]}, to=d1[2], revision=1,
                    occupancyRevision=rev, commandId=cmd)['duplicate']
        reject('Placement command ID conflict', 'placement_transfer', episodeId='E-EP-1001', **{'from': d1[0]},
               to=d1[1], revision=1, occupancyRevision=rev, commandId=cmd)
        rev = moved['occupancyRevision']
        beds = {b['id']: b for b in moved['beds']}
        assert beds[d1[0]]['status'] == 'free' and 'episodeId' not in beds[d1[0]]
        assert beds[d1[2]]['episodeId'] == 'E-EP-1001' and beds[d1[2]]['status'] == 'occupied'
        print('B4 transfer: named episode only, idempotent command, source freed, target occupied')

        # B7 · role filters on every read path.
        nurse1 = dict(role='nurse', staffId='S-N-17')
        reject('Access denied', 'registry_read', role='nurse')
        reject('Access denied', 'registry_read', role='nurse', staffId='S-C-01')
        reject('Access denied', 'occupancy_read', role='nurse', staffId='S-N-17')
        reject('Access denied', 'read', role='nurse', staffId='S-N-17')
        mine = call('registry_read', **nurse1)
        assert mine['departments'] == ['D1']
        assert {e['id'] for e in mine['episodes']} == {'E-EP-1001', 'E-EP-1002'}, mine['episodes']
        assert {b['departmentId'] for b in mine['beds']} == {'D1'}
        assert {s['id'] for s in mine['staff']} == {'S-N-17', 'S-C-01'}
        unchanged = call('registry_read', sinceRegistryRevision=mine['revision'], sinceOccupancyRevision=mine['occupancyRevision'],
                         sinceDraftRevision=1, **nurse1)
        assert unchanged == dict(unchanged=True, revision=2, occupancyRevision=rev, draftRevision=1), unchanged
        observer = call('registry_read', role='observer')
        assert observer['episodes'] and all(e['name'] == '•••' and 'externalId' not in e for e in observer['episodes'])
        assert all(s['name'] == '•••' for s in observer['staff'])
        reject('Read-only role', 'placement_release', role='observer', episodeId='E-EP-2001', bed=d2[0], revision=1,
               occupancyRevision=rev, commandId='obs-release')
        # A nurse cannot act on, or learn about, another department.
        reject('Access denied', 'placement_release', episodeId='E-EP-2001', bed=d2[0], revision=1,
               occupancyRevision=rev, commandId='n1-release', **nurse1)
        reject('Access denied', 'placement_transfer', episodeId='E-EP-1002', **{'from': d1[1]}, to=d2[1],
               revision=1, occupancyRevision=rev, commandId='n1-cross', **nurse1)
        history = call('registry_history', **nurse1)['journal']
        assert history and all(set(e['departments']) <= {'D1'} for e in history), history
        assert not any(e.get('episodeId') == 'E-EP-2001' for e in history)
        imports = [e for e in history if e['action'] == 'import']
        assert imports[0]['byDepartment'] == {'D1': 4}, imports
        export = call('registry_export', **nurse1)
        assert export['schema'] == 'hospital-registry-export-1'
        assert 'Anna Lake' not in json.dumps(export) and 'Mia Reed' not in json.dumps(export)
        assert export['journal'] == history
        masked = json.dumps(call('registry_export', role='observer'), ensure_ascii=False)
        assert all(e['name'] not in masked for e in STAFF + EPISODES), 'observer export leaks a name'
        full_history = call('registry_history')['journal']
        assert [e['action'] for e in full_history] == ['import', 'import', 'placement_admit', 'placement_admit',
                                                      'placement_admit', 'placement_transfer'], full_history
        assert all('name' not in e for e in full_history)
        assert call('registry_history', since=5)['journal'] == full_history[5:]
        # Within her department the nurse may transfer and release; the journal names her.
        place('placement_transfer', episodeId='E-EP-1002', **{'from': d1[1]}, to=d1[0], **nurse1)
        released = place('placement_release', episodeId='E-EP-1002', bed=d1[0], **nurse1)
        assert all('episodeId' not in b or b['episodeId'] != 'E-EP-1002' for b in released['beds'])
        assert call('registry_history', **nurse1)['journal'][-1]['staffId'] == 'S-N-17'
        print('B7 roles: nurse scope, masked observer, read-only, polling, history, export and journal filters')

        # Persistence: a new process sees the same registry and placements.
        reopened = Ward(profile, Path(scratch))(dict(action='registry_read', role='coordinator'))
        assert reopened == call('registry_read')
        # Saving a plan that removes a bed with an episode is refused like any occupied bed.
        bad = copy.deepcopy(plan)
        bad['items'] = [o for o in bad['items'] if o['id'] != d1[2]]
        reject('Occupied bed cannot be removed', 'save', plan=bad, revision=1, role='tester')

    # B3 · the Band leaving the room frees no bed.
    ward = json.loads((ROOT / 'examples/ward.json').read_text())
    ward['departments'] = [dict(id='D1', building='main', name='Ward 1')]
    next(o for o in ward['items'] if o['id'] == 'R204')['departmentId'] = 'D1'
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))

        def call(action, role='tester', **kw):
            return service(dict(action=action, role=role, **kw))
        call('start', plan=ward, revision=0)
        occ = call('occupancy_set', id='BED-1', status='free', revision=1, occupancyRevision=0, commandId='free')
        call('registry_import', importId='ward', records=[EPISODES[0]])
        call('placement_admit', episodeId='E-EP-1001', bed='BED-1', revision=1, occupancyRevision=occ['revision'],
             commandId='admit')
        call('move', id='Band', zone='C1', run=1, commandId='band-out')
        call('step', seconds=60, run=1, commandId='wait')
        bed = next(b for b in call('registry_read')['beds'] if b['id'] == 'BED-1')
        assert bed['status'] == 'occupied' and bed['episodeId'] == 'E-EP-1001', bed
        print('B3 Band left R204 for 60 s: BED-1 stays occupied by its episode')
    print('H03 registry, placements and roles passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
