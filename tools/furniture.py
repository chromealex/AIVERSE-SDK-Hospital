"""Rebuild the orthographic catalogue from the editable models with bpy 4.3 and Pillow."""
from pathlib import Path
from math import sin, cos, pi, radians
import random
import os
import bpy
from mathutils import Vector, Matrix
from PIL import Image
from functools import lru_cache

output = Path(__file__).resolve().parents[1] / 'panel/art'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=10
sc.cycles.use_denoising=True
sc.render.film_transparent=True
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGBA'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.world=bpy.data.worlds.new('Daylight')
sc.world.color=(.78,.82,.91)
sc.world.use_nodes=True
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.76,.84,.97,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.88
bpy.ops.object.camera_add()
camera=sc.camera=bpy.context.object
camera.data.type='ORTHO'
camera.data.clip_end=5000
def point(o,xyz):
    o.location=xyz
    o.rotation_euler=(-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
# Floor coordinates use positive y towards the bottom of the plan.
point(camera,(-95,-723,684))
for xyz,power,size,color in [((350,180,520),6700000,310,(1,.89,.72)),((-300,-350,360),1950000,250,(.92,.96,1))]:
    bpy.ops.object.light_add(type='AREA')
    light=bpy.context.object
    point(light,xyz)
    light.data.energy=power
    light.data.shape='DISK'
    light.data.size=size
    light.data.color=color
ivory='eee6d8';linen='fafafa';teal='78b6b2';oak='ccb08a';olive='8c9e85';iron='777e82';steel='b0b9bc';coal='313a43';green='326e63'
@lru_cache(None)
def mat(col):
    m=bpy.data.materials.new(col)
    m.use_nodes=True
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=tuple((int(col[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    if col in (steel,iron):
        bs.inputs['Metallic'].default_value=.7
        bs.inputs['Roughness'].default_value=.26
    return m
def shape(x,y,z,w,d,h,c,r=0,typ='box',rot=(0,0,0)):
    loc=(x,-y,z)
    if typ=='box':bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    if typ=='cyl':bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.5,depth=1,location=loc)
    if typ=='sphere':bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12,radius=.5,location=loc)
    o=bpy.context.object
    o.dimensions=(w,d,h)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.rotation_euler=tuple(map(radians,rot))
    if r:
        mod=o.modifiers.new('Edges','BEVEL');mod.width=r;mod.segments=5
        o.modifiers.new('Normals','WEIGHTED_NORMAL')
    o.data.materials.append(mat(c))
    return o
b=shape
def cyl(x,y,z,w,h,c,r=0,rot=(0,0,0)):return b(x,y,z,w,w,h,c,r,'cyl',rot)
def plant(x=0,y=0,z=0,s=1):
    cyl(x,y,z+24*s,41*s,48*s,ivory,4*s)
    cyl(x,y,z+48*s,36*s,2*s,'554336')
    rng=random.Random(204)
    for i in range(26):
        a=i*2.4;L=rng.uniform(29,66)*s
        cyl(x+7*s*cos(a),y+7*s*sin(a),z+48*s+L/2,1.2*s,L,'567240')
        b(x+13*s*cos(a),y+13*s*sin(a),z+48*s+L,13*s,6*s,38*s,rng.choice(['47783f','658c3e','7c984c','356332']),0,'sphere',(rng.uniform(15,60),0,-a*57))
def bed():
    for x in [-43,43]:
        for y in [-81,81]:
            cyl(x,y,9,17,7,coal,1,(0,90,0));cyl(x,y,18,7,17,steel)
        for y in [-60,60]:
            b(x,y,36,6,8,34,steel,1,rot=(25,0,0))
        b(x,0,27,9,178,6,iron,2)
        for y in [-46,47]:
            b(x*1.26,y,71,5,81,24,ivory,2)
            b(x*1.26,y,83,6,83,4,steel,1.8)
    b(0,0,48,107,205,10,ivory,4)
    b(0,0,62,99,196,22,linen,9)
    b(0,-66,81,96,64,19,linen,8,rot=(18,0,0))
    b(0,-73,96,72,43,16,'fffefa',7,rot=(16,0,-4))
    b(0,32,73,106,130,14,teal,6)
    b(0,-21,79,107,22,7,'a4d1c8',3)
    for y in [-104,104]:
        b(0,y,70,111,9,52,ivory,4)
        b(0,y*1.045,72,83,2,21,'aac7bf',.9)
        b(0,y*1.052,87,46,2,6,iron,1)
        b(0,y*1.06,71,30,2,10,'507b85',1)
        for x in [-8,0,8]:b(x,y*1.075,71,4,1,3,linen)
def chair():
    for x in [-30,30]:
        for y in [-29,29]:cyl(x,y,15,5,30,oak,1)
        b(x*1.17,0,46,15,80,43,olive,7)
    b(0,0,32,74,74,19,olive,7)
    b(0,4,45,61,62,15,'a4b59d',6)
    b(0,-31,64,77,20,74,'94a890',9,rot=(7,0,0))
def table():
    b(0,0,33,55,51,63,ivory,2)
    b(0,0,66,58,54,5,oak,1)
    for z,h in [(24,37),(53,18)]:
        b(0,26,z,52,3,h,'f1e8d9',1)
        b(0,29,z+4,19,3,2,iron,.8)
    plant(-8,0,69,.33)
def cabinet():
    b(0,0,97,73,55,194,oak,2)
    for x in [-18,18]:
        b(x,28,98,35,3,188,'dbc6ad',1)
        b(x/4,31,97,2,3,30,iron,.8)
def iv():
    for i in range(5):
        a=i*2*pi/5
        b(10*cos(a),10*sin(a),9,23,3,3,steel,1,rot=(0,0,-a*57.296))
        cyl(20*cos(a),20*sin(a),5,7,7,coal)
    cyl(0,0,99,3,185,steel)
    b(0,0,189,43,3,3,steel,1)
    b(0,3,103,21,14,24,ivory,2);b(0,11,105,15,2,11,'3e6575')
    for x in [-15,15]:
        b(x,0,167,13,6,30,'c3dfed',2)
        b(x,4,168,11,1,12,linen)
        cyl(x,0,125,1,58,steel)
def wheelchair():
    for x in [-31,31]:
        for radius,c in [(31,coal),(28,steel)]:
            bpy.ops.mesh.primitive_torus_add(major_radius=radius,minor_radius=2,location=(x,12,33),rotation=(0,pi/2,0))
            bpy.context.object.data.materials.append(mat(c))
        for i in range(12):b(x,-12,33,1,1,58,steel,rot=(i*15,0,0))
        cyl(x,34,8,14,4,coal,1,(0,90,0))
        cyl(x,-33,56,3,97,iron);b(x,-36,105,5,20,5,coal,2)
        b(x,0,61,7,55,6,coal,2);b(x/1.7,42,16,21,21,3,iron,1)
        cyl(x*.8,28,32,3,38,steel)
    b(0,0,46,55,49,9,coal,3);b(0,-29,75,56,7,53,coal,3)
def desk():
    for x in [-92,92]:
        before=set(sc.objects);chair()
        for o in set(sc.objects)-before:o.location+=Vector((x,30,0))
    for x in [-226,226]:
        b(x,0,50,54,177,100,olive,9);b(x,0,103,57,180,7,ivory,3)
    b(0,58,50,506,62,100,'aeb299',10)
    b(0,58,103,508,66,8,ivory,3)
    b(0,89,49,410,4,70,'e4d5c1',1.8)
    b(0,92,20,405,2,3,'fff8da')
    b(-104,93,58,30,3,30,green,1);b(-104,95,58,21,1,6,linen);b(-104,95,58,6,1,21,linen)
    bpy.ops.object.text_add(location=(-78,-95,51),rotation=(pi/2,0,0))
    text=bpy.context.object;text.data.font=bpy.data.fonts.load(str(Path(os.environ['ENGINE'])/'engine/assets/fonts/ui.ttf'));text.data.body='Пост медсестры';text.data.size=22;text.data.extrude=.4;text.data.materials.append(mat(green))
    for x in [-92,92]:
        b(x,51,109,30,19,4,iron,1);cyl(x,51,123,5,30,iron)
        b(x,51,139,65,7,40,coal,3)
        b(x,56,140,29,4,16,iron,1)
        b(x-47,55,114,21,23,11,ivory,3)
        cyl(x+55,60,117,11,19,steel)
    plant(-181,52,107,.43);plant(180,51,107,.6)
def hub():
    cyl(0,0,3,25,6,ivory,2);cyl(0,0,6,20,5,linen,2);cyl(0,0,9,7,2,green)
    for i in range(18):cyl(8*cos(i*.349),8*sin(i*.349),9,1.3,1,iron)
for fn,span in [(bed,320),(desk,660),(chair,235),(table,200),(wheelchair,240),(plant,270),(cabinet,390),(iv,360),(hub,48)]:
    if os.environ.get('MODEL') and os.environ['MODEL']!=fn.__name__:continue
    before=set(sc.objects);fn()
    models=list(set(sc.objects)-before)
    bpy.context.view_layer.update()
    basis=[o.matrix_world.copy() for o in models]
    for i in range(4 if fn not in [plant,hub,iv] else 1):
        for o,m in zip(models,basis):o.matrix_world=Matrix.Rotation(-pi*i/2,4,'Z')@m
        sc.render.resolution_x=sc.render.resolution_y=int(span*1.5)
        camera.data.ortho_scale=span
        stem=output/(fn.__name__+str(i))
        sc.render.filepath=str(stem)+'.png'
        bpy.ops.render.render(write_still=True)
        with Image.open(sc.render.filepath) as im:im.save(str(stem)+'.webp',quality=91)
        Path(sc.render.filepath).unlink()
    for o in models:bpy.data.objects.remove(o,do_unlink=True)

