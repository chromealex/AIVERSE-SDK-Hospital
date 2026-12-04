"""Verify independent location and stream clocks against the native plugin."""
import json
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from headless import Ward

profile = Path(sys.argv[1]).resolve()
plan = json.loads((root / 'examples/ward.json').read_text())
with tempfile.TemporaryDirectory() as tmp:
    service = Ward(profile, Path(tmp))
    state = service(dict(action='start', plan=plan, revision=0, role='tester'))['state']

    def emit(device, kind, value, time='00:00'):
        event = dict(schema=1, source='demo', siteId='demo', entity='device', id=device,
                     eventId=device + '-' + kind, type=kind, version=1, value=value,
                     occurredAt=f'2026-01-01T00:{time}Z')
        return service(dict(action='event', role='tester', run=1, event=event))['state']

    for key, device in state['devices'].items():
        if device['kind'] == 'Hub':
            emit(key, 'device.health', dict(online=False, battery=80))

    last = 0
    for second, status, stream in [
        (5, 'confirmed', 'ok'), (6, 'aging', 'ok'), (14, 'aging', 'ok'),
        (15, 'aging', 'late'), (19, 'aging', 'late'), (20, 'unknown', 'late'),
        (59, 'unknown', 'late'), (60, 'unknown', 'lost'),
    ]:
        service(dict(action='step', role='tester', run=1, commandId=str(second), seconds=second-last))
        last = second
        view = service(dict(action='read', role='coordinator'))['state']
        badge = view['devices']['Badge']
        assert view['tick'] == second and badge['last'] == 0
        assert (badge['status'], badge['stream']) == (status, stream), (second, badge)
        assert ('current' in badge) == (second < 20)
        assert 'truth' not in badge and badge['zone'] == 'C1'

    emit('Band', 'device.button', dict(pressId='offline-call'), '01:00')
    state = emit('Badge', 'device.receipt', dict(taskId='T1'), '01:00')
    badge = state['devices']['Badge']
    assert badge['stream'] == 'ok' and badge['status'] == 'unknown' and 'current' not in badge
    assert state['tasks']['T1']['stage'] == 'delivered'
    assert service(dict(action='replay', role='tester', run=1))['state'] == state
    print('Location 5/6/19/20, stream 14/15/59/60, independent receipt and replay passed')
