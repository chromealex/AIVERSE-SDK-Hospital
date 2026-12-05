"""H03 acceptance (A6, B3-B4, B7) on synthetic data: directories imported by external ID, bed placement coupled
to occupancy, and role isolation on every read path (direct read, conditional polling, history, export, journals,
occupancy). Run with a built profile:

    python3 tests/registry.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

PLAN = json.loads((root / 'examples/hospital100.json').read_text())

# Synthetic people only. Two staff members and two patients share a surname but not an external ID.
STAFF = [
    dict(externalId='HR-1001', surname='Brook', givenName='Ada', departmentId='D1', role='nurse'),
    dict(externalId='HR-1002', surname='Brook', givenName='Ada', departmentId='D2', role='nurse'),
    dict(externalId='HR-2001', surname='Quill', givenName='Max', departmentId='D1', role='coordinator'),
]
EPISODES = [
    dict(externalId='EP-501', surname='Marlow', givenName='Iris', departmentId='D1'),
    dict(externalId='EP-502', surname='Marlow', givenName='Iris', departmentId='D1'),
    dict(externalId='EP-601', surname='Thorne', givenName='Owen', departmentId='D2'),
]
NAMES = {p['surname'] for p in STAFF + EPISODES} | {p['givenName'] for p in STAFF + EPISODES}


def expect(error, fn, *args, **kw):
    try:
        fn(*args, **kw)
    except ValueError as e:
        assert error in str(e), (error, str(e))
    else:
        raise AssertionError('expected ' + error)


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            return service(dict(action=action, **kw))

        draft = call('save', plan=PLAN, revision=0)['draft']
        rev = draft['revision']
        beds = call('occupancy_read')['beds']
        by_dept = {}
        for bed, info in sorted(beds.items()):
            by_dept.setdefault(info.get('departmentId'), []).append(bed)
        d1, d2 = by_dept['D1'], by_dept['D2']
        assert len(d1) == 20 and len(d2) == 20, {k: len(v) for k, v in by_dept.items()}

        # B3: import by external ID. Same surnames stay distinct; a repeated import is a no-op.
        first = call('registry_import', importId='hr-2026-12-05', staff=STAFF, episodes=EPISODES)
        assert first['registryRevision'] == 1
        assert len(first['staff']) == 3 and len(first['episodes']) == 3
        brooks = [s for s in first['staff'] if s['surname'] == 'Brook']
        assert len({s['id'] for s in brooks}) == 2 and {s['externalId'] for s in brooks} == {'HR-1001', 'HR-1002'}
        ids = {e['externalId']: e['id'] for e in first['episodes']}
        staff = {s['externalId']: s['id'] for s in first['staff']}
        again = call('registry_import', importId='hr-2026-12-05', staff=STAFF, episodes=EPISODES)
        assert again['duplicate'] and again['registryRevision'] == 1
        assert {e['id'] for e in again['episodes']} == set(ids.values())
        expect('Import ID conflict', call, 'registry_import', importId='hr-2026-12-05', staff=STAFF[:2], episodes=EPISODES)
        # The same people from a second feed keep their internal IDs; a changed name updates in place.
        renamed = [dict(EPISODES[1], givenName='Ivy')]
        second = call('registry_import', importId='hr-2026-12-05b', staff=STAFF, episodes=EPISODES[:1] + renamed)
        assert second['registryRevision'] == 2 and len(second['episodes']) == 3
        assert next(e for e in second['episodes'] if e['externalId'] == 'EP-502') == dict(
            id=ids['EP-502'], departmentId='D1', externalId='EP-502', surname='Marlow', givenName='Ivy', status='active')
        expect('Repeated externalId', call, 'registry_import', importId='dup', episodes=[EPISODES[0], EPISODES[0]])
        expect('Unknown department', call, 'registry_import', importId='bad-dept',
               episodes=[dict(EPISODES[0], externalId='EP-9', departmentId='D9')])
        print('B3 import: 3 staff and 3 episodes, two Brook and two Marlow kept apart, repeat idempotent, conflict refused')

        # B4: placement shares the occupancy transaction.
        reg = 2

        def place(kind, episode, bed, command, role='coordinator', staff_id=None, **kw):
            args = dict(placement=kind, episodeId=episode, bed=bed, commandId=command, revision=rev,
                        registryRevision=reg, role=role, **kw)
            if staff_id:
                args['staffId'] = staff_id
            return call('placement_set', **args)

        a = place('admit', ids['EP-501'], d1[0], 'adm-1')
        reg = a['registryRevision']
        assert a['beds'][d1[0]]['status'] == 'occupied' and a['beds'][d1[0]]['episode']['id'] == ids['EP-501']
        assert a['summary']['occupied'] == 1
        dup = call('placement_set', placement='admit', episodeId=ids['EP-501'], bed=d1[0], commandId='adm-1',
                   revision=rev, registryRevision=2)
        assert dup['duplicate'] and dup['registryRevision'] == reg
        expect('Command ID conflict', call, 'placement_set', placement='admit', episodeId=ids['EP-502'], bed=d1[1],
               commandId='adm-1', revision=rev, registryRevision=reg)
        expect('Registry changed', call, 'placement_set', placement='admit', episodeId=ids['EP-502'], bed=d1[1],
               commandId='adm-stale', revision=rev, registryRevision=reg - 1)
        expect('Bed is occupied', place, 'admit', ids['EP-502'], d1[0], 'adm-2')
        expect('another department', place, 'admit', ids['EP-502'], d2[0], 'adm-3')
        b = place('admit', ids['EP-502'], d1[1], 'adm-4')
        reg = b['registryRevision']
        occupancy_rev = b['revision']
        # The occupancy store refuses to free or close a bed that holds an episode.
        expect('Transfer or release it', call, 'occupancy_set', id=d1[0], status='free', commandId='occ-1',
               revision=rev, occupancyRevision=occupancy_rev)
        expect('Transfer or release it', call, 'occupancy_set', id=d1[0], status='closed', commandId='occ-2',
               revision=rev, occupancyRevision=occupancy_rev)
        # A closed bed cannot take a patient.
        call('occupancy_set', id=d1[5], status='closed', commandId='occ-3', revision=rev,
                      occupancyRevision=occupancy_rev)
        expect('Bed is closed', place, 'transfer', ids['EP-502'], d1[5], 'tr-closed', fromBed=d1[1])

        # Leaving the room (band movement in a running shift) never frees the bed.
        state = call('start', plan=PLAN, revision=rev, role='tester')['state']
        rev = call('read')['draft']['revision']
        badge = state['devices']['Badge']['truth']
        neighbours = sorted({e['to'] for e in state['links'] if e['from'] == badge} |
                            {e['from'] for e in state['links'] if e['to'] == badge})
        call('move', role='tester', run=1, id='Badge', zone=neighbours[0], commandId='leave-room')
        call('step', role='tester', run=1, seconds=600, commandId='ten-minutes')
        after = call('occupancy_read')['beds']
        assert after[d1[0]]['status'] == 'occupied' and after[d1[0]]['episode']['id'] == ids['EP-501']

        # Transfer must name the episode in the source bed.
        expect('Transfer names another episode', place, 'transfer', ids['EP-502'], d1[2], 'tr-1', fromBed=d1[0])
        t = place('transfer', ids['EP-501'], d2[3], 'tr-2', fromBed=d1[0])
        reg = t['registryRevision']
        assert t['beds'][d1[0]]['status'] == 'free' and t['beds'][d2[3]]['status'] == 'occupied'
        assert t['beds'][d2[3]]['episode']['departmentId'] == 'D2'
        expect('Release names another episode', place, 'release', ids['EP-502'], d2[3], 'rel-0')
        r = place('release', ids['EP-502'], d1[1], 'rel-1')
        reg = r['registryRevision']
        assert r['beds'][d1[1]]['status'] == 'free' and 'episode' not in r['beds'][d1[1]]
        expect('Episode is discharged', place, 'admit', ids['EP-502'], d1[3], 'adm-5')
        print('B4 placement: admit, occupied bed protected, band movement keeps the bed, transfer by episode, release')

        # A6 / B7: roles. Nurse HR-1001 works in D1, nurse HR-1002 in D2.
        n1, n2 = staff['HR-1001'], staff['HR-1002']
        a6 = place('admit', ids['EP-601'], d2[0], 'adm-6')
        reg = a6['registryRevision']
        v1 = call('registry_read', role='nurse', staffId=n1)
        assert v1['departmentId'] == 'D1'
        assert {e['id'] for e in v1['episodes']} == {ids['EP-502']}, v1['episodes']  # EP-501 moved to D2
        assert {s['id'] for s in v1['staff']} == {n1, staff['HR-2001']}
        v2 = call('registry_read', role='nurse', staffId=n2)
        assert {e['id'] for e in v2['episodes']} == {ids['EP-501'], ids['EP-601']}
        obs = call('registry_read', role='observer')
        assert len(obs['episodes']) == 3 and all(e['masked'] and e['name'] in ('M.', 'T.') for e in obs['episodes'])
        assert not any(k in e for e in obs['episodes'] + obs['staff'] for k in ('surname', 'givenName', 'externalId'))
        expect('Access denied', call, 'registry_read', role='nurse', staffId=staff['HR-2001'])
        expect('Access denied', call, 'registry_read', role='nurse', staffId='S999')
        expect('Invalid staffId', call, 'registry_read', role='nurse')
        expect('Access denied', call, 'registry_read', role='surgeon')
        # Writes: nurse only placement in her department; observer nothing.
        expect('Access denied', place, 'admit', ids['EP-601'], d2[5], 'n-1', role='nurse', staff_id=n1)
        expect('Access denied', place, 'release', ids['EP-601'], d2[0], 'n-2', role='nurse', staff_id=n1)
        expect('Read-only role', call, 'registry_import', role='nurse', staffId=n1, importId='n', episodes=EPISODES)
        expect('Read-only role', call, 'occupancy_set', role='nurse', staffId=n1, id=d1[3], status='closed',
               commandId='n-3', revision=rev, occupancyRevision=0)
        expect('Read-only role', place, 'admit', ids['EP-601'], d2[5], 'o-1', role='observer')
        nurse_move = place('transfer', ids['EP-601'], d2[1], 'n-4', role='nurse', staff_id=n2, fromBed=d2[0])
        reg = nurse_move['registryRevision']
        # Occupancy view: episode shown only where the role sees the department.
        occ1 = call('occupancy_read', role='nurse', staffId=n1)['beds']
        assert all('episode' not in v for k, v in occ1.items() if v.get('departmentId') != 'D1')
        assert occ1[d2[1]]['status'] == 'occupied'
        occ2 = call('occupancy_read', role='nurse', staffId=n2)['beds']
        assert occ2[d2[1]]['episode']['id'] == ids['EP-601'] and occ2[d2[1]]['episode']['surname'] == 'Thorne'
        occo = call('occupancy_read', role='observer')['beds']
        assert occo[d2[1]]['episode'] == dict(id=ids['EP-601'], departmentId='D2', name='T.', masked=True,
                                             status='active', bed=d2[1])
        # Conditional polling answers without data when nothing changed and is still access-checked.
        poll = call('registry_read', role='nurse', staffId=n1, sinceRegistryRevision=reg)
        assert poll == dict(unchanged=True, registryRevision=reg)
        assert 'episodes' in call('registry_read', role='nurse', staffId=n1, sinceRegistryRevision=reg - 1)
        # History and export carry the same filter; the journal holds IDs, never names.
        h1 = call('registry_history', role='nurse', staffId=n1)['entries']
        assert h1 and all('D1' in e['departments'] for e in h1), h1
        out_of_d1 = next(e for e in h1 if e['kind'] == 'transfer')
        assert out_of_d1['fromBed'] == d1[0] and 'bed' not in out_of_d1, out_of_d1
        assert not any(e.get('episodeId') == ids['EP-601'] for e in h1)
        full = call('registry_history')['entries']
        assert [e['seq'] for e in full] == sorted((e['seq'] for e in full), reverse=True)
        assert {e['kind'] for e in full} == {'import', 'admit', 'transfer', 'release'}
        export1 = call('registry_export', role='nurse', staffId=n1)
        assert export1['registry'] == call('registry_read', role='nurse', staffId=n1)
        assert export1['journal'] == call('registry_history', role='nurse', staffId=n1, limit=500)['entries']
        text = json.dumps(call('registry_export', role='observer'), ensure_ascii=False)
        assert not any(name in text for name in NAMES), 'observer export leaked a name'
        journal_text = json.dumps(call('registry_history', limit=500), ensure_ascii=False)
        assert not any(name in journal_text for name in NAMES), 'journal stores a name'
        export_all = json.dumps(call('registry_export', role='tester'), ensure_ascii=False)
        assert 'Thorne' in export_all
        # Revoking access closes the nurse's reads and writes on the next request.
        rv = call('registry_revoke', targetStaffId=n2, registryRevision=reg)
        reg = rv['registryRevision']
        expect('Access denied', call, 'registry_read', role='nurse', staffId=n2)
        expect('Access denied', call, 'registry_history', role='nurse', staffId=n2)
        expect('Access denied', call, 'registry_export', role='nurse', staffId=n2)
        expect('Access denied', call, 'occupancy_read', role='nurse', staffId=n2)
        expect('Access denied', place, 'release', ids['EP-601'], d2[1], 'n-5', role='nurse', staff_id=n2)
        print('A6/B7 roles: nurse isolation in read, polling, history, export, occupancy; masked observer; revoke')

        # Persistence: a new service instance on the same project reads the same registry.
        reopened = Ward(profile, Path(scratch))(dict(action='registry_read', role='tester'))
        assert reopened == call('registry_read', role='tester')
        # Removing a bed that holds an episode is refused by the draft reconciliation.
        plan = json.loads(json.dumps(PLAN))
        plan['items'] = [o for o in plan['items'] if o.get('id') != d2[1]]
        expect('Occupied bed cannot be removed', call, 'save', plan=plan, revision=rev)
        print('H03 persistence: reopen identical, occupied bed protected from layout edits')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
