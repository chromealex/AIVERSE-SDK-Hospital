"""Synthetic campus acceptance: several buildings on one site, typed connections,
helipads, engine roads with an ambulance drop-off, parking, cross-building
routing, arrivals, persistence and revisions. Run with a built profile:

    python3 tests/site.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import copy
import json
import math
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward
from campus_example import campus

CAMPUS = campus()
assert CAMPUS == json.loads((root / 'examples/campus.json').read_text()), 'Regenerate examples/campus.json'


def ceil_div(cm, speed):
    return math.ceil(cm / speed - 1e-9)


class Oracle:
    """Independent re-implementation of the routing formulas for cross-checking."""

    def __init__(self, plan, links, summary, trolley):
        p = plan['site']['profiles']
        self.speed = p['trolleyCmS'] if trolley else p['walkCmS']
        self.items = {o['code']: o for o in plan['items']}
        self.place = {b['id']: b['site'] for b in plan['buildings'] if 'site' in b}
        lengths = {c['id']: c['lengthCm'] for c in summary.get('connections', [])}
        self.graph = {}

        def centre(code):
            o = self.items[code]
            return o['x'] + o['w'] / 2, o['y'] + o['d'] / 2

        for e in links:
            a, b = e['from'], e['to']
            if 'door' in e:
                (ax, ay), (bx, by), (dx, dy) = centre(a), centre(b), centre(e['door'])
                t = ceil_div(math.dist((ax, ay), (dx, dy)) + math.dist((dx, dy), (bx, by)), self.speed)
            elif e.get('kind') == 'lift':
                levels = abs(self.items[a].get('level', 1) - self.items[b].get('level', 1))
                t = p['liftWaitS'] + p['liftSPerLevel'] * levels
            elif e.get('kind') == 'stairs':
                if trolley:
                    continue
                t = 20 * abs(self.items[a].get('level', 1) - self.items[b].get('level', 1))
            elif e.get('kind') == 'passage':
                t = ceil_div(lengths[e['passageId']], self.speed) if e['passageId'] in lengths else 0
            else:
                continue
            self.graph.setdefault(a, []).append((b, t))
            self.graph.setdefault(b, []).append((a, t))

    def route(self, a, b):
        best, todo = {a: 0}, [a]
        while todo:
            todo.sort(key=lambda n: best[n])
            node = todo.pop(0)
            for nxt, t in self.graph.get(node, []):
                if nxt not in best or best[node] + t < best[nxt]:
                    best[nxt] = best[node] + t
                    todo.append(nxt)
        return best.get(b)


def site_point(plan, building, x, y):
    at = next(b['site'] for b in plan['buildings'] if b['id'] == building)
    for _ in range(at.get('angle', 0)):
        x, y = -y, x
    return x + at['x'], y + at['y']


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(profile, Path(scratch))

        def call(action, **kw):
            return service(dict(action=action, role=kw.pop('role', 'tester'), **kw))

        def check(plan):
            return call('validate', plan=plan)

        def messages(plan, ident=None):
            return [e['message'] for e in check(plan)['issues'] if ident is None or e['id'] == ident]

        # 1. The synthetic campus is valid as a whole.
        result = check(CAMPUS)
        assert not result['issues'], json.dumps(result['issues'], ensure_ascii=False, indent=1)
        summary = result['site']
        assert {b['id'] for b in summary['buildings'] if b['placed']} == {'main', 'B2'}
        b2 = next(b for b in summary['buildings'] if b['id'] == 'B2')
        assert b2['footprint'] == dict(x=2600, y=0, w=2400, d=2650), b2
        assert b2['heightCm'] == 3 * 360
        assert [c['id'] for c in summary['connections']] == ['PATH', 'SKY']
        sky = next(c for c in summary['connections'] if c['id'] == 'SKY')
        assert sky['lengthCm'] == round(math.dist((270, 620), site_point(CAMPUS, 'B2', 1200, 1200))), sky
        path = next(c for c in summary['connections'] if c['id'] == 'PATH')
        assert path['lengthCm'] == round(math.dist((270, 790), site_point(CAMPUS, 'B2', 1110, 2400))), path
        assert {h['id'] for h in summary['helipads']} == {'HP-G', 'HP-R'}
        roof = next(h for h in summary['helipads'] if h['id'] == 'HP-R')
        assert (roof['x'], roof['y'], roof['elevationCm']) == (*site_point(CAMPUS, 'B2', 1200, 1200), 1080), roof
        lots = {p['id']: p for p in summary['parking']}
        assert lots['P-STAFF']['capacity'] == 13 and lots['P-AMB']['capacity'] == 2, lots
        assert len(summary['roads']) == 2 and all(r['drivable'] and r['forward'] and r['backward'] for r in summary['roads'])
        drop = summary['dropoffs'][0]
        assert drop['driveInS'] > 0 and drop['driveOutS'] > 0 and drop['walkCm'] <= 2000, drop
        print('Campus valid: 2 buildings, 2 typed connections, 2 helipads, 2 roads, 1 drop-off, 2 parking lots')

        # 2. Every placement rule explains itself and points at the element.
        def broken(change):
            plan = copy.deepcopy(CAMPUS)
            change(plan)
            return plan

        def building(plan, bid):
            return next(b for b in plan['buildings'] if b['id'] == bid)

        def site_list(plan, key, ident):
            return next(o for o in plan['site'][key] if o['id'] == ident)

        cases = [
            ('B2', 'Корпуса пересекаются', lambda p: building(p, 'B2')['site'].update(x=2000)),
            ('HP-R', 'Несущая способность кровли 4 т меньше', lambda p: building(p, 'B2').update(roofLoadT=4)),
            ('HP-R', 'Укажите несущую способность', lambda p: building(p, 'B2').pop('roofLoadT')),
            ('HP-R', 'Нужен лифт на верхнем этаже', lambda p: site_list(p, 'helipads', 'HP-R').update(room='LB2')),
            ('HP-R', 'не помещается на кровле', lambda p: site_list(p, 'helipads', 'HP-R').update(sizeCm=2400)),
            ('HP-G', 'задевает корпус', lambda p: site_list(p, 'helipads', 'HP-G').update(x=1500, y=1000)),
            ('HP-G', 'помещение приёма', lambda p: site_list(p, 'helipads', 'HP-G').update(room='R204')),
            ('PATH', 'Надземный переход', lambda p: site_list(p, 'connections', 'PATH').update(kind='skybridge')),
            ('SKY', 'Галерея соединяет', lambda p: site_list(p, 'connections', 'SKY').update(kind='corridor')),
            ('SKY', 'Тоннель', lambda p: site_list(p, 'connections', 'SKY').update(kind='tunnel')),
            ('PATH', 'Разместите оба корпуса', lambda p: building(p, 'B2').pop('site')),
            ('P-STAFF', 'Вместимость 13 мест меньше заданных 40', lambda p: site_list(p, 'parking', 'P-STAFF').update(spaces=40)),
            ('P-STAFF', 'пересекает корпус', lambda p: site_list(p, 'parking', 'P-STAFF').update(x=100, y=100)),
            ('P-STAFF', 'Нет въезда от ворот к парковке', lambda p: p['site'].update(gates=[])),
            ('P-STAFF', 'Доступных мест меньше минимума проекта 20', lambda p: p['site']['profiles'].update(
                parking=dict(minAccessiblePct=20))),
            ('AMB-1', 'Высадка далеко от входа', lambda p: site_list(p, 'dropoffs', 'AMB-1').update(at=900)),
            ('AMB-1', 'Нет въезда от ворот к высадке', lambda p: p['site'].update(gates=[])),
            ('AMB-1', 'помещение приёма', lambda p: site_list(p, 'dropoffs', 'AMB-1').update(room='W301')),
            ('road:2', 'Полоса уже профиля машины', lambda p: p['site']['profiles']['vehicle'].update(widthCm=400)),
            ('GATE-W', 'Ворота должны стоять на узле', lambda p: p['site']['gates'][0].update(node=99)),
        ]
        missed = []
        for ident, text, change in cases:
            found = messages(broken(change), ident)
            if not any(text in m for m in found):
                missed.append((ident, text, found))
        # Report every unexplained case at once, not only the first.
        for m in missed:
            print('MISSED', json.dumps(m, ensure_ascii=False))
        assert not missed, len(missed)
        # A road through a building and a hairpin tighter than the vehicle profile.
        through = broken(lambda p: (p['site']['roads']['network']['nodes'].append(dict(id=4, x=5, z=3)),
                                    p['site']['roads']['network']['edges'].append(dict(id=3, a=3, b=4, type='street_2'))))
        assert any('пересекает корпус' in m for m in messages(through, 'road:3')), messages(through)
        hairpin = broken(lambda p: (p['site']['roads']['network']['nodes'].append(dict(id=4, x=-16, z=40)),
                                    p['site']['roads']['network']['edges'].append(
                                        dict(id=3, a=3, b=4, type='one_way_1', c1=[-10, 44], c2=[-16, 44]))))
        assert any('Радиус поворота' in m for m in messages(hairpin, 'road:3')), messages(hairpin)
        # A tall building inside the approach and departure sector of the ground pad.
        def tall(p):
            for o in [o for o in p['items'] if o.get('building') == 'B2']:
                new = dict(o, id=o['id'] + '-T', code=o['code'] + '-T', building='B3')
                new.pop('passageId', None)
                p['items'].append(new)
            p['buildings'].append(dict(id='B3', name='Склад', site=dict(x=300, y=8500, angle=0)))
            p['levels'] += [dict(building='B3', level=2), dict(building='B3', level=3)]
        assert any('выше профиля захода' in m for m in messages(broken(tall), 'HP-G')), messages(broken(tall))
        # Project parameters change the verdict, not the code: a gentler slope accepts it.
        gentle = broken(tall)
        gentle['site']['profiles']['helipad']['approachLengthCm'] = 1000
        assert not any('выше профиля захода' in m for m in messages(gentle, 'HP-G'))
        try:
            check(broken(lambda p: site_list(p, 'helipads', 'HP-G').update(approachDeg=10)))
        except ValueError as e:
            assert '15 degree' in str(e)
        else:
            raise AssertionError('Approach heading must use 15 degree steps')
        print(f'Placement rules: {len(cases) + 3} explained conflicts, configurable approach profile')

        # 3. Legacy plans: no site summary and unchanged validation.
        ward = json.loads((root / 'examples/ward.json').read_text())
        legacy = check(ward)
        assert 'site' not in legacy and not legacy['issues'], legacy

        # 4. Cross-building routing matches the independent oracle.
        links = result['links']
        for mode in ('walk', 'trolley'):
            oracle = Oracle(CAMPUS, links, summary, mode == 'trolley')
            for a, b in [('R204', 'H3-B'), ('W301', 'H1-B'), ('LB3', 'C1'), ('C1', 'H2-B')]:
                r = call('site_route', plan=CAMPUS, **{'from': a, 'to': b}, mode=mode)
                assert r['reachable'] and r['seconds'] == oracle.route(a, b), (mode, a, b, r, oracle.route(a, b))
                assert sum(s['seconds'] for s in r['steps']) == r['seconds']
        r = call('site_route', plan=CAMPUS, **{'from': 'W301', 'to': 'H2-B'}, mode='walk')
        assert any(s['kind'] == 'skybridge' for s in r['steps']), r
        closed = copy.deepcopy(CAMPUS)
        closed['site']['connections'] = [c for c in closed['site']['connections'] if c['id'] != 'SKY']
        for o in closed['items']:
            if o.get('passageId') == 'SKY':
                o.pop('passageId')
        detour = call('site_route', plan=closed, **{'from': 'W301', 'to': 'H2-B'}, mode='walk')
        assert detour['reachable'] and detour['seconds'] > r['seconds'], (detour, r)
        assert any(s['kind'] == 'path' for s in detour['steps'])
        print(f"Cross-building route W301→H2-B: {r['seconds']} s by skybridge, {detour['seconds']} s by the ground path")

        # 5. Arrivals: helicopter on the roof and ambulance at the drop-off.
        p = CAMPUS['site']['profiles']
        oracle = Oracle(CAMPUS, links, summary, True)
        heli = call('site_arrival', plan=CAMPUS, source='helipad', code='HP-R', to='C1')
        lb3 = next(o for o in CAMPUS['items'] if o['code'] == 'LB3')
        transfer = ceil_div(math.dist((1200, 1200), (lb3['x'] + lb3['w'] / 2, lb3['y'] + lb3['d'] / 2)), p['trolleyCmS'])
        expected = p['helipad']['handoverS'] + transfer + oracle.route('LB3', 'C1')
        assert heli['seconds'] == expected and [s['step'] for s in heli['steps']] == ['landing', 'handover', 'transfer', 'route'], (heli, expected)
        ground = call('site_arrival', plan=CAMPUS, source='helipad', code='HP-G', to='R204')
        gt = ceil_div(math.dist((1500, 6000), (270, 790)), p['trolleyCmS'])
        assert ground['seconds'] == p['helipad']['handoverS'] + gt + oracle.route('C1', 'R204'), ground
        amb = call('site_arrival', plan=CAMPUS, source='ambulance', code='AMB-1', to='R204')
        roads = {r['id']: r['lengthCm'] for r in summary['roads']}
        drive = ceil_div(roads[1] + roads[2] * 100 / 1000, p['vehicle']['speedCmS'])
        walk = ceil_div(drop['walkCm'], p['trolleyCmS'])
        assert amb['steps'][0]['seconds'] == drive, (amb, drive)
        # walkCm in the summary is rounded; the native transfer uses the exact distance.
        assert abs(amb['seconds'] - (drive + p['vehicle']['handoverS'] + walk + oracle.route('C1', 'R204'))) <= 1, amb
        print(f"Arrivals: roof helicopter→C1 {heli['seconds']} s, ground helicopter→R204 {ground['seconds']} s, "
              f"ambulance→R204 {amb['seconds']} s")

        # 6. Persistence, revisions and parking occupancy on the saved draft.
        saved = call('save', plan=CAMPUS, revision=0)['draft']
        assert saved['plan'] == CAMPUS
        assert Ward(profile, Path(scratch))(dict(action='read', role='observer'))['draft']['plan'] == CAMPUS
        moved = copy.deepcopy(CAMPUS)
        next(b for b in moved['buildings'] if b['id'] == 'B2')['site'].update(x=6000, angle=2)
        moved['site']['parking'][0]['spaces'] = 10
        assert call('save', plan=moved, revision=1)['draft']['revision'] == 2
        old = call('layout_get', targetRevision=1)['record']['plan']
        assert old == CAMPUS and call('layout_get', targetRevision=2)['record']['plan'] == moved
        restored = call('layout_restore', revision=2, targetRevision=1)['draft']
        assert restored['revision'] == 3 and restored['plan'] == CAMPUS
        assert call('layout_publish', revision=3, publishedRevision=0)['publishedRevision'] == 3
        assert call('site_route', **{'from': 'R204', 'to': 'H3-B'})['reachable'], 'route on the saved draft'
        park = call('parking_read', role='observer')
        assert park['parkingRevision'] == 0 and {l['id']: l['capacity'] for l in park['lots']} == {'P-STAFF': 13, 'P-AMB': 2}
        first = call('parking_set', role='coordinator', id='P-STAFF', parked=9, parkingRevision=0, commandId='park-1')
        assert first['parkingRevision'] == 1 and first['byKind']['staff'] == dict(parked=9, capacity=13), first
        again = call('parking_set', role='coordinator', id='P-STAFF', parked=9, parkingRevision=0, commandId='park-1')
        assert again['parkingRevision'] == 1, 'duplicate command is idempotent'
        for args, why in [(dict(id='P-STAFF', parked=14, parkingRevision=1, commandId='p2'), 'More cars'),
                          (dict(id='P-STAFF', parked=5, parkingRevision=0, commandId='p3'), 'Parking changed'),
                          (dict(id='P-STAFF', parked=4, parkingRevision=1, commandId='park-1'), 'Command ID conflict'),
                          (dict(id='P-NONE', parked=1, parkingRevision=1, commandId='p4'), 'Unknown parking')]:
            try:
                call('parking_set', role='coordinator', **args)
            except ValueError as e:
                assert why in str(e), (why, e)
            else:
                raise AssertionError(why)
        try:
            call('parking_set', role='observer', id='P-AMB', parked=1, parkingRevision=1, commandId='p5')
        except ValueError as e:
            assert 'Read-only' in str(e)
        else:
            raise AssertionError('Observer cannot change parking')
        assert Ward(profile, Path(scratch))(dict(action='parking_read', role='observer'))['lots'][0]['parked'] == 9

        # 7. The whole campus starts a shift: every building is in one zone graph.
        state = call('start', plan=CAMPUS, revision=3)['state']
        passages = {e['passageId'] for e in state['links'] if e.get('kind') == 'passage'}
        assert passages == {'PATH', 'SKY'}, state['links']
        # A move only crosses one link, so walk the zone graph hop by hop from the badge to the B2 lift hall.
        graph = {}
        for e in state['links']:
            graph.setdefault(e['from'], set()).add(e['to'])
            graph.setdefault(e['to'], set()).add(e['from'])
        start, prev, todo = state['devices']['Badge']['truth'], {}, []
        todo.append(start)
        prev[start] = None
        while todo:
            z = todo.pop(0)
            for nxt in sorted(graph.get(z, ())):
                if nxt not in prev:
                    prev[nxt] = z
                    todo.append(nxt)
        assert 'H3-B' in prev, ('B2 unreachable from', start)
        hops, z = [], 'H3-B'
        while z != start:
            hops.append(z)
            z = prev[z]
        crossed = set()
        for i, z in enumerate(reversed(hops)):
            before = state['devices']['Badge']['truth']
            crossed |= {e.get('passageId') for e in state['links']
                        if {e['from'], e['to']} == {before, z} and e.get('kind') == 'passage'}
            state = call('move', run=1, id='Badge', zone=z, commandId=f'campus-hop-{i}')['state']
        assert state['devices']['Badge']['truth'] == 'H3-B'
        assert crossed & {'PATH', 'SKY'}, 'The walk must cross a campus connection'
        print('Persistence: save, reopen, 3 revisions, restore, publish; parking 9/13 idempotent; shift across buildings')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
