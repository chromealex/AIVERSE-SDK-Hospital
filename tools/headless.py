"""Run one JSON command per line against an installed, verified demo package."""
import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import sys

Reply = ct.CFUNCTYPE(None, ct.c_void_p, ct.c_int, ct.c_char_p)
Request = ct.CFUNCTYPE(None, ct.c_char_p, ct.c_char_p, ct.c_char_p, ct.c_void_p, Reply)


def load(root, name, file, abi, symbol):
    directory = root / name
    if not root.is_absolute() or directory.is_symlink():
        raise ValueError("Use an absolute, trusted package profile")
    info = json.loads((directory / 'plugin.json').read_text())
    if info['id'] != name or info['abi'] != abi:
        raise ValueError("Incompatible package")
    if name == 'medical-sdk' and tuple(map(int,info['version'].split('.'))) < (1,5,3):
        raise ValueError("Medical SDK 1.5.3 or newer required")
    for f in [file,'panel.js','panel.css']:
        p = directory / f
        if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest() != info['files'][f]:
            raise ValueError("Package integrity check failed")
    lib = ct.CDLL(str(directory / file))
    return lib, Request((symbol,lib))


class Ward:
    def __init__(self, root, project):
        self.base, self.medical = load(root,'medical-sdk','medical.module','aiverse-medical-1','aiverseMedicalV1')
        self.plugin, self.request = load(root,'hospital-sdk','plugin.module','aiverse-studio-1','aiverseStudioV1')
        self.plugin.aiverseBindV1.argtypes = [Request]
        self.plugin.aiverseBindV1.restype = None
        self.plugin.aiverseBindV1(self.medical)
        self.project = str(project.resolve()).encode()

    def __call__(self, args):
        out=[]
        reply=Reply(lambda ctx,error,value:out.append((error,value.decode())))
        self.request(b'hospital_foundation',self.project,json.dumps(args,ensure_ascii=False).encode(),None,reply)
        error,value=out[0]
        if error:
            raise ValueError(value)
        return json.loads(value)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('profile',type=Path)
    parser.add_argument('project',type=Path)
    args=parser.parse_args()
    ward=Ward(args.profile,args.project)
    for line in sys.stdin:
        try:
            print(json.dumps(ward(json.loads(line)),ensure_ascii=False),flush=True)
        except ValueError as exc:
            print(json.dumps({'error':str(exc)}),flush=True)

