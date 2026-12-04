"""Assemble a real, metre-scale, editable 3D floor from a Foundation draft.
Usage: python tools/model.py input.json output_folder (bpy 4.3, ENGINE set).
"""
import json
import sys
from pathlib import Path
from math import radians
import bpy
import furniture as kit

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
out.mkdir(exist_ok=True,parents=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1
items=plan['items']
rooms=[r for r in items if r['kind']=='room']

if not rooms: raise ValueError('A floor needs at least one room')
def place(name,x,y,z,build,angle=0,sx=1,sy=1,sz=1):
    before=set(sc.objects)
    build()
    bpy.context.view_layer.update()
    objects=sorted(set(sc.objects)-before,key=lambda o:o.name)
    group=bpy.data.objects.new(name,None)
    sc.collection.objects.link(group)
    group.location=(x*.01,-y*.01,z*.01)
    group.rotation_euler.z=radians(angle)
    group.scale=(sx*.01,sy*.01,sz*.01)
    for ob in objects:
        ob.parent=group
    return group

def wall(length,height):
    kit.b(0,0,height/2,length,14,height,'c8bcaf',.6)
    kit.b(0,0,height+.25,length+.6,14.8,1.8,'e1d8d3',.5)
    for side in [-1,1]:
        kit.b(0,side*7.4,8,length,1.8,16,'91977d',.5)

def edges(r):
    x,y,w,d=(r[k] for k in ['x','y','w','d'])
    return [(False,y,x,x+w,196),(True,x+w,y,y+d,146),(False,y+d,x,x+w,130 if r['use']!='hall' else 32),(True,x,y,y+d,146)]

def floor(r):
    w,d=r['w'],r['d']
    kit.b(0,0,-6,w,d,12,'d6ccbd',.4)
    if r['use']=='hall':
        for t in [96,d-60]:
            kit.b(0,t-d/2,.15,w,23,.3,'909c89')
    for i in range(1,w//75):kit.b(i*75-w/2,0,.05,.18,d,.1,'aba699')
    for i in range(1,d//75):kit.b(0,i*75-d/2,.05,w,.18,.1,'aba699')
def plaque(r):
    kit.b(0,0,0,58,3,32,'e8ddcb',1.3)
    bpy.ops.object.text_add(location=(0,-1.8,0),rotation=(radians(90),0,0))
    text=bpy.context.object
    text.data.body=r['code'].removeprefix('R')
    text.data.align_x='CENTER';text.data.align_y='CENTER'
    text.data.size=21;text.data.extrude=.4
    text.data.materials.append(kit.mat('224038'))

# Split the perimeter at every shared corner and opening. One span owns each wall.
spans={}
for r in rooms:
    x,y,w,d=(r[k] for k in ['x','y','w','d'])
    place(r['code']+'.Floor',x+w/2,y+d/2,0,lambda:floor(r))
    for vertical,constant,start,end,height in edges(r):
        spans.setdefault((vertical,constant),[]).append((start,end,height,r['code']))
    if r['use']=='ward' and w>=370:
        if d>=270 and not any(q['kind'] in ('window','door') and q['x']==x+w and not q['w'] and q['y']<y+176 and q['y']+q['d']>y+90 for q in items):
            place(r['code']+'.Landscape',x+w-10,y+133,106,kit.picture)
        place(r['code']+'.Headwall',x+w*.38,y+10,112,kit.rail)
        place(r['code']+'.Number',x+w*.48,y+d+9,78,lambda:plaque(r))
for (vertical,constant),seg in spans.items():
    along,across,length=('y','x','d') if vertical else ('x','y','w')
    cuts=[(q[along],q[along]+q[length]) for q in items if q['kind'] in ('door','window') and q[across]==constant and q[length]]
    ticks=sorted({t for a,b,*_ in seg+cuts for t in [a,b]})
    for a,b in zip(ticks,ticks[1:]):
        owners=[entry for entry in seg if entry[0]<=a and entry[1]>=b]
        if not owners or any(u<=a and v>=b for u,v in cuts):continue
        middle=(a+b)/2
        x,y=(constant,middle) if vertical else (middle,constant)
        owner=min(owners,key=lambda e:e[2])
        place(owner[3]+'.Wall',x,y,0,lambda:wall(b-a,owner[2]),-90 if vertical else 0)
for q in items:
    k=q['kind']
    if k=='room':continue
    x=q['x']+q['w']/2;y=q['y']+q['d']/2
    if k in ['wall','window','door']:
        size=q['w'] or q['d']
        build=(lambda:wall(size,132)) if k=='wall' else getattr(kit,k)
        place(q['code'],x,y,0,build,0 if q['w'] else -90,size/({'window':180,'door':110}.get(k,size)))
    else:
        place(q['code'],x,y,0,getattr(kit,k),-q['angle']*90+(54 if k=='chair' else 0))

# The model is an intermediate asset. Only Studio and the player render the project.
bpy.ops.export_scene.gltf(filepath=str(out/'ward.glb'),export_format='GLB',export_apply=True,
                          export_yup=True,export_cameras=False,export_lights=False,export_extras=False)
from project import publish
publish(out/'ward.glb',out/'Foundation')
