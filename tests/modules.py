"""D01–D09 and W3, W4, W6–W8 acceptance on synthetic data (docs/hospital-sdk-plan.md, «Проверки D01–D09»):
schedule with vacation deficit, rest after night and a stale draft (D01, W3 tie-break by task speed); equipment
passport, tag replace, overdue inspection and one repair per command (D02); kitchen orders from placements (D03);
room climate requests on the third minute, invalid humidity, gaps and history by zone (D04); linen turnover (D05);
relative's cabinet (D06); plan comparison by walked distance (D07); training scenarios (D08); department cost model
(D09); SOS to the nearest free nurse and a false alarm (W4); hand hygiene (W6); contact trace (W7); fatigue (W8).

    ENGINE="$AIVERSE" python3 tests/modules.py "$AIVERSE_STUDIO_PLUGIN_HOME"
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
STAFF = [dict(externalId=f'HR-{i}', surname=s, givenName=g, departmentId=d, role='nurse') for i, (s, g, d) in
         enumerate([('Brook', 'Ada', 'D1'), ('Cole', 'Bea', 'D1'), ('Dane', 'Cy', 'D1'), ('Vance', 'Lea', 'D2')], 1)]
EPISODES = [dict(externalId=f'EP-{i}', surname=s, givenName=g, departmentId='D1') for i, (s, g) in
            enumerate([('Marlow', 'Iris'), ('Pike', 'Owen'), ('Reyes', 'Nina')], 1)]
NAMES = {'Brook', 'Cole', 'Dane', 'Vance', 'Marlow', 'Pike', 'Reyes', 'Ada', 'Bea', 'Cy', 'Lea', 'Iris', 'Owen', 'Nina'}
# Ready readings for the test: room climate, dispenser presses and watch heart rate without radio frames.
LAB = dict(id='lab', kind='envelope', vendor='Test', model='Synthetic readings',
           envelope=dict(items='readings', device='device', time='timestamp', timeUnit='ms', receiver='via',
                         values=dict(temperatureCenti='t', humidityCenti='h', button='press', heartRate='hr')))


SOS_PROFILE = dict(id='demo-sos-band', kind='frame', vendor='Example', model='SOS band',
                   match=dict(manufacturer=65535, prefix='a108'), identity=dict(offset=4, size=6),
                   fields=[dict(kind='button', offset=2, mask=1, skipZero=True), dict(kind='batteryPercent', offset=3)])


def sos_band(press):
    return '0201060dffffffa108%02x50112233445566' % press


def ibeacon(minor):
    return '0201061aff4c000215f7826da64fa24e988024bc5b71e0893e0001%04xc5' % minor


def expect(error, fn, *a, **kw):
    try:
        fn(*a, **kw)
    except ValueError as e:
        assert error in str(e), (error, str(e))
    else:
        raise AssertionError('expected ' + error)


def strip(plan_rooms):
    """A vertical chain of 300 cm wide rooms (depth ≤ 50 m each) joined by doors on the shared walls; (code, depth cm, door below)."""
    items, y = [], 0
    for code, depth, door in plan_rooms:
        items.append(dict(id=code, code=code, kind='room', use='hall', name=code, x=0, y=y, w=300, d=depth, angle=0))
        y += depth
        if door:
            items.append(dict(id='D-' + code, code='D-' + code, kind='door', name='D-' + code, x=100, y=y, w=100, d=0, angle=0))
    return dict(schema=1, seed=1, items=items)


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))
        ids = iter(range(1, 100000))
        reads = {'read', 'save', 'registry_import', 'registry_read', 'placement_set', 'occupancy_read', 'work_read',
                 'device_list', 'device_ingest', 'device_add', 'device_assign', 'device_profiles_set', 'device_config_set',
                 'device_climate_rule', 'device_climate_close', 'schedule_read', 'fatigue_read', 'services_read',
                 'finance_summary', 'relative_view', 'relative_notifications', 'relative_diagnostics', 'relative_grant',
                 'relative_revoke', 'hygiene_read', 'climate_read', 'contacts_trace', 'compare_routes',
                 'compare_variant_save', 'compare_variant_close', 'training_read', 'training_scenario_save',
                 'training_attempt', 'flow_route'}

        def call(action, **kw):
            kw.setdefault('role', 'coordinator')
            if action in ('device_config_set', 'device_climate_rule', 'device_climate_close') and 'devicesRevision' not in kw:
                kw['devicesRevision'] = service(dict(action='device_list', role='coordinator'))['devicesRevision']
            if action not in reads:
                kw.setdefault('commandId', f'c{next(ids)}')
            return service(dict(action=action, **kw))

        def nurse(sid, action, **kw):
            return call(action, role='nurse', staffId=sid, **kw)

        def new_task(**kw):
            before = {t['id'] for t in call('work_read')['tasks']}
            return next(t['id'] for t in call('work_task_create', **kw)['tasks'] if t['id'] not in before)

        rev = call('save', plan=PLAN, revision=0)['draft']['revision']
        reg = call('registry_import', importId='hr', staff=STAFF, episodes=EPISODES)
        s = {x['externalId']: x['id'] for x in reg['staff']}
        a, b, c, d2 = s['HR-1'], s['HR-2'], s['HR-3'], s['HR-4']
        eps = [e['id'] for e in reg['episodes']]
        beds = call('occupancy_read')['beds']
        d1beds = sorted(k for k, v in beds.items() if v.get('departmentId') == 'D1')
        registry_rev = reg['registryRevision']
        for i, ep in enumerate(eps):
            r = call('placement_set', placement='admit', episodeId=ep, bed=d1beds[i], commandId=f'adm{i}', revision=rev,
                     registryRevision=registry_rev)
            registry_rev = r['registryRevision']

        # ---- D01 · W3 -----------------------------------------------------------------------------------------------
        call('schedule_staff_set', targetStaffId=a, qualifications=['icu'], maxShifts=5)
        call('schedule_staff_set', targetStaffId=b, qualifications=['icu'], maxShifts=5)
        call('schedule_staff_set', targetStaffId=c, qualifications=['icu'], maxShifts=5, vacations=[dict(fromDay=0, toDay=9)])
        call('schedule_demand_set', demand=[dict(day=0, slot='day', departmentId='D1', qualification='icu', need=3),
                                            dict(day=1, slot='night', departmentId='D1', qualification='icu', need=1),
                                            dict(day=2, slot='day', departmentId='D1', qualification='icu', need=2)])
        draft = call('schedule_generate', fromDay=0, days=3)['draft']
        by = lambda day, slot: sorted(x['staffId'] for x in draft['assignments'] if x['day'] == day and x['slot'] == slot)
        assert by(0, 'day') == sorted([a, b]) and c not in json.dumps(draft['assignments']), draft
        assert dict(day=0, slot='day', departmentId='D1', qualification='icu', missing=1) in draft['deficits'], draft
        night = by(1, 'night')
        assert len(night) == 1 and night[0] not in by(2, 'day'), draft  # no day slot after a night slot
        assert any(x['day'] == 2 and x['missing'] == 1 for x in draft['deficits'])
        assert all('why' in x for x in draft['assignments'])
        call('schedule_staff_set', targetStaffId=b, qualifications=['icu'], maxShifts=4)
        expect('Generate again', call, 'schedule_approve', draftRevision=draft['revision'])
        second = call('schedule_generate', fromDay=0, days=3)['draft']
        expect('Draft changed', call, 'schedule_approve', draftRevision=draft['revision'])
        approved = call('schedule_approve', draftRevision=second['revision'])['approved']
        assert approved['revision'] == second['revision'] and approved['approvedBy'] == 'coordinator'
        expect('Read-only role', nurse, a, 'schedule_generate', fromDay=0, days=1)
        print('D01: vacation deficit of one, rest after night, stale draft refused, approval of the current draft')

        # W3: equal load, the faster median task time breaks the tie (A takes 10 min, B 1 min).
        call('work_shift_open', departmentId='D1', staff=[a, b], minutes=12 * 60)
        for who, minutes in ((a, 10), (b, 1)):
            t = new_task(kind='care', title='Round', departmentId='D1', episodeId=eps[0])
            call('work_offer', taskId=t, candidates=[who])
            nurse(who, 'work_accept', taskId=t)
            call('work_step', seconds=minutes * 60)
            nurse(who, 'work_done', taskId=t)
        call('schedule_demand_set', demand=[dict(day=20, slot='day', departmentId='D1', qualification='icu', need=1)])
        tie = call('schedule_generate', fromDay=20, days=1)['draft']['assignments']
        assert [x['staffId'] for x in tie] == [b] and 'tie broken by shorter median task time' in tie[0]['why'], tie
        print('W3: equal load, tie broken by the shorter median task time (explained, no score shown)')

        # ---- D09 (tasks above are two done care tasks) ----------------------------------------------------------
        t = new_task(kind='delivery', title='Linen', departmentId='D1')
        call('work_offer', taskId=t, candidates=[a])
        nurse(a, 'work_accept', taskId=t)
        nurse(a, 'work_done', taskId=t)
        expect('Access denied', call, 'finance_summary', role='observer')
        expect('Access denied', nurse, a, 'finance_summary')
        expect('Access denied', call, 'services_read', role='observer', section='finance')
        call('finance_rate_set', role='finance', kind='care', totalCents=10000, tasks=5)
        assert call('services_read', role='finance', section='finance')['rates']['care']['perTaskCents'] == 2000
        summary = call('finance_summary', role='finance')
        assert summary['tasksCents'] == 4000 and summary['tasksWithoutRate'] == {'delivery': 1}, summary
        expect('Access denied', call, 'work_read', role='finance')

        # ---- D02 ----------------------------------------------------------------------------------------------------
        chairs = [o['id'] for o in PLAN['items'] if o['kind'] == 'wheelchair']
        items = [dict(externalId='EQ-1', name='Wheelchair 1', tag='T-1', itemId=chairs[0], nextCheckMs=10 ** 12),
                 dict(externalId='EQ-2', name='Wheelchair 2', tag='T-2', itemId=chairs[1], nextCheckMs=0)]
        call('equipment_import', importId='eq-1', items=items)
        call('equipment_import', importId='eq-1', items=items)
        expect('Import ID conflict', call, 'equipment_import', importId='eq-1', items=items[:1])
        call('equipment_repair', equipmentId='EQ-1', costCents=1500, commandId='rep-1')
        call('equipment_repair', equipmentId='EQ-1', costCents=1500, commandId='rep-1')
        expect('Command ID conflict', call, 'equipment_repair', equipmentId='EQ-1', costCents=900, commandId='rep-1')
        call('equipment_import', importId='eq-2', items=[dict(items[0], tag='T-9')])
        eq = call('services_read', section='equipment')
        assert len(eq['items']) == 2 and eq['items']['EQ-1']['tag'] == 'T-9' and len(eq['repairs']) == 1, eq
        win = dict(fromMs=0, toMs=600000)
        first = call('flow_reserve', itemId=chairs[1], holderType='episode', holderId=eps[0], acceptAlternative=True, **win)
        assert first['reservation']['item'] != chairs[1] and first['alternativeFor'] == chairs[1], first
        other = call('flow_reserve', itemId=chairs[2], holderType='episode', holderId=eps[1], **win)
        assert other['reservation']['item'] == chairs[2]
        print('D02: import repeat and tag replace keep one passport, one repair per command, overdue item never offered')

        later = call('finance_summary', role='finance')
        assert later['repairsCents'] == 1500 and later['knownCents'] == 4000 + 1500, later
        call('equipment_repair', equipmentId='EQ-1', costCents=1500, commandId='rep-1')
        assert call('finance_summary', role='finance') == later
        print('D09: 100 USD / 5 tasks = 20 USD a task, known part 40 USD without the unrated task, repeat repair keeps the total, no access without a role')

        # ---- D03 ----------------------------------------------------------------------------------------------------
        call('kitchen_diet_set', episodeId=eps[0], diet='diabetic')
        nurse(a, 'kitchen_diet_set', episodeId=eps[1], diet='soft')
        call('kitchen_diet_set', episodeId=eps[2], diet='npo')
        expect('Access denied', nurse, d2, 'kitchen_diet_set', episodeId=eps[0], diet='soft')
        orders = call('kitchen_generate', day=1, slot='lunch')['orders']
        assert sorted(o['diet'] for o in orders) == ['diabetic', 'soft'], orders
        r = call('placement_set', placement='transfer', episodeId=eps[0], fromBed=d1beds[0], bed=d1beds[5], commandId='tr0',
                 revision=rev, registryRevision=registry_rev)
        registry_rev = r['registryRevision']
        orders = call('kitchen_generate', day=1, slot='lunch')['orders']
        assert len(orders) == 2 and d1beds[5] in [o['bed'] for o in orders] and d1beds[0] not in [o['bed'] for o in orders]
        r = call('placement_set', placement='release', episodeId=eps[1], bed=d1beds[1], commandId='rel1', revision=rev,
                 registryRevision=registry_rev)
        registry_rev = r['registryRevision']
        orders = call('kitchen_generate', day=1, slot='lunch')['orders']
        assert [o['bed'] for o in orders] == [d1beds[5]], orders
        call('kitchen_reconcile', day=1, slot='lunch')
        expect('Already reconciled', call, 'kitchen_reconcile', day=1, slot='lunch')
        kitchen = call('services_read', section='kitchen')
        text = json.dumps(kitchen)
        assert not any(name in text for name in NAMES) and 'episodeId' not in text, kitchen
        assert kitchen['reconciled']['1:lunch']['orders'] == 1
        print('D03: orders from placements only, transfer moves the bed without a duplicate, released episode withdrawn, one reconciliation, no names')

        # ---- D05 ----------------------------------------------------------------------------------------------------
        call('laundry_receive', expected=40, counted=38)
        l = call('services_read', section='laundry')
        assert (l['inUse'], l['reconcile']) == (38, 2), l
        call('laundry_send', batchId='B1', qty=38)
        call('laundry_return', batchId='B1', counted=36)
        l = call('services_read', section='laundry')
        assert (l['clean'], l['reconcile'], l['atLaundry']) == (36, 4, 0), l
        expect('Unknown or returned batch', call, 'laundry_return', batchId='B1', counted=36)
        call('laundry_issue', qty=35)
        nurse(a, 'laundry_issue', qty=1)
        expect('Not enough clean linen', nurse, b, 'laundry_issue', qty=1)
        assert call('services_read', section='laundry')['clean'] == 0
        print('D05: 40 received → 38 in use and 2 to check; returned 36 clean and 4 to check; the last piece issued once')

        # ---- D06 ----------------------------------------------------------------------------------------------------
        expect('Unknown field', call, 'relative_grant', episodeId=eps[0], fields=['diagnosis'])
        g1 = call('relative_grant', episodeId=eps[0], fields=['status', 'bed'])
        g2 = call('relative_grant', episodeId=eps[2], fields=['department'])
        v1 = call('relative_view', role='relative', grantId=g1['grantId'], accessCode=g1['accessCode'])
        assert v1 == dict(grantId=g1['grantId'], status='active', bed=d1beds[5]), v1
        v2 = call('relative_view', role='relative', grantId=g2['grantId'], accessCode=g2['accessCode'])
        assert v2 == dict(grantId=g2['grantId'], departmentId='D1'), v2
        expect('Access denied', call, 'relative_view', role='relative', grantId=g1['grantId'], accessCode=g2['accessCode'])
        for op in ('registry_read', 'work_read', 'device_list', 'relative_diagnostics'):
            expect('Access denied', call, op, role='relative', grantId=g1['grantId'], accessCode=g1['accessCode'])
        notes = call('relative_notifications', role='relative', grantId=g1['grantId'], accessCode=g1['accessCode'])
        assert notes['notifications'] and all(set(x) == {'seq', 'kind'} for x in notes['notifications']), notes
        diag = call('relative_diagnostics')
        assert diag == dict(activeGrants=2, revokedGrants=0)
        for blob in (notes, diag):
            text = json.dumps(blob)
            assert not any(name in text for name in NAMES) and 'BED' not in text
        call('relative_revoke', grantId=g1['grantId'])
        expect('Access revoked', call, 'relative_view', role='relative', grantId=g1['grantId'], accessCode=g1['accessCode'])
        expect('Access revoked', call, 'relative_notifications', role='relative', grantId=g1['grantId'], accessCode=g1['accessCode'])
        assert call('relative_view', role='relative', grantId=g2['grantId'], accessCode=g2['accessCode']) == v2
        print('D06: per-field grants, episodes isolated, cabinet only, revoke hides the card, notices and diagnostics without personal data')

        # ---- Devices for D04, W4, W6, W7, W8 ------------------------------------------------------------------------
        shipped = [json.loads((SHIPPED / f).read_text()) for f in ('generic-json.json', 'app-readings.json')]
        call('device_profiles_set', profiles=shipped + [LAB, SOS_PROFILE], devicesRevision=call('device_list')['devicesRevision'])
        call('device_config_set', minRssi=-95, hysteresisDb=3, dwellMs=0, staleMs=60000, lowBatteryPercent=15)
        drev = lambda: call('device_list')['devicesRevision']

        def add(identity, kind, label, room=None):
            kw = dict(room=room) if room else {}
            call('device_add', devicesRevision=drev(), identity=identity, kind=kind, label=label, **kw)
            return next(x['id'] for x in call('device_list')['devices'] if x['label'] == label)

        def assign(dev, type_, target, **kw):
            call('device_assign', devicesRevision=drev(), id=dev, type=type_, target=target, **kw)

        for room in ('R001', 'R002', 'R010'):
            add('gw-' + room, 'receiver', 'Gateway ' + room, room)
        heard = {}

        def hear(t, items):
            r = call('device_ingest', envelope='generic-json', timeMs=t,
                     body=[dict(mac='AA:00:00:00:00:%02x' % minor, rssi=rssi, gateway='gw-' + room, timestamp=t,
                                rawData=sos_band(minor - 100) if minor >= 100 else ibeacon(minor)) for minor, room, rssi in items])
            for x in r['zoneChanges']:
                heard.setdefault(x['deviceId'], []).append(x)
            return r

        hear(100, [(1, 'R002', -50), (2, 'R010', -50), (100, 'R001', -50), (4, 'R001', -50)])
        found = sorted(x['identity'] for x in call('device_list')['discovered'] if x['identity'].startswith('ibeacon:'))
        assert len(found) == 3, found
        ident = {int(i.rsplit(':', 1)[1]): i for i in found}
        badge_a = add(ident[1], 'badge', 'Badge A')
        badge_b = add(ident[2], 'badge', 'Badge B')
        band = add('demo-sos-band:112233445566', 'band', 'Band 1')
        badge_c = add(ident[4], 'badge', 'Badge C')
        assign(badge_a, 'staff', a, timeMs=0)
        assign(badge_b, 'staff', b, timeMs=0)
        assign(band, 'episode', eps[0], timeMs=0)
        assign(badge_c, 'staff', c, timeMs=0)
        hear(1000, [(1, 'R002', -50), (2, 'R010', -50), (100, 'R001', -50), (4, 'R001', -50)])
        zone = lambda dev: next(x for x in call('device_list')['devices'] if x['id'] == dev).get('presence', {}).get('zone')
        assert (zone(badge_a), zone(badge_b), zone(band), zone(badge_c)) == ('R002', 'R010', 'R001', 'R001')

        # ---- W4: the band's SOS goes to the nearer free on-duty nurse -------------------------------------------
        to_a = call('flow_route', **{'from': 'R002', 'to': 'R001'}, mode='walk', flow='staff')['seconds']
        to_b = call('flow_route', **{'from': 'R010', 'to': 'R001'}, mode='walk', flow='staff')['seconds']
        assert to_a < to_b, (to_a, to_b)
        r = hear(2300, [(101, 'R001', -50)])  # the patient presses SOS on the band
        assert len(r['sosTasks']) == 1, r
        task = next(t for t in call('work_read')['tasks'] if t['id'] == r['sosTasks'][0])
        assert task['kind'] == 'sos' and task['candidates'][0] == a and task['status'] == 'offered', task
        expect('Read-only role', nurse, a, 'work_cancel', taskId=task['id'])
        nurse(a, 'work_accept', taskId=task['id'])
        nurse(a, 'work_false_alarm', taskId=task['id'])
        after = next(t for t in call('work_read')['tasks'] if t['id'] == task['id'])
        assert after['status'] == 'cancelled' and after.get('falseAlarm'), after
        expect('Not an open SOS task', nurse, a, 'work_false_alarm', taskId=task['id'])
        print(f'W4: SOS in R001 offered first to the nurse {to_a} s away (not {to_b} s), false alarm withdrawn')

        # ---- W8: fatigue after a long shift, heart rate only with consent ------------------------------------------
        watch_a, watch_b = add('lab:watch-a', 'watch', 'Watch A'), add('lab:watch-b', 'watch', 'Watch B')
        assign(watch_a, 'staff', a, timeMs=0)
        assign(watch_b, 'staff', b, timeMs=0)
        call('device_ingest', envelope='lab', timeMs=3000, body=dict(readings=[dict(device='watch-a', timestamp=3000, hr=96),
                                                                             dict(device='watch-b', timestamp=3000, hr=88)]))
        call('schedule_staff_set', targetStaffId=a, qualifications=['icu'], maxShifts=5, vitalsConsent=True)
        call('work_step', seconds=7 * 3600)
        tired = {x['staffId']: x for x in call('fatigue_read')['staff']}
        assert set(tired) == {a, b} and all('long time on shift without a break' in x['hints'] for x in tired.values()), tired
        assert tired[a]['heartRate'] == 96 and 'heartRate' not in tired[b], tired
        assert call('fatigue_read', continuousLimitMs=12 * 3600000)['staff'] == []
        expect('Coordinator required', nurse, a, 'fatigue_read')
        print('W8: long shift hints for both nurses; heart rate shown only with consent')

        # ---- W6: hand hygiene in R001: one entry with a dispenser use, one without -------------------------------
        disp = add('lab:disp-r001', 'dispenser', 'Dispenser R001')
        assign(disp, 'room', 'R001', timeMs=0)
        hear(10000, [(1, 'R001', -40)])                    # A enters R001
        call('device_ingest', envelope='lab', timeMs=10020, body=dict(readings=[dict(device='disp-r001', timestamp=10020, press=1)]))
        for t in range(20000, 26000, 500):
            hear(t, [(1, 'R002', -20)])                    # A leaves for R002
        hear(200000, [(1, 'R001', -20)])                   # A enters again, no press this time
        assert [x['to'] for x in heard[badge_a]][-3:] == ['R001', 'R002', 'R001'], heard[badge_a]
        hyg = call('hygiene_read', windowMs=60000)['departments']
        d1 = next(x for x in hyg if x['departmentId'] == 'D1')
        # C entered at 1 s and A at 10 s, both within a minute of the press at 10.02 s; A's second entry has no press.
        assert (d1['compliant'], d1['entries'], d1['percentTenths']) == (2, 3, 667), hyg
        assert not any(name in json.dumps(hyg) for name in NAMES) and a not in json.dumps(hyg)
        print(f"W6: hand hygiene {d1['compliant']}/{d1['entries']} entries in rooms with a dispenser, anonymous")

        # ---- W7: contacts of the patient in R001 ------------------------------------------------------------------
        trace = call('contacts_trace', type='episode', targetId=eps[0], fromMs=0, toMs=300000)
        who = {(x['type'], x['id']): x['overlapMs'] for x in trace['contacts']}
        assert trace['rooms'] == ['R001'] and ('staff', c) in who and ('staff', a) in who and ('staff', b) not in who, trace
        assert who[('staff', c)] > who[('staff', a)]
        expect('Coordinator required', nurse, a, 'contacts_trace', type='episode', targetId=eps[0])
        print('W7: contact trace from room presence: C and A shared R001 with the patient, B never did')

        # ---- D04 ------------------------------------------------------------------------------------------------
        sensor = add('lab:clim-1', 'sensor', 'Climate 1')
        assign(sensor, 'room', 'R001', timeMs=0)
        call('device_climate_rule', room='R001', maxTemperatureCenti=2600, minutes=3)
        clim = lambda at, **v: call('device_ingest', envelope='lab', timeMs=at,
                                    body=dict(readings=[dict(device='clim-1', timestamp=at, **v)]))['climateRequests']
        base = 1000000
        assert clim(base, t=2700) == [] and clim(base + 60000, t=2710) == [] and clim(base + 120000, t=2720) == []
        third = clim(base + 180000, t=2730)
        assert len(third) == 1 and third[0]['room'] == 'R001', third
        assert clim(base + 240000, t=2740) == []
        assert clim(base + 300000, h=10500) == []
        view = call('climate_read', nowMs=base + 300000, gapMs=600000)
        assert view['invalid'] == 1 and len(view['requests']) == 1 and view['gaps'] == []
        env = next(x for x in call('device_list')['devices'] if x['id'] == sensor)['environment']
        assert 'humidityCenti' not in env and env['temperatureCenti'] == 2740
        assert call('climate_read', nowMs=base + 300000 + 700000, gapMs=600000)['gaps'][0]['room'] == 'R001'
        call('device_climate_close', requestId=third[0]['id'])
        expect('Unknown or closed', call, 'device_climate_close', requestId=third[0]['id'])
        assign(sensor, 'room', 'R002', timeMs=base + 400000)
        clim(base + 400001, t=2100)
        print('D04: no request for two minutes, one on the third, humidity 105 % refused, data gap shown')

        # ---- D07 ----------------------------------------------------------------------------------------------------
        # A, three halls and B in a line: half of A + three halls + half of B = 120 m, or 90 m with shorter rooms.
        chain = lambda depth, last: [('A', depth, True), ('H1', depth, True), ('H2', depth, True), ('H3', depth, True),
                                     ('B', depth, last), ('C', 1000, False)]
        base_plan, variant = strip(chain(3000, True)), strip(chain(2250, False))
        trips = [{'from': 'A', 'to': 'B', 'count': 10}, {'from': 'A', 'to': 'C', 'count': 2}]
        cmp = call('compare_routes', basePlan=base_plan, variantPlan=variant, trips=trips)
        assert (cmp['baseTotalCm'], cmp['variantTotalCm'], cmp['deltaCm'], cmp['deltaPercentTenths']) == (120000, 90000, -30000, -250), cmp
        assert cmp['comparedTrips'] == 10 and cmp['unreachableVariant'] == 2 and cmp['unreachableBase'] == 0, cmp
        before = call('read')['draft']
        call('compare_variant_save', variant='short', plan=variant)
        again = call('compare_routes', basePlan=base_plan, variant='short', trips=trips)
        assert again == cmp
        call('compare_variant_close', variant='short')
        expect('Unknown variant', call, 'compare_routes', basePlan=base_plan, variant='short', trips=trips)
        assert call('read')['draft'] == before
        print('D07: 10 trips of 120 m and 90 m give −300 m (−25 %), unreachable trips apart, closing the variant keeps the plan')

        # ---- D08 ----------------------------------------------------------------------------------------------------
        steps = [dict(title='Offer 1', limitMs=60000), dict(title='Offer 2', limitMs=30000)]
        assert call('training_scenario_save', name='Night', steps=steps)['version'] == 1
        assert call('training_scenario_save', name='Night', steps=steps + [dict(title='Offer 3', limitMs=30000)])['version'] == 2
        work_before = call('work_read')
        r = nurse(a, 'training_attempt', name='Night', version=1, responses=[20000, None])
        assert r['version'] == 1 and r['missedAcceptances'] == 1 and [x['accepted'] for x in r['steps']] == [True, False], r
        r = call('training_attempt', name='Night', responses=[1000, 1000, 40000])
        assert r['version'] == 2 and r['missedAcceptances'] == 1
        g = call('training_attempt', name='Night', gatewayFail=True, responses=[])
        assert g['status'] == 'gateway-failed'
        assert call('work_read') == work_before
        tr = call('training_read')
        assert [x['version'] for x in tr['attempts']] == [1, 2, 2] and len(tr['scenarios']['Night']['versions']) == 2
        print('D08: missed acceptance reported, failed gateway leaves the working journal untouched, attempts keep scenario versions')

        # Persistence: a new service process reads the same documents.
        snapshot = (call('services_read', section='laundry'), call('schedule_read'), call('training_read'))
        reopened = Ward(profile, Path(scratch))
        reopen = lambda action, **kw: reopened(dict(action=action, role='coordinator', **kw))
        assert (reopen('services_read', section='laundry'), reopen('schedule_read'), reopen('training_read')) == snapshot
        print('Modules persistence: reopened documents identical')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
