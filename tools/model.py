"""Assemble a real, metre-scale, editable 3D floor from a Foundation draft.
Usage: python tools/model.py input.json output_folder [level] [building] (bpy 4.3, ENGINE set).
"""
import json
import sys
from pathlib import Path
from math import radians
import bpy
import furniture as kit
import signs as signage
from portal_mesh import build_portal_walls, face_cuts, solid_boxes, has_portal

source=Path(sys.argv[1]).resolve()
if source.suffix=='.sqlite':
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as db:
        row=db.execute("SELECT data FROM documents WHERE id='draft'").fetchone()
        if not row: raise ValueError('Save the draft first')
        plan=json.loads(row[0])['plan']
else:
    plan=json.loads(source.read_text())
out=Path(sys.argv[2]).resolve()
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1
level=int(sys.argv[3]) if len(sys.argv)>3 else 1
building=sys.argv[4] if len(sys.argv)>4 else 'main'
items=[o for o in plan['items'] if o.get('level',1)==level and o.get('building','main')==building]
rooms=[r for r in items if r['kind']=='room']
if any('ifcConnectorId' in o or 'ifcLandingCount' in o or str(o.get('connectorId','')).startswith('ifc-vertical-') for o in items):
    raise ValueError('Imported vertical connector geometry is not yet supported')
portal_walls=build_portal_walls(items)
out.mkdir(exist_ok=True,parents=True)

if not rooms: raise ValueError('A floor needs at least one room')
# Massing floors (shell rooms) and large floors build in bulk: plain meshes, no per-piece graph updates.
BULK=len(items)>40 or any(r.get('shell') for r in rooms)
# Reuse evaluated kit geometry across beds and equipment on larger floors.
templates={}
bindings={}
def place(name,x,y,z,build,angle=0,sx=1,sy=1,sz=1,*,source_id,part):
    def bind(group):
        if group.name in bindings:
            raise ValueError('Duplicate assembly name')
        bindings[group.name]=dict(planId=source_id,part=part)
        return group
    cached=BULK and build.__module__==kit.__name__
    if cached and build in templates:
        original=templates[build]
        group=original.copy()
        group.name=name
        sc.collection.objects.link(group)
        for child in original.children:
            clone=child.copy()
            sc.collection.objects.link(clone)
            clone.parent=group
        group.location=(x*.01,-y*.01,z*.01)
        group.rotation_euler.z=radians(angle)
        group.scale=(sx*.01,sy*.01,sz*.01)
        return bind(group)
    before=set(sc.objects)
    build()
    if cached or not BULK:bpy.context.view_layer.update()
    objects=sorted(set(sc.objects)-before,key=lambda o:o.name)
    if cached:
        # Collapse each rigid assembly once, retaining material slots and normals.
        bpy.ops.object.select_all(action='DESELECT')
        for ob in objects: ob.select_set(True)
        bpy.context.view_layer.objects.active=objects[0]
        bpy.ops.object.convert(target='MESH')
        if len(objects)>1:bpy.ops.object.join()
        objects=[bpy.context.view_layer.objects.active]
    group=bpy.data.objects.new(name,None)
    if cached:templates[build]=group
    sc.collection.objects.link(group)
    group.location=(x*.01,-y*.01,z*.01)
    group.rotation_euler.z=radians(angle)
    group.scale=(sx*.01,sy*.01,sz*.01)
    for ob in objects:
        ob.parent=group
    return bind(group)

