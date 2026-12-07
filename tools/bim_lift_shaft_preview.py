"""Synthetic shaft wall GLB or aligned geometric collision and travel report."""
import argparse
import json
from pathlib import Path
from bim_mesh_preview import encode_glb, gltf_vector, load_kernel


def preview(doc, shaft, orthogonal):
    out=shaft.assemble_shaft(doc,orthogonal)
    meshes=out['meshes'];anchor=[min(m['originM'][i] for _,_,m in meshes) for i in range(3)]
    def local(p):return gltf_vector([x-y for x,y in zip(p,anchor)])
    def volume(b):
        a,z=shaft.bounds(b)
        center=[(x+y)/2 for x,y in zip(a,z)];half=[(y-x)/2 for x,y in zip(a,z)]
        return dict(centerM=local(center),halfExtentsM=[half[0],half[2],half[1]])
    resources=[]
    for key,_,m in meshes:
        boxes=[dict(centerM=gltf_vector(b['centerM']),axes=[gltf_vector(a) for a in b['axes']],
                    halfExtentsM=b['halfExtentsM']) for b in out['resources'][key]]
        resources.append(dict(id=key,translationM=local(m['originM']),boxes=boxes))
    source={r['id']:r for r in doc['stops']}
    stops=[]
    for r in out['stops']:
        s=dict(r);s['floorY']=s.pop('elevationM')-anchor[2]
        s['openingVolume']=volume(source[r['id']]['opening']['bounds'])
        stops.append(s)
    report=dict(schema=1,format='aiverse-lift-shaft-preview',synthetic=True,units='m',axis='Y-up',
                id=doc['id'],buildingId=doc['buildingId'],sourceAnchorM=anchor,
                clearShaftVolume=volume(out['shaftBounds']),resources=resources,stops=stops,cabinTravel=None)
    if out['cabinTravel'] is not None:
        t=out['cabinTravel']
        report['cabinTravel']=dict(referenceEnvelope=volume(doc['cabinEnvelope']['bounds']),
            referenceFloorY=doc['cabinEnvelope']['floorM']-anchor[2],
            floorRangeY=[z-anchor[2] for z in t['floorRangeM']],
            servedFloorRangeY=[z-anchor[2] for z in t['servedFloorRangeM']])
    return encode_glb(meshes),report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-bim-dir',required=True,type=Path,help='trusted local engine BIM kernels directory')
    p.add_argument('--report',action='store_true',help='write separate geometry and collision report instead of GLB')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    kernels=[load_kernel(args.engine_bim_dir/name) for name in ('lift_shaft.py','orthogonal_mesh.py')]
    glb,report=preview(json.loads(args.fixture.read_text()),*kernels)
    data=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode() if args.report else glb
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
