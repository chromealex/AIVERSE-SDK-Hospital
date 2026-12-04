"""Run alongside the Studio reconnect exercise on a fresh disposable fixture."""
import sqlite3
import sys
import time
from pathlib import Path


def wait_for(marker, timeout):
    deadline = time.monotonic() + timeout
    while not marker.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(marker.name)
        time.sleep(.04)


def exercise(project, frames):
    db = project / '.hospital-demo' / 'foundation.sqlite'
    if db.exists() or any(frames.glob('lock-*.json')):
        raise ValueError('Use a fresh disposable project and empty capture directory')
    wait_for(frames / 'lock-start.json', 70)
    with sqlite3.connect(db.resolve().as_uri() + '?mode=rw', uri=True) as con:
        con.execute('BEGIN EXCLUSIVE')
        try:
            before = con.execute('SELECT id,seq,state FROM runs').fetchall()
            wait_for(frames / 'lock-offline.png', 25)
        finally:
            con.rollback()
        wait_for(frames / 'lock-recovered.json', 35)
        after = con.execute('SELECT id,seq,state FROM runs').fetchall()
        assert len(before) == len(after) == 1
        assert before[0][0] == after[0][0] and before[0][1] + 1 == after[0][1]
        print('One shift, one explicit step after recovery', before[0][1], after[0][1])


if __name__ == '__main__':
    exercise(*map(Path, sys.argv[1:]))
