"""Device registry over the engine's DeviceLink: any vendor through JSON profiles, discovery, registration,
assignment to staff, episodes, assets and rooms, room presence from receivers, alerts, vitals visibility by role,
and persistence. Synthetic people and synthetic radio packets only. Run with a built profile and the engine:

    ENGINE="$AIVERSE" python3 tests/devices.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
import os
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

ENGINE = Path(os.environ.get('ENGINE', root.parent / 'AIVERSE')).resolve()
SHIPPED = ENGINE / 'libraries/devices/profiles'
PLAN = json.loads((root / 'examples/hospital100.json').read_text())
STAFF = [dict(externalId='HR-1', surname='Brook', givenName='Ada', departmentId='D1', role='nurse'),
         dict(externalId='HR-2', surname='Vance', givenName='Lea', departmentId='D2', role='nurse')]
EPISODES = [dict(externalId='EP-1', surname='Marlow', givenName='Iris', departmentId='D1')]
NAMES = {'Brook', 'Ada', 'Vance', 'Lea', 'Marlow', 'Iris'}

IBEACON = '0201061aff4c000215f7826da64fa24e988024bc5b71e0893e00010102c5'          # badge, identity ibeacon:...:1:258
SOS_TAG = '0201060dffffffa108{sos:02x}{battery:02x}112233445566'                      # vendor band described by a profile
RUUVI = '0201061BFF99040513C85714C7CC00240008041CAB76F41C3CC6A5B9E0AD06'             # room sensor (Ruuvi RAWv2)
SOS_PROFILE = dict(id='demo-sos-band', kind='frame', vendor='Example', model='SOS band',
                   match=dict(manufacturer=65535, prefix='a108'), identity=dict(offset=4, size=6),
                   fields=[dict(kind='button', offset=2, mask=1, skipZero=True), dict(kind='batteryPercent', offset=3)])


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

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            return service(dict(action=action, **kw))

        call('save', plan=PLAN, revision=0)
        reg = call('registry_import', importId='hr', staff=STAFF, episodes=EPISODES)
        staff = {s['externalId']: s['id'] for s in reg['staff']}
        episode = reg['episodes'][0]['id']
        state = call('device_list')
        rev = lambda: call('device_list')['devicesRevision']
        assert state['devices'] == [] and state['devicesRevision'] == 0

        # Profiles: shipped engine files plus a vendor profile written as data. A bad profile is refused whole.
        shipped = [json.loads((SHIPPED / f).read_text()) for f in
                   ('generic-json.json', 'app-readings.json', 'ruuvi-rawv2.json', 'minew-gateway-json.json')]
        bad = dict(SOS_PROFILE, id='broken', fields=[dict(kind='pulse', offset=0)])
        expect('Profile rejected', call, 'device_profiles_set', profiles=shipped + [bad], devicesRevision=0)
        call('device_profiles_set', profiles=shipped + [SOS_PROFILE], devicesRevision=0)
        assert len(call('device_list')['profiles']) == 5
        # Merge mode adds or replaces by ID without dropping the rest.
        call('device_profiles_set', profiles=[dict(SOS_PROFILE, model='SOS band v2')], profileMode='merge', devicesRevision=rev())
        merged = call('device_list')['profiles']
        assert len(merged) == 5 and next(p for p in merged if p['id'] == 'demo-sos-band')['model'] == 'SOS band v2'

        def sightings(t, items):
            return call('device_ingest', envelope='generic-json', timeMs=t,
                        body=[dict(mac=m, rssi=r, rawData=adv, gateway=g, timestamp=t) for m, r, adv, g in items])

        # Discovery: unregistered devices are listed for the coordinator, with their decoded identity.
        first = sightings(1000, [('AA:00:00:00:00:01', -60, IBEACON, 'gw-r001'),
                                 ('AA:00:00:00:00:02', -62, SOS_TAG.format(sos=0, battery=80), 'gw-r001'),
                                 ('AA:00:00:00:00:03', -70, RUUVI, 'gw-r001')])
        assert first['discovered'] == 3 and first['matched'] == 0
        found = {d['identity']: d for d in call('device_list')['discovered']}
        badge_id = next(i for i in found if i.startswith('ibeacon:'))
        assert set(found) == {badge_id, 'demo-sos-band:112233445566', 'ruuvi-rawv2:c6a5b9e0ad06'}
        assert call('device_list', role='observer')['discovered'] == []
        expect('unknown envelope profile', call, 'device_ingest', envelope='nope', body=[], timeMs=1)

        # Registration: two receivers placed in rooms of different departments, then personal and room devices.
        def add(**kw):
            return call('device_add', devicesRevision=rev(), **kw)
        add(identity='gw-r001', kind='receiver', label='Gateway R001', room='R001', vendor='Minew', model='G1')
        add(identity='gw-r011', kind='receiver', label='Gateway R011', room='R011')
        expect('Unknown room', add, identity='gw-x', kind='receiver', room='NOPE')
        add(identity=badge_id, kind='badge', label='Badge 1')
        add(identity='demo-sos-tag-placeholder', kind='tag', label='Wheelchair 3')
        add(identity='demo-sos-band:112233445566', kind='band', label='Band 1')
        add(identity='ruuvi-rawv2:c6a5b9e0ad06', kind='sensor', label='Ward climate')
        add(identity='app:watch-7', kind='watch', label='Watch 7')
        expect('already registered', add, identity=badge_id, kind='badge')
        expect('Devices changed', call, 'device_add', devicesRevision=0, identity='x', kind='tag')
        devs = {d['label']: d['id'] for d in call('device_list')['devices']}
        assert 'discovered' in call('device_list') and call('device_list')['discovered'] == []

        def assign(label, type_, target):
            return call('device_assign', devicesRevision=rev(), id=devs[label], type=type_, target=target)
        assign('Badge 1', 'staff', staff['HR-1'])
        assign('Band 1', 'episode', episode)
        assign('Watch 7', 'staff', staff['HR-1'])
        assign('Wheelchair 3', 'asset', 'Wheelchair 3')
        assign('Ward climate', 'room', 'R001')
        expect('cannot be assigned', assign, 'Badge 1', 'episode', episode)
        expect('Unknown staff', assign, 'Watch 7', 'staff', 'S99')

        # Presence: the badge is first heard in R001, then near the R011 gateway; it moves only after leading by
        # the hysteresis margin for the dwell time.
        def badge(t, gw, rssi):
            return sightings(t, [('AA:00:00:00:00:01', rssi, IBEACON, gw)])
        r = badge(2000, 'gw-r001', -60)
        assert r['matched'] == 1 and r['zoneChanges'] == [dict(deviceId=devs['Badge 1'], **{'from': ''}, to='R001', timeMs=2000)]
        badge(2500, 'gw-r011', -75)
        moves = [c for t in range(3000, 9000, 500) for c in badge(t, 'gw-r011', -50)['zoneChanges']]
        # The R001 gateway still hears it until it goes stale; the switch waits for lead + 3 s dwell.
        assert len(moves) == 1 and moves[0]['from'] == 'R001' and moves[0]['to'] == 'R011', moves
        assert moves[0]['timeMs'] >= 6000, moves
        listed = {d['label']: d for d in call('device_list')['devices']}
        assert listed['Badge 1']['presence']['zone'] == 'R011'
        assert listed['Badge 1']['last']['receiver'] == 'gw-r011'

        # Alerts: SOS press and low battery (once, on crossing the threshold); environment from the room sensor.
        a = sightings(9000, [('AA:00:00:00:00:02', -61, SOS_TAG.format(sos=1, battery=40), 'gw-r001'),
                             ('AA:00:00:00:00:03', -70, RUUVI, 'gw-r001')])
        assert [x['kind'] for x in a['alerts']] == ['button'] and a['alerts'][0]['deviceId'] == devs['Band 1']
        low = sightings(9500, [('AA:00:00:00:00:02', -61, SOS_TAG.format(sos=0, battery=12), 'gw-r001')])
        assert [x['kind'] for x in low['alerts']] == ['battery']
        assert sightings(9600, [('AA:00:00:00:00:02', -61, SOS_TAG.format(sos=0, battery=11), 'gw-r001')])['alerts'] == []
        listed = {d['label']: d for d in call('device_list')['devices']}
        assert listed['Ward climate']['environment']['temperatureCenti'] == 2532
        assert listed['Band 1']['battery']['percent'] == 11 and listed['Band 1']['presence']['zone'] == 'R001'
        seq = a['alerts'][0]['seq']
        call('device_alert_ack', devicesRevision=rev(), alertSeq=seq)
        assert next(x for x in call('device_list')['alerts'] if x['seq'] == seq)['acknowledged']

        # Watch through the app profile: heart rate and SOS without any radio packet.
        w = call('device_ingest', envelope='app', timeMs=10000,
                 body=dict(readings=[dict(device='watch-7', heartRate=92, sos=0, battery=70, via='iphone-1')]))
        assert w['matched'] == 1 and w['zoneChanges'] == []
        assert next(d for d in call('device_list')['devices'] if d['label'] == 'Watch 7')['vitals']['heartRate'] == 92

        # Roles: the D1 nurse sees D1 people's devices with vitals; the D2 nurse does not see them at all; an
        # observer sees every device with masked names and no vitals; room devices are visible to everyone.
        n1 = call('device_list', role='nurse', staffId=staff['HR-1'])
        assert {d['label'] for d in n1['devices']} >= {'Badge 1', 'Watch 7', 'Band 1', 'Ward climate', 'Gateway R001'}
        assert next(d for d in n1['devices'] if d['label'] == 'Watch 7')['vitals']['heartRate'] == 92
        assert 'identity' not in n1['devices'][0]
        n2 = call('device_list', role='nurse', staffId=staff['HR-2'])
        assert not {'Badge 1', 'Watch 7', 'Band 1'} & {d['label'] for d in n2['devices']}
        assert {'Ward climate', 'Wheelchair 3'} <= {d['label'] for d in n2['devices']}
        assert not any(a['deviceId'] == devs['Band 1'] for a in n2['alerts'])
        obs = call('device_list', role='observer')
        watch = next(d for d in obs['devices'] if d['label'] == 'Watch 7')
        assert 'vitals' not in watch and watch['assignedTo']['person']['masked']
        text = json.dumps(obs, ensure_ascii=False)
        assert not any(name in text for name in NAMES)
        for role in ('observer', 'nurse'):
            kw = dict(role=role, staffId=staff['HR-1']) if role == 'nurse' else dict(role=role)
            expect('Read-only role', call, 'device_add', devicesRevision=rev(), identity='x', kind='tag', **kw)
            expect('Read-only role', call, 'device_ingest', envelope='app', body=dict(readings=[]), **kw)
        poll = call('device_list', sinceDevicesRevision=rev())
        assert poll == dict(unchanged=True, devicesRevision=rev())

        # Silence: a device not heard for the stale time leaves its room.
        quiet = call('device_ingest', envelope='generic-json', timeMs=30000, body=[])
        assert any(c['deviceId'] == devs['Badge 1'] and c['to'] == '' for c in quiet['zoneChanges']), quiet
        assert 'presence' not in next(d for d in call('device_list')['devices'] if d['label'] == 'Badge 1')

        # Unassign drops vitals; retire stops matching (the device is discovered again if still heard).
        call('device_unassign', devicesRevision=rev(), id=devs['Watch 7'])
        assert 'vitals' not in next(d for d in call('device_list')['devices'] if d['label'] == 'Watch 7')
        call('device_retire', devicesRevision=rev(), id=devs['Badge 1'])
        again = badge(31000, 'gw-r001', -60)
        assert again['matched'] == 0 and again['discovered'] == 1
        expect('retired', call, 'device_assign', devicesRevision=rev(), id=devs['Badge 1'], type='staff', target=staff['HR-1'])

        # The journal keeps IDs only: no names, no vitals.
        journal = call('device_journal')['entries']
        assert {e['kind'] for e in journal} >= {'profiles', 'add', 'assign', 'ack', 'unassign', 'retire'}
        jt = json.dumps(journal)
        assert not any(name in jt for name in NAMES) and 'heartRate' not in jt
        expect('Coordinator required', call, 'device_journal', role='nurse', staffId=staff['HR-1'])

        # Persistence: a new service instance sees the same registry.
        assert Ward(profile, Path(scratch))(dict(action='device_list', role='tester')) == call('device_list', role='tester')
        print('Devices: profiles as data, discovery, receivers in rooms, badge R001→R011 with dwell, SOS and battery '
              'alerts, room sensor, watch vitals, role filters, stale exit, retire, journal without names, persistence')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
