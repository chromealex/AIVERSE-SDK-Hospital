"""Separate synthetic oriented stair-part preview; no plan or runtime writes."""
import argparse
import json
from pathlib import Path
from bim_mesh_preview import encode_glb, gltf_vector, load_kernel

RAILS={'handrail','guardrail','balustrade'}


def ident(value):
    if not isinstance(value,str) or not 1<=len(value)<=96:
        raise ValueError('invalid fixture identifier')
    return value


def indexed(rows,limit):
    if not isinstance(rows,list) or len(rows)>limit:
        raise ValueError('fixture row budget')
    result={}
    for r in rows:
        key=ident(r['id'])
        if key in result:raise ValueError('duplicate fixture identifier')
        result[key]=r
    return result


def preview(doc,kernel):
    if doc.get('schema')!=1 or doc.get('format')!='aiverse-stair-parts-fixture' or doc.get('synthetic') is not True:
        raise ValueError('expected explicitly synthetic stair parts fixture')
    parts=indexed(doc['parts'],256);flights=indexed(doc.get('flights',[]),32)
    if not parts or set(parts)&set(flights):raise ValueError('empty parts or conflicting IDs')
    boxes={};meshes=[];contacts=[]
    for key,r in sorted(parts.items()):
        connector=ident(r['connectorId']);kind=r['kind'];flight=r.get('flightId')
        if kind not in RAILS|{'landing','post'}:raise ValueError('unsupported part kind')
        if flight is not None and (kind=='landing' or flight not in flights or flights[flight]['connectorId']!=connector):
            raise ValueError('invalid explicit flight ownership')
        if kind=='post':
            parent=parts.get(r.get('railId'))
            if not parent or parent['kind'] not in RAILS or parent['connectorId']!=connector or parent.get('flightId')!=flight:
                raise ValueError('invalid explicit post owner')
        elif 'railId' in r:raise ValueError('unexpected rail owner')
        boxes[key]=kernel.part_box(r)
        meshes.append((key,'slab' if kind=='landing' else 'stair',kernel.box_mesh(boxes[key])))
    anchor=[min(b['centerM'][a] for b in boxes.values()) for a in range(3)]
    descriptors=[]
    for key,b in sorted(boxes.items()):
        r=parts[key]
        if r['kind']=='post':contacts.append(dict(postId=key,railId=r['railId'],**kernel.box_relation(b,boxes[r['railId']])))
        descriptors.append(dict(id=key,centerM=gltf_vector([x-y for x,y in zip(b['centerM'],anchor)]),
                                axes=[gltf_vector(a) for a in b['axes']],halfExtentsM=b['halfExtentsM']))
    landings=[];seen=set()
    checks=doc.get('landingChecks',[])
    if not isinstance(checks,list) or len(checks)>64:raise ValueError('landing check budget')
    for r in checks:
        flight,landing,terminal=r['flightId'],r['landingId'],r['terminal']
        f,l=flights.get(flight),parts.get(landing)
        if (not f or not l or l['kind']!='landing' or f['connectorId']!=l['connectorId'] or
                terminal not in ('lower','upper') or (flight,terminal) in seen):raise ValueError('invalid or ambiguous landing check')
        seen.add((flight,terminal));other='lower' if terminal=='upper' else 'upper'
        landings.append(dict(flightId=flight,landingId=landing,terminal=terminal,
                             rimMatch=kernel.landing_edge_contact(l['bounds'],f[terminal+'EdgeM'],f[other+'EdgeM'])))
    report=dict(schema=1,format='aiverse-oriented-part-preview',synthetic=True,units='m',axis='Y-up',
                sourceAnchorM=anchor,boxes=descriptors,postRailChecks=contacts,
                landingChecks=sorted(landings,key=lambda r:(r['flightId'],r['terminal'])))
    return encode_glb(meshes),report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-kernel',required=True,type=Path,help='trusted local oriented_box_mesh.py')
    p.add_argument('--report',action='store_true',help='write oriented descriptors and contact JSON instead of GLB')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024:p.error('fixture size budget')
    glb,report=preview(json.loads(args.fixture.read_text()),load_kernel(args.engine_kernel))
    data=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode() if args.report else glb
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
