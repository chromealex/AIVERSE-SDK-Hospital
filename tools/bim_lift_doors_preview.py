"""Synthetic served-stop lift door GLB or aligned resource report."""
import argparse
import json
from pathlib import Path
from bim_mesh_preview import encode_glb, gltf_vector, load_kernel


def preview(doc,doors,cabin,shaft,orthogonal,stop_id,fraction):
    assembly=doors.assemble_doors(doc,cabin,shaft,orthogonal)
    out=doors.pose_at_stop(assembly,stop_id,fraction)
    meshes=out['meshes'];anchor=[min(m['originM'][i] for _,_,m in meshes) for i in range(3)]
    def local(p):return gltf_vector([x-y for x,y in zip(p,anchor)])
    moving=set(out['movingIds']);leaves={r['id']:r for r in out['leaves']}
    active=next(r for r in out['alignments'] if r['stopId']==stop_id)
    resources=[]
    for key,_,m in meshes:
        boxes=[dict(centerM=gltf_vector(b['centerM']),axes=[gltf_vector(a) for a in b['axes']],
                    halfExtentsM=b['halfExtentsM']) for b in out['resources'][key]]
        leaf=leaves.get(key)
        group=('cabin-door' if key in moving else 'landing-door') if leaf else ('cabin' if key in moving else 'shaft')
        entry=dict(id=key,translationM=local(m['originM']),boxes=boxes,group=group)
        if leaf:
            entry.update(doorId=leaf['doorId'],openingId=leaf['openingId'],stopId=leaf['stopId'],slideM=gltf_vector(leaf['slideM']),
                         openFraction=fraction if leaf['openingId'] in (active['cabinOpeningId'],active['shaftOpeningId']) else 0)
        resources.append(entry)
    report=dict(schema=1,format='aiverse-lift-doors-preview',synthetic=True,units='m',axis='Y-up',
                sourceAnchorM=anchor,cabinId=out['cabinId'],movingIds=out['movingIds'],resources=resources,
                activeStopId=stop_id,openFraction=fraction,referenceFloorY=out['referenceFloorM']-anchor[2],
                floorY=out['floorM']-anchor[2],servedFloorRangeY=[z-anchor[2] for z in out['cabinTravel']['servedFloorRangeM']])
    return encode_glb(meshes),report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-bim-dir',required=True,type=Path,help='trusted local engine BIM kernels directory')
    p.add_argument('--stop-id',required=True);p.add_argument('--open-fraction',type=float,default=0)
    p.add_argument('--report',action='store_true',help='write separate geometry and collision report instead of GLB')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    kernels=[load_kernel(args.engine_bim_dir/name) for name in ('lift_doors.py','lift_cabin.py','lift_shaft.py','orthogonal_mesh.py')]
    glb,report=preview(json.loads(args.fixture.read_text()),*kernels,args.stop_id,args.open_fraction)
    data=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode() if args.report else glb
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
