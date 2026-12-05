"""H07 acceptance (C11, microphone failure, repeated write-off) on synthetic data: one replenishment request however
many write-offs follow, a repeated write-off changes nothing, a guest path that never crosses a patient ward or a
restricted room, an anonymized queue board, and voice actions where cancel or a missing microphone keep the state.

    python3 tests/stock.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward


def room(code, use, x, y, w, d):
    return dict(id=code, code=code, kind='room', use=use, name=code, x=x, y=y, w=w, d=d, angle=0)


def door(code, x, y, w):
    return dict(id=code, code=code, kind='door', name=code, x=x, y=y, w=w, d=0, angle=0)


# ENTRY above; WARD (patient ward) and CORR (corridor) side by side; CAFE below. Through the ward is shorter.
GUEST = dict(schema=1, seed=1, items=[room('ENTRY', 'hall', 0, 0, 600, 300), room('WARD', 'ward', 0, 300, 300, 300),
                                       room('CORR', 'hall', 300, 300, 300, 300), room('CAFE', 'other', 0, 600, 600, 300),
                                       door('D-EW', 100, 300, 100), door('D-WC', 100, 600, 100),
                                       door('D-EC', 450, 300, 100), door('D-CC', 450, 600, 100)])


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
            if action not in ('stock_read', 'queue_board', 'guest_route', 'flow_route', 'flow_read', 'registry_import'):
                kw.setdefault('commandId', f'c{next(ids)}')
            return service(dict(action=action, **kw))

        reg = call('registry_import', importId='hr', staff=[dict(externalId='HR-1', surname='Brook', givenName='Ada', departmentId='D1', role='nurse')])
        nurse = reg['staff'][0]['id']

        # C11 stock: one replenishment request; a repeated write-off is a no-op.
        call('stock_set', sku='GLV-M', name='Gloves M', unit='box', qty=10, min=4)
        call('stock_use', role='nurse', staffId=nurse, sku='GLV-M', qty=5, commandId='use-1')
        again = call('stock_use', role='nurse', staffId=nurse, sku='GLV-M', qty=5, commandId='use-1')
        assert again['duplicate'] and next(i for i in call('stock_read')['items'])['qty'] == 5
        expect('Command ID conflict', call, 'stock_use', sku='GLV-M', qty=4, commandId='use-1')
        call('stock_use', sku='GLV-M', qty=2)   # 3 < 4: request opens
        call('stock_use', sku='GLV-M', qty=1)   # still below: no second request
        call('stock_use', sku='GLV-M', qty=1)
        reqs = call('stock_read')['requests']
        assert len(reqs) == 1 and reqs[0]['status'] == 'open' and reqs[0]['qty'] == 5, reqs  # min x 2 - stock when opened
        expect('Not enough', call, 'stock_use', sku='GLV-M', qty=5)
        call('stock_receive', requestId=reqs[0]['id'], qty=10)
        assert call('stock_read')['items'][0]['qty'] == 11
        expect('No open request', call, 'stock_receive', requestId=reqs[0]['id'], qty=10)
        call('stock_use', sku='GLV-M', qty=8)   # 3 < 4 again: a new request after the first was received
        assert len([r for r in call('stock_read')['requests'] if r['status'] == 'open']) == 1
        print('C11 stock: one open replenishment request, repeated write-off ignored, new request only after receipt')

        # C11 guest path: shortest is through the patient ward; the guest route goes by the corridor.
        short = call('flow_route', plan=GUEST, **{'from': 'ENTRY', 'to': 'CAFE'}, mode='walk')
        assert short['reachable'] and 'D-EW' in [s['via'] for s in short['steps']], short
        guest = call('guest_route', plan=GUEST, **{'from': 'ENTRY', 'to': 'CAFE'})
        assert guest['reachable'] and [s['via'] for s in guest['steps']] == ['D-EC', 'D-CC'] and guest['flow'] == 'visitor', guest
        assert guest['seconds'] > short['seconds']
        visit = call('guest_route', plan=GUEST, **{'from': 'ENTRY', 'to': 'WARD'})  # visiting the ward itself is allowed
        assert visit['reachable'] and visit['steps'][-1]['to'] == 'WARD'
        call('flow_guest_restrict', rooms=['CORR'])
        assert not call('guest_route', plan=GUEST, **{'from': 'ENTRY', 'to': 'CAFE'})['reachable']
        call('flow_guest_restrict', rooms=[])
        call('flow_rule_set', connector='D-EC', flows=['staff'])
        assert not call('guest_route', plan=GUEST, **{'from': 'ENTRY', 'to': 'CAFE'})['reachable']
        print('C11 guest path: never through a patient ward or restricted room; staff-only doors respected')

        # C11 queue: the public board shows ticket codes only.
        t1 = call('queue_join', point='Lab')['ticket']
        t2 = call('queue_join', point='Lab')['ticket']
        assert (t1, t2) == ('L101', 'L102')
        assert call('queue_call', role='nurse', staffId=nurse, point='Lab', desk='2')['ticket'] == t1
        board = call('queue_board', role='observer')
        assert board == dict(points=[dict(point='Lab', calling='L101', desk='2', waiting=1)])
        expect('Read-only role', call, 'queue_join', role='observer', point='Lab')
        print('C11 queue: anonymized board with ticket codes')

        # Voice: cancel and a missing microphone keep the state; confirm writes off once.
        qty = lambda: call('stock_read')['items'][0]['qty']
        before = qty()
        expect('Microphone unavailable', call, 'voice_propose', role='nurse', staffId=nurse, intent='stock_use', sku='GLV-M', qty=1, micAvailable=False)
        p = call('voice_propose', role='nurse', staffId=nurse, intent='stock_use', sku='GLV-M', qty=1)['proposal']
        assert qty() == before
        call('voice_cancel', role='nurse', staffId=nurse, voiceId=p['id'])
        assert qty() == before
        expect('already cancelled', call, 'voice_confirm', role='nurse', staffId=nurse, voiceId=p['id'])
        p2 = call('voice_propose', role='nurse', staffId=nurse, intent='stock_use', sku='GLV-M', qty=2)['proposal']
        call('voice_confirm', role='nurse', staffId=nurse, voiceId=p2['id'], commandId='vc-1')
        call('voice_confirm', role='nurse', staffId=nurse, voiceId=p2['id'], commandId='vc-1')  # repeated delivery
        assert qty() == before - 2
        expect('already confirmed', call, 'voice_confirm', role='nurse', staffId=nurse, voiceId=p2['id'])
        print('Voice: cancel and microphone failure keep the state; a confirmed write-off happens once')
        assert Ward(profile, Path(scratch))(dict(action='stock_read', role='tester')) == call('stock_read', role='tester')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
