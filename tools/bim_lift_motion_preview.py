"""Synthetic reference lift GLB and immutable native pose-binding layout."""
import argparse
import json
import hashlib
import io
import zipfile
from pathlib import Path
from bim_mesh_preview import encode_glb, load_kernel


def preview(doc,layout,doors,cabin,shaft,orthogonal):
    meshes,binding=layout.motion_layout(doc,doors,cabin,shaft,orthogonal)
    return encode_glb(meshes),binding


def runtime_bundle(doc, layout, doors, cabin, shaft, orthogonal):
    """Experimental handoff bundle; no plugin loading or runtime registration."""
    glb, motion = preview(doc, layout, doors, cabin, shaft, orthogonal)
    collision = layout.collision_layout(doc, doors, cabin, shaft, orthogonal)
    if collision["motion"] != motion:
        raise ValueError("motion/collision resource mismatch")
    collision_bytes = (json.dumps(collision, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    files = {"lift-reference.glb": glb, "lift-collision-layout.json": collision_bytes}
    manifest = {
        "format": "aiverse-hospital-authored-lift-bundle", "schema": 1,
        "synthetic": True, "experimental": True,
        "coordinateFrame": "reference-anchor-relative-Y-up",
        "modelPolicy": "node-local-mesh-only; replace reference translation with committed runtime pose",
        "nodeIds": [node["id"] for node in motion["nodes"]],
        "files": {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                  for name, data in files.items()},
    }
    files["manifest.json"] = (json.dumps(manifest, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    return out.getvalue()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-bim-dir',required=True,type=Path,help='trusted local engine BIM kernels directory')
    modes=p.add_mutually_exclusive_group()
    modes.add_argument('--layout',action='store_true',help='write immutable native pose-binding JSON instead of reference GLB')
    modes.add_argument('--collision-layout',action='store_true',help='write immutable motion and local box bounds for native publication')
    modes.add_argument('--runtime-bundle',action='store_true',help='write experimental reference GLB and collision resource ZIP')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    kernels=[load_kernel(args.engine_bim_dir/name) for name in ('lift_motion_layout.py','lift_doors.py','lift_cabin.py','lift_shaft.py','orthogonal_mesh.py')]
    doc=json.loads(args.fixture.read_text())
    if args.runtime_bundle:
        data=runtime_bundle(doc,*kernels)
    elif args.collision_layout:
        data=(json.dumps(kernels[0].collision_layout(doc,*kernels[1:]),indent=2,allow_nan=False)+'\n').encode()
    else:
        glb,binding=preview(doc,*kernels)
        data=(json.dumps(binding,indent=2,allow_nan=False)+'\n').encode() if args.layout else glb
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
