"""Stable identifiers for editable native map entities, independent of display codes."""
import hashlib
import json

def entity_id(plan_id,part):
    payload=json.dumps([plan_id,part],ensure_ascii=False,separators=(',',':')).encode('utf-8')
    return 'hospital-'+hashlib.sha256(payload).hexdigest()[:32]
