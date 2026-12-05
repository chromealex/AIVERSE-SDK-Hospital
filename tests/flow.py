"""H05 acceptance (C4–C6) on synthetic plans: a closed lift changes a trolley route from 90 to 150 s (C4), stairs are
never used by a trolley (C5), two competing reservations give one wheelchair and an available alternative, a device
packet of the previous owner is blocked and a pilot refuses demo events (C6). Flow rules separate flows on
connectors. Run with a built profile:

    python3 tests/flow.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
import math
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

WARD = json.loads((root / 'examples/ward.json').read_text())
H100 = json.loads((root / 'examples/hospital100.json').read_text())
IBEACON = '0201061aff4c000215f7826da64fa24e988024bc5b71e0893e00010102c5'


def tower(hall='lift', scale=1.35):
    """Three floors of the ward: the corridor C1 is shaft A (lift or stairs), the ward R204 is lift shaft B."""
    plan = dict(WARD, levels=[{'level': n} for n in (1, 2, 3)], items=[],
                site=dict(profiles=dict(trolleyCmS=20, walkCmS=130, liftWaitS=37, liftSPerLevel=8, stairsSPerLevel=20)))
    for level in (1, 2, 3):
        for original in WARD['items']:
            o = dict(original, level=level, id=f"{original['id']}-F{level}", code=f"{original['code']}-F{level}")
            for k in ('x', 'y', 'w', 'd'):
                o[k] = round(o[k] * scale)
            if o['kind'] == 'room':
                o.update(connector=hall if o['use'] == 'hall' else 'lift', connectorId='A' if o['use'] == 'hall' else 'B')
            plan['items'].append(o)
    return plan


def centre(o):
    return o['x'] + o['w'] / 2, o['y'] + o['d'] / 2


def door_leg(plan, level, speed):
    """Independent oracle: centre of R204 → centre of its door → centre of C1, whole seconds rounded up."""
    by = {o['id']: o for o in plan['items']}
    r, d, c = by[f'R204-F{level}'], by[f'DOOR-1-F{level}'], by[f'C1-F{level}']
    cm = math.dist(centre(r), centre(d)) + math.dist(centre(d), centre(c))
    return math.ceil(cm / speed - 1e-9)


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
        ids = iter(range(1, 100000))

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            if action not in ('flow_route', 'flow_read', 'save', 'registry_import', 'device_list', 'device_ingest', 'occupancy_read', 'placement_set'):
                kw.setdefault('commandId', f'c{next(ids)}')
            return service(dict(action=action, **kw))

        # C4: lift B (in the ward) takes 2 × (37 + 8) = 90 s from floor 1 to 3 (one stop per floor). Closed, the trolley goes through the
        # door to the corridor, lift A, and back through the door: 90 + two door legs = 150 s.
        plan = tower()
        legs = door_leg(plan, 1, 20) + door_leg(plan, 3, 20)
        assert legs == 60, legs
        r = call('flow_route', plan=plan, **{'from': 'R204-F1', 'to': 'R204-F3'}, mode='trolley')
        assert r['reachable'] and r['seconds'] == 90 and [s['via'] for s in r['steps']] == ['B', 'B'], r
        call('flow_close', connector='B', reason='maintenance')
        r = call('flow_route', plan=plan, **{'from': 'R204-F1', 'to': 'R204-F3'}, mode='trolley')
        assert r['seconds'] == 150 and [s['kind'] for s in r['steps']] == ['door', 'lift', 'lift', 'door'] and r['closed'] == ['B'], r
        print('C4: closing lift B changes the trolley route from 90 s to 150 s (independent oracle for door legs)')

        # C5: with the corridor shaft as stairs, a closed lift leaves no trolley route; walking uses the stairs.
        stairs = tower(hall='stairs')
        assert not call('flow_route', plan=stairs, **{'from': 'R204-F1', 'to': 'R204-F3'}, mode='trolley')['reachable']
        w = call('flow_route', plan=stairs, **{'from': 'R204-F1', 'to': 'R204-F3'}, mode='walk')
        assert w['reachable'] and 'stairs' in [s['kind'] for s in w['steps']], w
        call('flow_open', connector='B')
        t = call('flow_route', plan=stairs, **{'from': 'C1-F1', 'to': 'C1-F3'}, mode='trolley')
        assert t['reachable'] and 'stairs' not in [s['kind'] for s in t['steps']], t
        print('C5: a trolley never takes stairs; walking may')

        # Flow separation: lift A is staff-only. A patient flow avoids it; staff may use it.
        call('flow_rule_set', connector='A', flows=['staff'])
        call('flow_close', connector='B')
        assert not call('flow_route', plan=plan, **{'from': 'C1-F1', 'to': 'C1-F3'}, mode='trolley', flow='patient')['reachable']
        assert call('flow_route', plan=plan, **{'from': 'C1-F1', 'to': 'C1-F3'}, mode='trolley', flow='staff')['reachable']
        assert call('flow_route', plan=plan, **{'from': 'C1-F1', 'to': 'C1-F3'}, mode='trolley')['reachable']  # no flow named
        expect('Unknown flow', call, 'flow_rule_set', connector='A', flows=['vip'])
        expect('Read-only role', call, 'flow_close', role='observer', connector='A')
        print('Flow rules: a staff-only lift is excluded from patient routes')

        # C6 reservations on the 100-bed hospital: two competing requests for one wheelchair.
        rev = call('save', plan=H100, revision=0)['draft']['revision']
        reg = call('registry_import', importId='hr', staff=[dict(externalId='HR-1', surname='Brook', givenName='Ada', departmentId='D1', role='nurse'),
                                                             dict(externalId='HR-2', surname='Vance', givenName='Lea', departmentId='D2', role='nurse')],
                    episodes=[dict(externalId=f'EP-{i}', surname=f'Case{i}', givenName='P', departmentId='D1') for i in range(6)])
        eps = [e['id'] for e in reg['episodes']]
        nurse1 = next(s['id'] for s in reg['staff'] if s['departmentId'] == 'D1')
        nurse2 = next(s['id'] for s in reg['staff'] if s['departmentId'] == 'D2')
        chairs = [o['id'] for o in H100['items'] if o['kind'] == 'wheelchair']
        assert len(chairs) == 5
        win = dict(fromMs=600000, toMs=1800000)
        first = call('flow_reserve', itemId=chairs[0], holderType='episode', holderId=eps[0], **win)
        assert first['reservation']['item'] == chairs[0]
        expect('alternative', call, 'flow_reserve', itemId=chairs[0], holderType='episode', holderId=eps[1], **win)
        second = call('flow_reserve', itemId=chairs[0], holderType='episode', holderId=eps[1], acceptAlternative=True, **win)
        assert second['alternativeFor'] == chairs[0] and second['reservation']['item'] != chairs[0]
        later = call('flow_reserve', itemId=chairs[0], holderType='episode', holderId=eps[2], fromMs=1800000, toMs=2400000)
        assert later['reservation']['item'] == chairs[0]  # no overlap: the same chair is free afterwards
        for e in eps[2:5]:
            call('flow_reserve', itemId=chairs[0], holderType='episode', holderId=e, acceptAlternative=True, **win)
        expect('no alternative is free', call, 'flow_reserve', itemId=chairs[0], holderType='episode', holderId=eps[5], acceptAlternative=True, **win)
        expect('Access denied', call, 'flow_reserve', role='nurse', staffId=nurse2, itemId=chairs[0], holderType='episode', holderId=eps[5], fromMs=0, toMs=1000)
        rid = first['reservation']['id']
        expect('not issued', call, 'flow_return', reservationId=rid)
        call('flow_issue', role='nurse', staffId=nurse1, reservationId=rid)
        expect('not yet issued', call, 'flow_cancel', reservationId=rid)
        call('flow_return', role='nurse', staffId=nurse1, reservationId=rid)
        view = call('flow_read', role='observer')
        assert all('holderId' not in r for r in view['reservations'])
        assert next(r for r in call('flow_read')['reservations'] if r['id'] == rid)['status'] == 'returned'
        print('C6 reserves: one chair to the first request, an available alternative to the second, issue and return')

        # C6 devices: packets measured before an assignment stay with the previous owner; a pilot refuses demo events.
        lst = call('device_list')
        generic = dict(id='generic-json', kind='envelope', envelope=dict(items='', address='mac', rssi='rssi', advertisement='rawData',
                                                                         time='timestamp', timeUnit='ms', receiver='gateway'))
        call('device_profiles_set', profiles=[generic],
             devicesRevision=lst['devicesRevision'])

        def ingest(t, **kw):
            return call('device_ingest', envelope='generic-json', timeMs=t,
                        body=[dict(mac='AA:00:00:00:00:01', rssi=-60, rawData=IBEACON, gateway='gw', timestamp=t)], **kw)
        ingest(1000)
        identity = call('device_list')['discovered'][0]['identity']
        call('device_add', devicesRevision=call('device_list')['devicesRevision'], identity=identity, kind='badge', label='Badge')
        dev = call('device_list')['devices'][0]['id']
        call('device_assign', devicesRevision=call('device_list')['devicesRevision'], id=dev, type='staff', target=nurse1, timeMs=5000)
        assert ingest(4000)['blockedOldOwner'] == 1
        assert ingest(5000)['matched'] == 1
        call('device_assign', devicesRevision=call('device_list')['devicesRevision'], id=dev, type='staff', target=nurse2, timeMs=6000)
        assert ingest(5500)['blockedOldOwner'] == 1  # a delayed packet of the first nurse
        assert ingest(6500)['matched'] == 1
        c = call('device_list')['config']
        call('device_config_set', devicesRevision=call('device_list')['devicesRevision'], minRssi=c['minRssi'], hysteresisDb=c['hysteresisDb'],
             dwellMs=c['dwellMs'], staleMs=c['staleMs'], lowBatteryPercent=c['lowBatteryPercent'], acceptDemo=False)
        expect('not accepted in pilot mode', ingest, 7000)
        assert ingest(7000, origin='bench')['matched'] == 1
        print('C6 devices: previous owner packets blocked after reassignment; demo events refused in pilot mode')

        # Persistence.
        assert Ward(profile, Path(scratch))(dict(action='flow_read', role='tester')) == call('flow_read', role='tester')
        print('H05 persistence: flow state reopens identical')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
