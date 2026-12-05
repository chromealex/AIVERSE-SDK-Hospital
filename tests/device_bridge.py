"""Bridge smoke: profiles from the engine folder, HTTP POST with a URL token, replay of a capture file.

    ENGINE="$AIVERSE" python3 tests/device_bridge.py "$AIVERSE_STUDIO_PLUGIN_HOME"
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import urllib.error
import urllib.request

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from device_bridge import Bridge, serve, replay

ENGINE = Path(os.environ.get('ENGINE', root.parent / 'AIVERSE')).resolve()
PLAN = json.loads((root / 'examples/hospital100.json').read_text())
IBEACON = '0201061aff4c000215f7826da64fa24e988024bc5b71e0893e00010102c5'


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def main(profile):
    with tempfile.TemporaryDirectory() as scratch:
        bridge = Bridge(profile, Path(scratch))
        bridge.call(action='save', plan=PLAN, revision=0)
        assert bridge.install_profiles(ENGINE / 'libraries/devices/profiles') >= 5
        assert bridge.install_profiles(ENGINE / 'libraries/devices/profiles') == 0  # unchanged set is not rewritten
        rev = bridge.call(action='device_list')['devicesRevision']
        bridge.call(action='device_add', devicesRevision=rev, identity='gw-1', kind='receiver', room='R001')
        server = serve(bridge, '127.0.0.1', 0, 'secret-token')
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_address[1]}'
        try:
            body = [dict(mac='AA:00:00:00:00:01', rssi=-58, rawData=IBEACON, timestamp=1000)]
            code, r = post(f'{base}/ingest/secret-token/generic-json?receiver=gw-1', body)
            assert code == 200 and r['discovered'] == 1, (code, r)
            assert post(f'{base}/ingest/wrong/generic-json', body)[0] == 404
            code, r = post(f'{base}/ingest/secret-token/no-such-envelope', body)
            assert code == 422 and 'unknown envelope' in r['error'], r
            found = bridge.call(action='device_list')['discovered']
            assert found[0]['receiver'] == 'gw-1' and found[0]['identity'].startswith('ibeacon:')
        finally:
            server.shutdown()
        # Replay a capture: register the badge, then two uploads produce one room entry.
        rev = bridge.call(action='device_list')['devicesRevision']
        bridge.call(action='device_add', devicesRevision=rev, identity=found[0]['identity'], kind='badge')
        capture = Path(scratch) / 'capture.jsonl'
        capture.write_text('\n'.join(json.dumps(dict(envelope='generic-json', receiver='gw-1', timeMs=t, body=body))
                                     for t in (2000, 2500)) + '\n')
        total = replay(bridge, capture)
        assert total['matched'] == 2 and total['zoneChanges'] == 1, total
        print('Device bridge: profile install, HTTP with URL token, 404/422 refusals, capture replay')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
