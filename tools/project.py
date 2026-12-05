"""Publish a model-kit assembly as an independent AIVERSE Studio and player project."""
from pathlib import Path
import json
import hashlib
import struct
import sys
from copy import deepcopy
from finish import apply_contact, apply_floor
from scene_ids import entity_id
import signs as signage


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def pieces(path, sign_layout=None):
    # Input is the GLB produced by model.py. Keep each assembly independently selectable.
    raw = path.read_bytes()
    magic, ver, size, length, kind = struct.unpack_from('<5I',raw)
    if (magic,ver,size,kind) != (0x46546c67,2,len(raw),0x4e4f534a):
        raise ValueError('Expected a binary glTF 2.0 assembly')
    model = json.loads(raw[20:20+length])
    binary = memoryview(raw)[28+length:]
    import numpy as np
    def array(i):
        a = model['accessors'][i]
        v = model['bufferViews'][a['bufferView']]
        n = {'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        return np.frombuffer(binary,dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],
                             count=a['count']*n,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,n)
    def transform(node):
        x,y,z,w=node.get('rotation',[0,0,0,1])
        rot=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                      [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                      [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        return rot*np.array(node.get('scale',[1,1,1]))
    base_added=False
    roots=[model['nodes'][i] for i in model['scenes'][model['scene']]['nodes']]
    large=len(roots)>100
    floor_nodes=[r for r in roots if r['name'].endswith('.Floor')]
    def center(axis):
        coords=[r.get('translation',[0,0,0])[axis] for r in floor_nodes]
        return (min(coords)+max(coords))/2

    for root in model['scenes'][model['scene']]['nodes']:
        top=model['nodes'][root]
        if not top.get('children'): continue
        x,y,z=top.get('translation',[0,0,0])
        basis=transform(top)
        primitives=[]
        doc=dict(asset=model['asset'],scene=0,scenes=[dict(nodes=[0])],
                 nodes=[dict(name=top['name'],mesh=0)],meshes=[dict(primitives=primitives)],
                 accessors=[],bufferViews=[],materials=[])
        block=bytearray()
        def emit(values,kind):
            a=np.asarray(values).astype('<u4' if kind=='SCALAR' else '<f4')
            desc=dict(bufferView=len(doc['bufferViews']),componentType=5125 if kind=='SCALAR' else 5126,
                      count=len(a),type=kind)
            if kind=='VEC3':
                desc.update(min=a.min(0).tolist(),max=a.max(0).tolist())
            doc['bufferViews'].append(dict(buffer=0,byteOffset=len(block),byteLength=a.nbytes))
            block.extend(a.tobytes())
            doc['accessors'].append(desc)
            return len(doc['accessors'])-1
        groups={}
        for child in top['children']:
            node=model['nodes'][child]
            if 'mesh' not in node or 'children' in node: raise ValueError('Expected rigid kit geometry')
            linear=basis@transform(node)
            translate=basis@node.get('translation',[0,0,0])+[0,y+.14,0]
            if large:
                # Undo sub-millimetre world-to-parent noise on repeated Blender instances.
                translate=np.round(translate,4)+0.
                linear=np.round(linear,8)+0.
            for p in model['meshes'][node['mesh']]['primitives']:
                group=groups.setdefault(p['material'],[[],[],[],0,[]])
                sign_key=sign_key_of(model['materials'][p['material']])
                if sign_key is not None:
                    # Sign quads keep their UVs, mapped into the shared atlas cell.
                    if not sign_layout or sign_key not in sign_layout['uv']:
                        raise ValueError('Sign texture missing from the atlas: '+sign_key)
                    group[4].append(np.array(signage.remap(array(p['attributes']['TEXCOORD_0']).tolist(),sign_layout['uv'][sign_key])))
                points=array(p['attributes']['POSITION'])@linear.T+translate
                normals=array(p['attributes']['NORMAL'])@np.linalg.inv(linear)
                normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
                group[0].append(points)
                group[1].append(normals)
                group[2].append(array(p['indices']).astype(np.uint32)+group[3])
                group[3]+=len(points)
        # Physical drafting surface under the foundation, visible beyond the cutaway.
        if top['name'].endswith('.Floor') and not base_added:
            base_added=True
            for shade,h,lines in [([.012,.038,.064,1],.01,False),([.021,.061,.088,1],.012,True)]:
                quads=[]
                extent=90 if large else 28
                if not lines:
                    quads.append((-extent,-extent,extent,extent))
                else:
                    for step in range(1-extent*2,extent*2):
                        t=step/2
                        quads.extend([(t,-extent,t+.018,extent),(-extent,t,extent,t+.018)])
                points=np.array([[a,h,b] for x0,z0,x1,z1 in quads for a,b in [(x0,z0),(x0,z1),(x1,z1),(x1,z0)]])
                if large:
                    points+=np.array([center(0)-x,0,center(2)-z])
                indices=(np.arange(len(quads))[:,None]*4+np.array([0,1,2,0,2,3])).reshape(-1,1)
                normals=np.tile([0,1,0],(len(points),1))
                doc['materials'].append(dict(pbrMetallicRoughness=dict(baseColorFactor=shade,metallicFactor=0,roughnessFactor=.94)))
                primitives.append(dict(material=len(doc['materials'])-1,indices=emit(indices,'SCALAR'),
                                       attributes=dict(POSITION=emit(points,'VEC3'),NORMAL=emit(normals,'VEC3'))))
        for mat,(pos,norm,ids,_,uvs) in groups.items():
            material=deepcopy(model['materials'][mat])
            if sign_key_of(material) is not None:
                # One external atlas per project: content/hospital-signs.png, stored once.
                material=dict(name=material['name'],doubleSided=False,pbrMetallicRoughness=dict(
                    baseColorTexture=dict(index=len(doc.setdefault('textures',[]))),metallicFactor=0,roughnessFactor=.6))
                images=doc.setdefault('images',[])
                atlas=next((i for i,im in enumerate(images) if im.get('uri')==signage.ATLAS),None)
                if atlas is None:
                    atlas=len(images);images.append(dict(uri=signage.ATLAS))
                    doc.setdefault('samplers',[]).append(dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071))
                    doc['atlasSampler']=len(doc['samplers'])-1
                doc['textures'].append(dict(source=atlas,sampler=doc['atlasSampler']))
                attributes=dict(POSITION=emit(np.concatenate(pos),'VEC3'),NORMAL=emit(np.concatenate(norm),'VEC3'),
                                TEXCOORD_0=emit(np.concatenate(uvs),'VEC2'))
                primitives.append(dict(material=len(doc['materials']),indices=emit(np.concatenate(ids),'SCALAR'),attributes=attributes))
                doc['materials'].append(material)
                continue
            # Sub-millimetre coplanar grout produces depth fighting on the polished slab.
            if material['name']=='aba699' and top['name'].endswith('.Floor'): continue
            pbr=material.setdefault('pbrMetallicRoughness',{})
            # The player uses core metallic/roughness. No offline shader or environment required.
            if material['name']=='95c9d3':
                material.update(name='VisionGlass',alphaMode='BLEND',doubleSided=True)
                pbr.update(baseColorFactor=[.30,.66,.74,.27],metallicFactor=0,roughnessFactor=.10)
            # Only work surfaces receive extra sun diffusion. The dedicated
            # finish keeps the vase, display and lettering independently lit.
            if material['name'] in ('eee6d7', 'f6ead9', 'd9e2e1', 'ab8461', '9a7351', '97694e', '34373a', 'f0e2ce'):
                material.setdefault('extras', {})['aiverseShadowDiffusion'] = .085
            if material['name']=='909c89':
                pbr.update(metallicFactor=.38,roughnessFactor=.135)
            if material['name'] in ('c8dab9','c4cfc6','f6ead9'):
                pbr.update(roughnessFactor=.2)
            indices=emit(np.concatenate(ids),'SCALAR')
            points=np.concatenate(pos)
            attributes=dict(POSITION=emit(points,'VEC3'),NORMAL=emit(np.concatenate(norm),'VEC3'))
            if material.get('extras',{}).get('aiverseShadowDiffusion') or material['name']=='ffeed9':
                apply_contact(doc,block,material,mat,groups,points,attributes,emit)
            if top['name'].endswith('.Floor') and material['name'] in ('d6ccbd','998e83','b3704a'):
                apply_floor(doc,block,pbr,points,[x,z],attributes,emit,material['name'])
            primitives.append(dict(material=len(doc['materials']),indices=indices,attributes=attributes))
            doc['materials'].append(material)
        doc.pop('atlasSampler',None)
        doc['buffers'] = [{'byteLength':len(block)}]
        # The entity type owns the name. Identical rotated kit pieces can share one GLB.
        if large and not top['name'].endswith('.Floor'):
            doc['nodes'][0]['name']='Assembly'
        blob = json.dumps(doc,separators=(',',':')).encode()
        blob += b' '*(-len(blob)%4)
        yield top['name'],x,z,struct.pack('<5I',magic,2,28+len(blob)+len(block),len(blob),kind)+blob+struct.pack('<II',len(block),0x004e4942)+block


def sign_key_of(material):
    name=material.get('name','')
    if not name.startswith(signage.MATERIAL_PREFIX): return None
    return name[len(signage.MATERIAL_PREFIX):].split('.')[0]


def publish(path, folder, items=(), *, bindings=None, render_signs=signage.render):
    windows={q['code']:q for q in items if q['kind']=='window'}
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'maps').mkdir()
    (folder/'content').mkdir()
    counters={q['code']:q for q in items if q['kind'] in ('desk','reception')}
    manifest=path.parent/'signs.json'
    sign_layout=signage.layout(json.loads(manifest.read_text())) if manifest.is_file() else None
    if sign_layout and sign_layout['signs']:
        render_signs(sign_layout,folder/'content'/signage.ATLAS)
        # The sign list travels with the project so a site export can merge atlases.
        signage.write_manifest(folder/'hospital-signs.json',sign_layout['signs'].values())
    models=list(pieces(path,sign_layout))
    ox=round(32-(min(p[1] for p in models)+max(p[1] for p in models))/2,3)
    oz=round(32-(min(p[2] for p in models)+max(p[2] for p in models))/2,3)
    types,entities,lights,volumes={ },[],[],[]
    linked=[]
    entity_ids=set()
    floors=[i for i,(name,*_) in enumerate(models) if name.endswith('.Floor')]
    if len(floors)<2: raise ValueError('The playable floor needs at least two rooms')
    if bindings is not None and set(bindings)!={name for name,*_ in models}:
        raise ValueError('Native assembly bindings do not match exported GLB roots')
    shared={}
    for i,(name,x,z,data) in enumerate(models):
        digest=hashlib.sha256(data).digest()
        asset=shared.setdefault(digest,f'content/part{i:03}.glb')
        if not (folder/asset).exists():
            (folder/asset).write_bytes(data)
        x,z=round(x+ox,4),round(z+oz,4)
        key=f'part{i:03}'
        types[key]=dict(name=name,view=dict(model=asset,scale=1,forward='-z',center=False,fit=False,team='none'),sight=24)
        entities.append(dict(type=key,owner=1 if i==floors[0] else 2 if i==floors[1] else 0,pos=[x,z],components=dict(Transform=dict(y=0,scale=1),StaticModel=dict(asset=asset))))
        if bindings is not None:
            binding=bindings[name]
            native_id=entity_id(binding['planId'],binding['part'])
            if native_id in entity_ids: raise ValueError('Duplicate stable native entity ID')
            entity_ids.add(native_id)
            entities[-1]['id']=native_id
            linked.append(dict(**binding,entityId=native_id,entityIndex=i,type=key,name=name,asset=asset,pos=[x,z]))
        if name in windows or (not items and name.startswith('WINDOW-')):
            turn=windows.get(name,{}).get('angle',0)
            dx,dz=[(0,1),(-1,0),(0,-1),(1,0)][turn]
            # Sample across the clear panes. Rotate both the beam offset and its
            # local scattering volume with the inward normal of the window.
            width=(windows.get(name,{}).get('w') or windows.get(name,{}).get('d') or 180)/100
            panes=4 if len(windows)<=8 else 2
            for pane in range(panes):
                offset=((pane+.5)/panes-.5)*width
                lights.append(dict(name=f'{name}.Pane{pane+1}',type='spot',
                    x=x+dx*.23+dz*offset,z=z+dz*.23-dx*offset,height=1.78,
                    color=[1,.92,.79],intensity=10/panes,radius=5.4,
                    angle=12 if panes==4 else 21,pitch=34,yaw=106+90*turn))
            # PRISMA accepts eight local volumes. Remaining windows keep their lights.
            if len(volumes)<8:
                volumes.append(dict(id=len(volumes)+1,
                    center=[x+1.44*dx-.36*dz,1.03,z+1.44*dz+.36*dx],
                    halfExtents=[width*.46,.52,1.74],rotation=[34,-16+turn*90,0],
                    feather=.32,color=[1,.92,.76],density=.085))
        if name in counters:
            turn=counters[name].get('angle',0)
            dx,dz=[(0,-1),(1,0),(0,1),(-1,0)][turn]
            lights.append(dict(name=name+'.Bounce',type='tube',x=x+1.8*dx,z=z+1.8*dz,
                               height=2.15,length=4.6,sourceRadius=.28,yaw=90*turn,
                               color=[1,.86,.70],intensity=.48,radius=4.4))
        if 'Headwall' in name or name.startswith('DESK-'):
            lights.append(dict(name=name,x=x,z=z+.6,height=1.56,color=[1,.86,.65],intensity=1.2,radius=2.2))
    post=dict(enabled=True,hdr='on',effects=[dict(type='ambientOcclusion',radius=.62,intensity=1.4,maxPixels=36),dict(type='screenSpaceReflections',intensity=1,fresnel=.45,roughCutoff=.49,steps=64,maxDistance=12),dict(type='rayTracedReflections',mode='full',resolutionScale=.75,maxRoughness=.36),dict(type='bloom',intensity=.17),dict(type='smaa',threshold=.055,searchSteps=32,cornerRounding=.2)])
    post['localFog']=dict(enabled=bool(volumes),ambient=3.15,volumes=volumes)
    write(folder/'Foundation.aiverse',dict(format=1,name='Hospital SDK',manifest='game.json'))
    write(folder/'game.json',dict(name='Hospital SDK',id='org.aiverse.hospital.demo',module='game',version='0.1.0',rules='rules.json',maps=[dict(file='maps/floor.json',title='Foundation')],postfx=post,lighting=dict(time=.42,dayLength=0,clouds=0)))
    write(folder/'rules.json',dict(victory='noEntities',types=types))
    write(folder/'maps/floor.json',dict(name='Foundation',size=[64,64],players=[dict(name='Demo',team=1),dict(name='Staff',team=2)],terrain=dict(rows=['.'*64]*64),entities=entities,lights=lights,
        lighting=dict(time=.5, sunDir=[.65, 1, -.22])))
    if bindings is not None:
        write(folder/'hospital-scene-bindings.json',dict(schema=2,origin=[ox,oz],units='metres',map='maps/floor.json',entities=linked))


if __name__=='__main__':
    publish(Path(sys.argv[1]),Path(sys.argv[2]))