def block(x,y,z,w,d,h,color,r=0):
    if not BULK:
        return kit.b(x,y,z,w,d,h,color,r)
    # Bulk creation avoids rebuilding the full Blender dependency graph per wall.
    verts=[(x+i*w/2,y+j*d/2,z+k*h/2) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    obj=kit.mesh('Panel',verts,faces,color)
    if r:
        bevel=obj.modifiers.new('Edges','BEVEL')
        bevel.width=r
        bevel.segments=2
    return obj

WALL_WIDTH = 14

def wall(length,height,color='c8bcaf'):
    # Extend the wall through the slab. Square ends meet adjacent runs
    # without the grooves made by bevels at each artificial subdivision.
    block(0,0,(height-12)/2,length,WALL_WIDTH,height+12,color)
    block(0,0,height+.25,length,14.8,1.8,'e1d8d3')
    for side in [-1,1]:
        block(0,side*7.4,7.5,length,1.8,17,'91977d')

def edges(r):
    x,y,w,d=(r[k] for k in ['x','y','w','d'])
    if r.get('shell'):
        # Massing floor of a campus building: full-height walls on every side (no cutaway).
        for vertical,line,start,end in [(False,y,x,x+w),(True,x+w,y,y+d),(False,y+d,x,x+w),(True,x,y,y+d)]:
            yield vertical,line,start,end,int(r['shell'])
        return
    for vertical,line,start,end,h in [(False,y,x,x+w,196),(True,x+w,y,y+d,146),
            (False,y+d,x,x+w,130 if r['use']!='hall' else 32),(True,x,y,y+d,146)]:
        along,across,length=('y','x','d') if vertical else ('x','y','w')
        for op in openings:
            if op[across]!=line or not op[length] or op[along]>=end or op[along]+op[length]<=start:
                continue
            h=max(h,{'window':196,'entrance':172,'door':130}[op['kind']])
        yield vertical,line,start,end,h

def floor(r):
    w,d=r['w'],r['d']
    color={'wood':'b3704a','carpet':'998e83'}.get(r.get('finish'),'d6ccbd')
    block(0,0,-6,w,d,12,color)
    if r['use']=='hall':
        for t in [96,d-60]:
            block(0,t-d/2,.15,w,23,.3,'909c89')
def plaque(r):
    # Room number as a texture on a thin plate; no modelled digits.
    kit.b(0,0,0,58,3,32,'e8ddcb',1.3)
    kit.sign_quad(signage.room_number(r['code']),0,1.6,0,56,28)
def entrance_sign():
    # English wayfinding over the outside of an entrance, facing away from its room.
    kit.sign_quad(signage.sign('entrance'),0,0,0,150,37.5)

def furnish(q):
    k=q['kind']
    if k=='room' or has_portal(q):return
    x=q['x']+q['w']/2;y=q['y']+q['d']/2
    if k in ['wall','window','door','entrance']:
        size=q['w'] or q['d']
        build=(lambda:wall(size,132)) if k=='wall' else getattr(kit,k)
        # Doors, walls and entrances follow their wall; an entrance's angle 2 or 3 only turns it to face the other side.
        angle=(0 if q['w'] else -90) if k in ('door','wall') else (0 if q['w'] else -90)-(180 if q['angle']>=2 else 0) if k=='entrance' else -90*q['angle']
        place(q['code'],x,y,0,build,angle,size/({'window':180,'door':110,'entrance':220}.get(k,size)),source_id=q['id'],part=k)
        if k=='entrance':
            # Outward is away from the one room the entrance belongs to.
            room=next((r for r in rooms if r['x']<=q['x'] and q['x']+q['w']<=r['x']+r['w'] and r['y']<=q['y'] and q['y']+q['d']<=r['y']+r['d']),None)
            if room:
                if q['w']:turn,dx,dy=(0,0,1) if room['y']<q['y'] else (180,0,-1)
                else:turn,dx,dy=(90,1,0) if room['x']<q['x'] else (-90,-1,0)
                place(q['code']+'.Sign',x+dx*14,y+dy*14,214,entrance_sign,turn,source_id=q['id'],part='sign')
    else:
        place(q['code'],x,y,0,getattr(kit,k),-q['angle']*90+(54 if k=='chair' else 0),source_id=q['id'],part=k)


if len(items)>75:
    # Build complex prototypes before populating the graph with repeated pieces.
    first={}
    for obj in items:
        if obj['kind']!='room':first.setdefault(obj['kind'],obj)
    for obj in first.values():furnish(obj)
    for obj in items:
        if first.get(obj['kind']) is not obj:furnish(obj)

# Split the perimeter at every shared corner and opening. One span owns each wall.
accents={r['code']:{'teal':'54696a','ochre':'ba9e6e'}.get(r.get('accent'),r.get('facade','c8bcaf')) for r in rooms}
openings=[q for q in items if q['kind'] in ('door','window','entrance') and not has_portal(q)]
spans={}
for r in rooms:
    x,y,w,d=(r[k] for k in ['x','y','w','d'])
    place(r['code']+'.Floor',x+w/2,y+d/2,0,lambda:floor(r),source_id=r['id'],part='floor')
    if r.get('roof') and r.get('shell'):
        place(r['code']+'.Roof',x+w/2,y+d/2,int(r['shell']),lambda:block(0,0,6,w,d,12,r.get('roofColor','b8b4ac')),source_id=r['id'],part='roof')
    for vertical,constant,start,end,height in edges(r):
        spans.setdefault((vertical,constant),[]).append((start,end,height,r['code']))
    if r.get('connector')=='lift':
        place(r['code']+'.Landing',x+w/2,y+55,0,kit.lift,source_id=r['id'],part='landing')
    if r.get('connector')=='stairs':
        place(r['code']+'.Landing',x+w/2,y+d/2,0,kit.stairs,-90 if w>d else 0,source_id=r['id'],part='landing')
    if r['use']=='ward' and w>=370 and not r.get('sideBed'):
        if d>=270 and not any(q['kind'] in ('window','door','entrance') and q['x']==x+w and not q['w'] and q['y']<y+176 and q['y']+q['d']>y+90 for q in items):
            place(r['code']+'.Landscape',x+w-10,y+133,106,kit.picture,source_id=r['id'],part='landscape')
        place(r['code']+'.Headwall',x+w*.38,y+10,112,kit.rail,source_id=r['id'],part='headwall')
        place(r['code']+'.Number',x+w*.48,y+d+9,78,lambda:plaque(r),source_id=r['id'],part='number')
runs=[]
junctions={}
for (vertical,constant),seg in spans.items():
    along,across,length=('y','x','d') if vertical else ('x','y','w')
    cuts=[(q[along],q[along]+q[length]) for q in openings if q[across]==constant and q[length]]+face_cuts(portal_walls,vertical,constant)
    ticks=sorted({t for a,b,*_ in seg+cuts for t in [a,b]})
    for a,b in zip(ticks,ticks[1:]):
        owners=[entry for entry in seg if entry[0]<=a and entry[1]>=b]
        if not owners or any(u<=a and v>=b for u,v in cuts):continue
        owner=min(owners,key=lambda e:e[2])
        ends=[(constant,t) if vertical else (t,constant) for t in (a,b)]
        for point in ends:
            junctions.setdefault(point,[]).append((owner[2],vertical))
        # A T junction divides ownership on the plan, but a matching finish
        # must form one continuous face. Two separate caps can leave a dotted
        # line in the depth buffer even with zero mathematical separation.
        if runs:
            v,line,start,stop,previous,corners=runs[-1]
            if (v==vertical and line==constant and stop==a and previous[2]==owner[2]
                    and (not v or accents[previous[3]]==accents[owner[3]])):
                runs[-1]=(v,line,start,b,previous,[corners[0],ends[1]])
                continue
        runs.append((vertical,constant,a,b,owner,ends))

# At an L joint the higher wall owns the full corner square. A continuous
# run already fills a T or cross junction. Never extend into an opening.
def corner_return(point,vertical):
    arms=junctions[point]
    if len(arms)!=2 or arms[0][1]==arms[1][1] or max(arms)[1]!=vertical:
        return 0
    for q in items:
        if q['kind'] not in ('door','window','entrance'):
            continue
        if q['x']<=point[0]<=q['x']+q['w'] and q['y']<=point[1]<=q['y']+q['d']:
            return 0
    # Do not extend a legacy wall into a replaced thick-wall strip.
    for g in portal_walls:
        x,y,w,d=g['strip']
        if x<=point[0]<=x+w and y<=point[1]<=y+d:
            return 0
    return WALL_WIDTH/2

room_ids={r['code']:r['id'] for r in rooms}
shells={r['code'] for r in rooms if r.get('shell')}
for vertical,constant,a,b,owner,ends in runs:
    # Topology-derived wall identity is independent of the display room code.
    wall_part=f'wall:{int(vertical)}:{constant}:{a}:{b}'
    a-=corner_return(ends[0],vertical)
    b+=corner_return(ends[1],vertical)
    middle=(a+b)/2
    x,y=(constant,middle) if vertical else (middle,constant)
    color=accents[owner[3]] if vertical or owner[3] in shells else 'c8bcaf'
    place(owner[3]+'.Wall',x,y,0,lambda:wall(b-a,owner[2],color),-90 if vertical else 0,source_id=room_ids[owner[3]],part=wall_part)
    if owner[3] in shells and b-a>=200:
        # Facade of a massing floor: a glazed band with mullions on both faces (the inner face stays hidden).
        def glazing(length=b-a):
            for side in (-1,1):
                block(0,side*(WALL_WIDTH/2+.8),195,length-40,1.6,150,'4d6573')
                for k in range(int((length-40)//600)+1):
                    block(-(length-40)/2+k*600,side*(WALL_WIDTH/2+1.6),195,10,1.6,154,'e7e2d9')
        place(owner[3]+'.Glazing',x,y,0,glazing,-90 if vertical else 0,source_id=room_ids[owner[3]],part=wall_part+':glazing')
# Portal walls are single full-depth solids, not two overlapping face walls.
# Each door keeps its primary stable native assembly (threshold and lintel).
# The existing block/kit and place helpers already convert plan y to Blender -y.
for g in portal_walls:
    for part in solid_boxes(g):
        boxes=part['boxes']
        x,y,z,w,d,h=boxes[0]
        cx,cy=x+w/2,y+d/2
        def build(boxes=boxes,cx=cx,cy=cy,primary=part['primary']):
            for i,(x,y,z,w,d,h) in enumerate(boxes):
                color='c6bcae' if primary and i==0 else 'c8bcaf'
                block(x+w/2-cx,y+d/2-cy,z+h/2,w,d,h,color)
        place(part.get('code',part['id'])+'.'+part['part'],cx,cy,0,build,
              source_id=part['id'],part=part['part'])
if len(items)<=75:
    for obj in items:furnish(obj)

# Signs used by this floor; the publisher renders them into one shared atlas.
signage.write_manifest(out/'signs.json',kit.used_signs.values())
# The model is an intermediate asset. Only Studio and the player render the project.
bpy.ops.export_scene.gltf(filepath=str(out/'ward.glb'),export_format='GLB',export_apply=True,
                          export_yup=True,export_cameras=False,export_lights=False,export_extras=False)
from project import publish
publish(out/'ward.glb',out/'Foundation',items,bindings=bindings)
