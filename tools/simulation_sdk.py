"""Resolve the pinned AIVERSE Simulation SDK headers (scenario format schema 1).

The headers are never copied into this repository. With a checkout given by
--simulation-sdk or AIVERSE_SIMULATION_SDK they are used in place after a
SHA-256 check; otherwise the pinned files are downloaded into the build
directory and verified. Usage as a script prints the include directory.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'simulation-sdk.lock.json'


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def headers():
    """(relative path, expected sha256) pairs from the lock file."""
    lock = json.loads(LOCK.read_text())
    return [(h['path'], h['sha256']) for h in lock['headers']]


def resolve(cache_dir, checkout=None):
    """Return the include directory holding the verified pinned headers."""
    lock = json.loads(LOCK.read_text())
    checkout = checkout or os.environ.get('AIVERSE_SIMULATION_SDK')
    if checkout:
        base = Path(checkout).resolve()
        for rel, sha in headers():
            if not (base / rel).is_file() or _sha(base / rel) != sha:
                raise SystemExit(f'Simulation SDK checkout does not match simulation-sdk.lock.json: {rel}')
        return base / 'include'
    base = Path(cache_dir).resolve() / '_simulation-sdk' / lock['revision']
    raw = lock['repository'].replace('https://github.com/', 'https://raw.githubusercontent.com/')
    for rel, sha in headers():
        target = base / rel
        if target.is_file() and _sha(target) == sha:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"{raw}/{lock['revision']}/{rel}", timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != sha:
            raise SystemExit(f'Checksum mismatch for {rel}; set AIVERSE_SIMULATION_SDK to a checkout')
        target.write_bytes(data)
    return base / 'include'


if __name__ == '__main__':
    print(resolve(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build'))
