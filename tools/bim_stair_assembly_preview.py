"""Synthetic single-flight assembly GLB or aligned collision-resource JSON."""
import argparse
import json
from pathlib import Path
from bim_mesh_preview import encode_glb, gltf_vector, load_kernel


def preview(doc, assembly, orthogonal, oriented):
    out = assembly.assemble(doc, orthogonal, oriented)
    meshes = out['meshes']
    anchor = [min(m['originM'][i] for _,_,m in meshes) for i in range(3)]
    resources = []
    for key,_,mesh in meshes:
        origin = mesh['originM']
        boxes = []
        for b in out['resources'][key]:
            boxes.append(dict(centerM=gltf_vector([x-y for x,y in zip(b['centerM'],origin)]),
                              axes=[gltf_vector(a) for a in b['axes']],halfExtentsM=b['halfExtentsM']))
        resources.append(dict(id=key,translationM=gltf_vector([x-y for x,y in zip(origin,anchor)]),boxes=boxes))
    report = dict(schema=1,format='aiverse-stair-assembly-preview',synthetic=True,units='m',axis='Y-up',
                  sourceAnchorM=anchor,resources=resources,postRailChecks=out['postRailChecks'],
                  terminalEdgesM=[[gltf_vector([x-y for x,y in zip(p,anchor)]) for p in edge] for edge in out['terminalEdgesM']])
    return encode_glb(meshes),report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-bim-dir',required=True,type=Path,help='trusted local engine BIM kernels directory')
    p.add_argument('--report',action='store_true',help='write separate geometric resource report instead of GLB')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    kernels=[load_kernel(args.engine_bim_dir/name) for name in ('stair_assembly.py','orthogonal_mesh.py','oriented_box_mesh.py')]
    glb,report=preview(json.loads(args.fixture.read_text()),*kernels)
    data=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode() if args.report else glb
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
