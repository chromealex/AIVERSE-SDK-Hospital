"""Forward gateway and app uploads to the Hospital SDK device registry (DeviceLink inside the plugin).

The bridge only moves bytes: it receives an HTTP POST (or an MQTT message) and calls `device_ingest` with the
named envelope profile, the receiver and the arrival time. Decoding, matching, rooms and alerts happen in the
plugin, so there is one implementation for Studio, MCP and the bridge.

    python3 tools/device_bridge.py "$AIVERSE_STUDIO_PLUGIN_HOME" "$PROJECT" --profiles "$AIVERSE/libraries/devices/profiles"
    # gateway HTTP URL: http://<host>:8787/ingest/<token>/<envelope>?receiver=<gateway-id>
    python3 tools/device_bridge.py ... --replay capture.jsonl     # {"envelope", "receiver", "timeMs", "body"} per line
    python3 tools/device_bridge.py ... --mqtt broker:1883 --topic 'gw/+/status' --envelope minew-gateway-json

Listens on 127.0.0.1 by default. Binding another address requires --token; the token is part of the URL path
because many gateways cannot send headers. Synthetic or bench data only until a pilot is approved (H09).
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
import threading
import time
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import Ward

MAX_BODY = 256 * 1024


class Bridge:
    def __init__(self, profile, project, role='coordinator'):
        self.ward = Ward(profile, project)
        self.role = role
        self.lock = threading.Lock()  # the plugin call is synchronous; keep uploads in arrival order

    def call(self, **args):
        with self.lock:
            return self.ward(dict(role=self.role, **args))

    def install_profiles(self, folder):
        profiles = [json.loads(p.read_text()) for p in sorted(Path(folder).glob('*.json'))]
        current = self.call(action='device_list')
        existing = {p['id'] for p in current['profiles']}
        if existing == {p['id'] for p in profiles}:
            return 0
        self.call(action='device_profiles_set', profiles=profiles, devicesRevision=current['devicesRevision'])
        return len(profiles)

    def ingest(self, envelope, receiver, body, time_ms=None):
        return self.call(action='device_ingest', envelope=envelope, receiver=receiver or 'bridge', body=body,
                         timeMs=int(time.time() * 1000) if time_ms is None else int(time_ms))


def make_handler(bridge, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, payload):
            data = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            url = urlparse(self.path)
            parts = [p for p in url.path.split('/') if p]
            if len(parts) != 3 or parts[0] != 'ingest' or not secrets.compare_digest(parts[1], token):
                return self.reply(404, {'error': 'not found'})
            length = int(self.headers.get('Content-Length') or 0)
            if length <= 0 or length > MAX_BODY:
                return self.reply(413, {'error': 'body size'})
            try:
                body = json.loads(self.rfile.read(length))
            except ValueError:
                return self.reply(400, {'error': 'JSON body expected'})
            receiver = parse_qs(url.query).get('receiver', [self.client_address[0]])[0]
            try:
                result = bridge.ingest(parts[2], receiver, body)
            except ValueError as e:
                return self.reply(422, {'error': str(e)})
            self.reply(200, {k: result[k] for k in ('readings', 'matched', 'discovered', 'rejected', 'zoneChanges', 'alerts')})
    return Handler


def serve(bridge, host, port, token):
    server = ThreadingHTTPServer((host, port), make_handler(bridge, token))
    return server


def replay(bridge, capture):
    total = dict(readings=0, matched=0, discovered=0, rejected=0, zoneChanges=0, alerts=0)
    for line in Path(capture).read_text().splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        r = bridge.ingest(item['envelope'], item.get('receiver'), item['body'], item.get('timeMs'))
        for k in ('readings', 'matched', 'discovered', 'rejected'):
            total[k] += r[k]
        total['zoneChanges'] += len(r['zoneChanges'])
        total['alerts'] += len(r['alerts'])
    return total


def mqtt(bridge, address, topic, envelope):
    try:
        import paho.mqtt.client as mqttc
    except ImportError:
        sys.exit('MQTT needs the paho-mqtt package; HTTP and replay work without it')
    host, _, port = address.partition(':')

    def on_message(_client, _data, msg):
        receiver = msg.topic.split('/')[1] if msg.topic.count('/') >= 2 else msg.topic
        try:
            bridge.ingest(envelope, receiver, json.loads(msg.payload))
        except ValueError as e:
            print('rejected:', e, file=sys.stderr)
    client = mqttc.Client()
    client.on_message = on_message
    client.connect(host, int(port or 1883))
    client.subscribe(topic)
    client.loop_forever()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('profile', type=Path, help='Plugin profile folder (AIVERSE_STUDIO_PLUGIN_HOME)')
    ap.add_argument('project', type=Path)
    ap.add_argument('--profiles', type=Path, help='Install DeviceLink profiles from this folder first')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=8787)
    ap.add_argument('--token', default='local')
    ap.add_argument('--replay', type=Path)
    ap.add_argument('--mqtt')
    ap.add_argument('--topic', default='#')
    ap.add_argument('--envelope', default='generic-json')
    a = ap.parse_args()
    if a.host not in ('127.0.0.1', 'localhost', '::1') and a.token == 'local':
        ap.error('Binding a network address needs --token')
    bridge = Bridge(a.profile.resolve(), a.project.resolve())
    if a.profiles:
        print('profiles installed:', bridge.install_profiles(a.profiles))
    if a.replay:
        print(json.dumps(replay(bridge, a.replay)))
    elif a.mqtt:
        mqtt(bridge, a.mqtt, a.topic, a.envelope)
    else:
        server = serve(bridge, a.host, a.port, a.token)
        print(f'listening on {a.host}:{server.server_address[1]}  POST /ingest/<token>/<envelope>?receiver=<id>')
        server.serve_forever()


if __name__ == '__main__':
    main()
