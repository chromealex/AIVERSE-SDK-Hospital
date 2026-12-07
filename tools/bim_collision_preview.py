"""Standalone synthetic collision descriptor aligned with the mesh preview GLB."""
import argparse
import json
import math
from pathlib import Path
from bim_mesh_preview import gltf_vector, load_kernel

MAX_BOXES = 8192


def collision_preview(doc,kernel):
    if doc.get('format')!='aiverse-bim-mesh-fixture' or doc.get('schema')!=1 or doc.get('synthetic') is not True:
        raise ValueError('expected explicitly synthetic standalone fixture')
    stairs,slabs=doc.get('stairs',[]),doc.get('slabs',[])
    if not isinstance(stairs,list) or not isinstance(slabs,list) or not 1<=len(stairs)+len(slabs)<=32:
        raise ValueError('invalid fixture compound count')
    compounds=[];ids=set();total=0
    for records,kind in ((stairs,'stair'),(slabs,'slab')):
        for r in records:
            ident=r['id']
            if not isinstance(ident,str) or not 1<=len(ident)<=96 or ident in ids:
                raise ValueError('invalid or duplicate compound ID')
            ids.add(ident)
            if kind=='stair':c=kernel.stair_colliders(r['profileM'],r['extrusionM'])
            else:c=kernel.slab_colliders(r['bounds'],r['openings'],complete=r.get('complete',False))
            total+=len(c['boxes'])
            if total>MAX_BOXES:raise ValueError('preview box budget')
            compounds.append((ident,c))
    anchor=[min(c['originM'][a] for _,c in compounds) for a in range(3)]
    result=[]
    for ident,c in compounds:
        translation=gltf_vector([x-y for x,y in zip(c['originM'],anchor)])
        if not all(math.isfinite(x) for x in translation):raise ValueError('nonfinite compound translation')
        boxes=[]
        for b in c['boxes']:
            a,z=gltf_vector(b['minM']),gltf_vector(b['maxM'])
            low,high=[min(x,y) for x,y in zip(a,z)],[max(x,y) for x,y in zip(a,z)]
            half=[(y-x)/2 for x,y in zip(low,high)]
            center=[x+h for x,h in zip(low,half)]
            if not all(math.isfinite(x) for x in center+half) or min(half)<=0:
                raise ValueError('invalid local box')
            boxes.append({'centerM':center,'halfExtentsM':half})
        result.append({'id':ident,'translationM':translation,'boxes':boxes})
    return {'schema':1,'format':'aiverse-static-collision-preview','synthetic':True,
            'units':'m','axis':'Y-up','sourceAnchorM':anchor,'compounds':result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-kernel',required=True,type=Path,help='trusted local AIVERSE orthogonal_mesh.py')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    data=json.dumps(collision_preview(json.loads(args.fixture.read_text()),load_kernel(args.engine_kernel)),allow_nan=False,indent=2)+'\n'
    with args.output.open('x',encoding='utf-8') as f:f.write(data)


if __name__=='__main__':main()
