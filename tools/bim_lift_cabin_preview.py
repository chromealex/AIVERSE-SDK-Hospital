"""Synthetic lift cabin and shaft GLB with aligned resource report."""
import argparse
import json
from pathlib import Path
from bim_mesh_preview import encode_glb, gltf_vector, load_kernel


def preview(doc,cabin,shaft,orthogonal):
    out=cabin.assemble_cabin(doc,shaft,orthogonal)
    meshes=out['meshes'];anchor=[min(m['originM'][i] for _,_,m in meshes) for i in range(3)]
    def local(p):return gltf_vector([x-y for x,y in zip(p,anchor)])
    resources=[]
    moving=set(out['movingIds'])
    for key,_,m in meshes:
        boxes=[dict(centerM=gltf_vector(b['centerM']),axes=[gltf_vector(a) for a in b['axes']],
                    halfExtentsM=b['halfExtentsM']) for b in out['resources'][key]]
        resources.append(dict(id=key,translationM=local(m['originM']),boxes=boxes,
                              group='cabin' if key in moving else 'shaft'))
    travel=out['cabinTravel'];stops=[]
    for r in out['alignments']:
        s=dict(r);s['floorY']=s.pop('floorM')-anchor[2];stops.append(s)
    report=dict(schema=1,format='aiverse-lift-cabin-preview',synthetic=True,units='m',axis='Y-up',
                sourceAnchorM=anchor,cabinId=out['cabinId'],movingIds=out['movingIds'],resources=resources,
                referenceFloorY=out['referenceFloorM']-anchor[2],sideClearancesM=out['sideClearancesM'],
                floorRangeY=[z-anchor[2] for z in travel['floorRangeM']],
                servedFloorRangeY=[z-anchor[2] for z in travel['servedFloorRangeM']],alignments=stops)
    return encode_glb(meshes),report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-bim-dir',required=True,type=Path,help='trusted local engine BIM kernels directory')
    p.add_argument('--report',action='store_true',help='write separate geometry and collision report instead of GLB')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    kernels=[load_kernel(args.engine_bim_dir/name) for name in ('lift_cabin.py','lift_shaft.py','orthogonal_mesh.py')]
    glb,report=preview(json.loads(args.fixture.read_text()),*kernels)
    data=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode() if args.report else glb
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
