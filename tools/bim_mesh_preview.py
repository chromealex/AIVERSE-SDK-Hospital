"""Standalone synthetic orthogonal mesh GLB preview; no project or cache writes."""
import argparse
import importlib.util
import json
from pathlib import Path
import struct

MAX_TRIANGLES = 250000


def load_kernel(path):
    spec = importlib.util.spec_from_file_location('aiverse_orthogonal_mesh',path)
    if spec is None or spec.loader is None:
        raise ValueError('expected reviewed engine mesh kernel file')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gltf_vector(p):
    return [p[0],p[2],-p[1]]  # right-handed Z-up to right-handed Y-up


def preview_glb(doc,kernel):
    if doc.get('format')!='aiverse-bim-mesh-fixture' or doc.get('schema')!=1 or doc.get('synthetic') is not True:
        raise ValueError('expected explicitly synthetic standalone fixture')
    stairs,slabs=doc.get('stairs',[]),doc.get('slabs',[])
    if not isinstance(stairs,list) or not isinstance(slabs,list) or not 1<=len(stairs)+len(slabs)<=32:
        raise ValueError('invalid fixture mesh count')
    meshes=[];ids=set();total=0
    for records,kind in ((stairs,'stair'),(slabs,'slab')):
        for r in records:
            ident=r['id']
            if not isinstance(ident,str) or not 1<=len(ident)<=96 or ident in ids:
                raise ValueError('invalid or duplicate mesh ID')
            ids.add(ident)
            if kind=='stair':m=kernel.stair_mesh(r['profileM'],r['extrusionM'])
            else:m=kernel.slab_mesh(r['bounds'],r['openings'],complete=r.get('complete',False))
            total+=len(m['triangles'])
            if total>MAX_TRIANGLES:raise ValueError('preview triangle budget')
            meshes.append((ident,kind,m))
    return encode_glb(meshes)


def encode_glb(meshes):
    """Encode already validated synthetic local meshes; callers own validation."""
    anchor=[min(m['originM'][a] for _,_,m in meshes) for a in range(3)]
    g=dict(asset={'version':'2.0','generator':'Hospital synthetic BIM mesh preview'},scene=0,
           scenes=[{'nodes':list(range(len(meshes)))}],nodes=[],meshes=[],accessors=[],bufferViews=[],buffers=[],
           materials=[{'name':name,'pbrMetallicRoughness':{'baseColorFactor':color,'metallicFactor':0,'roughnessFactor':.9}}
                      for name,color in [('stair',[.65,.67,.7,1]),('slab',[.8,.78,.73,1])]],
           extras={'sourceAnchorM':anchor,'synthetic':True})
    binary=bytearray()
    def accessor(values,kind,bounds=False):
        width=3 if kind=='VEC3' else 2
        start=len(binary)
        for v in values:binary.extend(struct.pack('<'+'f'*width,*v))
        view=len(g['bufferViews']);g['bufferViews'].append(dict(buffer=0,byteOffset=start,byteLength=len(binary)-start,target=34962))
        a=dict(bufferView=view,componentType=5126,count=len(values),type=kind)
        if bounds:
            # Bounds must describe encoded float32, not the original float64.
            packed=list(struct.iter_unpack('<fff',binary[start:]))
            a.update(min=[min(p[i] for p in packed) for i in range(3)],max=[max(p[i] for p in packed) for i in range(3)])
        g['accessors'].append(a);return len(g['accessors'])-1
    for ident,kind,m in meshes:
        positions=[];normals=[];uv=[]
        for tri,n,t in zip(m['triangles'],m['faceNormals'],m['cornerUvM'],strict=True):
            positions.extend(gltf_vector(m['positionsM'][i]) for i in tri)
            normals.extend([gltf_vector(n)]*3);uv.extend(t)
        attrs={'POSITION':accessor(positions,'VEC3',True),'NORMAL':accessor(normals,'VEC3'),'TEXCOORD_0':accessor(uv,'VEC2')}
        g['nodes'].append(dict(name=ident,mesh=len(g['meshes']),translation=gltf_vector([x-y for x,y in zip(m['originM'],anchor)])))
        g['meshes'].append(dict(name=ident,primitives=[dict(attributes=attrs,material=0 if kind=='stair' else 1,mode=4)]))
    g['buffers'].append(dict(byteLength=len(binary)))
    payload=json.dumps(g,separators=(',',':'),allow_nan=False).encode()
    payload+=b' '*(-len(payload)%4)
    return struct.pack('<4sII',b'glTF',2,28+len(payload)+len(binary))+struct.pack('<I4s',len(payload),b'JSON')+payload+struct.pack('<I4s',len(binary),b'BIN\0')+binary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--engine-kernel',required=True,type=Path,help='trusted local AIVERSE orthogonal_mesh.py')
    args=p.parse_args()
    if args.fixture.stat().st_size>1024*1024: p.error('fixture size budget')
    data=preview_glb(json.loads(args.fixture.read_text()),load_kernel(args.engine_kernel))
    with args.output.open('xb') as f:f.write(data)


if __name__=='__main__':main()
