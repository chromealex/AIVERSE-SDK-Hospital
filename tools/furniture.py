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
sc.cycles.samples=20
sc.render.threads_mode="FIXED"
sc.render.threads=10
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
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.39
bpy.ops.object.camera_add()
camera=sc.camera=bpy.context.object
camera.data.type='ORTHO'
camera.data.clip_end=5000
def point(o,xyz):
    o.location=xyz
    o.rotation_euler=(-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
# Floor coordinates use positive y towards the bottom of the plan.
point(camera,(-95,-723,684))
for xyz,power,size,color in [((350,180,520),6600000,185,(1,.89,.72)),((-300,-350,360),1300000,300,(.92,.96,1))]:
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
    if col in ('d6ccbd',oak,'dbc6ad','c8bcaf','f6ead9','71ada4','9fad95'):
        nodes=m.node_tree.nodes
        link=m.node_tree.links.new
        grain=nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value=165 if col=='d6ccbd' else 48
        grain.inputs['Detail'].default_value=3
        coords=nodes.new('ShaderNodeTexCoord')
        stretch=nodes.new('ShaderNodeVectorMath')
        stretch.operation='MULTIPLY'
        stretch.inputs[1].default_value=(1,1,.085) if col in (oak,'dbc6ad') else (1,1,1)
        link(coords.outputs['Generated'],stretch.inputs[0])
        link(stretch.outputs[0],grain.inputs['Vector'])
        bump=nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.24
        bump.inputs['Distance'].default_value=.012
        link(grain.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],bs.inputs['Normal'])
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
# Curves and sewn soft goods use centimetres, positive Y towards the visitor.
def mesh(name,vertices,faces,c,smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata([(x,-y,z) for x,y,z in vertices],[],[tuple(reversed(f)) for f in faces])
    data.update()
    obj=bpy.data.objects.new(name,data)
    sc.collection.objects.link(obj)
    data.materials.append(mat(c))
    for face in data.polygons:face.use_smooth=smooth
    return obj

def tube(points,r,c,closed=False):
    data=bpy.data.curves.new('Bent tube','CURVE')
    data.dimensions='3D';data.bevel_depth=r;data.bevel_resolution=3
    spline=data.splines.new('POLY')
    spline.points.add(len(points)-1)
    for p,(x,y,z) in zip(spline.points,points):p.co=(x,-y,z,1)
    spline.use_cyclic_u=closed
    obj=bpy.data.objects.new('Piping',data);sc.collection.objects.link(obj)
    data.materials.append(mat(c))
    return obj

def panel(x,y,z,w,d,h,r,c,bevel=1):
    # True radius in plan and a much smaller fillet on the counter edge.
    points=[]
    for dx,dy,angle in [(1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)]:
        for j in range(13):
            a=radians(angle+j*7.5)
            points.append((x+dx*(w/2-r)+r*cos(a),y+dy*(d/2-r)+r*sin(a)))
    count=len(points)
    faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
    for i in range(count):
        j=(i+1)%count;faces.append((i,j,j+count,i+count))
    obj=mesh('Solid surface',[(a,b,z+dz) for dz in (-h/2,h/2) for a,b in points],faces,c)
    mod=obj.modifiers.new('Edge polish','BEVEL');mod.width=bevel;mod.segments=3
    obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return obj

def cloth(x,y,z,w,d,h,c,pillow=False,slope=0):
    vertices=[];faces=[];m=54;n=44
    def pos(i,j,top):
        u=2*i/m-1;v=2*j/n-1
        edge=(1-u**2)*(1-v**2)
        X=x+u*w/2*(1-.055*v**8)+.47*sin(12*v)
        Y=y+v*d/2*(1-.07*u**8)+.45*sin(11*u+v*4)
        if pillow:
            H=h*(.10+.93*max(0,edge)**.54)
            wrinkles=(sin(21*u+8*v)+sin(46*u-3*v))*.6*(v**8+u**8)
        else:
            H=h*(.08+.92*max(0,edge)**.19)
            wrinkles=(.75*sin(18*v+u*2)+.48*sin(32*v-u*3)+.32*sin(47*u+v*7))*(.3+.7*u*u)
        return X,Y,z-slope*v+(H+wrinkles if top else -H*.35)
    for top in (True,False):
        off=len(vertices)
        for j in range(n+1):
            for i in range(m+1):
                vertices.append(pos(i,j,top))
                k=off+j*(m+1)+i
                if i<m and j<n:
                    f=(k,k+1,k+m+2,k+m+1);faces.append(f if top else f[::-1])
    ring=[*range(m)]+[m+j*(m+1) for j in range(n)]+[n*(m+1)+i for i in range(m,0,-1)]+[j*(m+1) for j in range(n,0,-1)]
    for i,k in enumerate(ring):
        l=ring[(i+1)%len(ring)];faces.append((k,k+off,l+off,l))
    mesh('Pillow' if pillow else 'Turned linen',vertices,faces,c,True)
    tube([vertices[i] for i in ring],.55,c,True)

def flowers(x,y,z,s=1):
    cyl(x,y,z+7*s,15*s,14*s,'e3dcca',1.5*s)
    for j in range(9):
        a=j*2.4;dx=8*s*cos(a);dy=8*s*sin(a);zt=z+(22+j%4*3)*s
        tube([(x,y,z+11*s),(x+dx,y+dy,zt)],.45*s,'3b6737')
        b(x+dx,y+dy,zt-5*s,9*s,5*s,9*s,'4d753a',0,'sphere',(35,j*17,0))
        for k in range(6):
            b(x+dx+cos(k*1.05)*3*s,y+dy+sin(k*1.05)*3*s,zt+(k%2)*s,6*s,5*s,6*s,'fff8de',0,'sphere')
        b(x+dx,y+dy,zt+2*s,4*s,4*s,4*s,'dfc685',0,'sphere')

def plant(x=0,y=0,z=0,s=1):
    cyl(x,y,z+24*s,37*s,48*s,ivory,3*s)
    cyl(x,y,z+48*s,33*s,2*s,'463428')
    rng=random.Random(204)
    for i in range(25):
        a=i*2.4;length=rng.uniform(29,77)*s;spread=rng.uniform(8,21)*s
        def pt(t,drift=0,fold=0):
            r=spread*(.15+.97*t)
            return x+r*cos(a)+drift*sin(a),y+r*sin(a)-drift*cos(a),z+47*s+length*(1.4*t-.43*t*t)+fold
        tube([pt(t/10) for t in range(11)],.57*s,'567240')
        for start in [.34,.62,.81]:
            vertices=[];faces=[]
            for k in range(10):
                u=k/9
                for j in (-1,0,1):
                    vertices.append(pt(start+u*.32,5*s*j*sin(pi*u)**.6,(8*sin(pi*u)-abs(j)*2)*s))
                if k:
                    for m in (0,1):
                        q=(k-1)*3+m;faces.append((q,q+1,q+4,q+3))
            mesh('Leaf',vertices,faces,rng.choice(['47783f','608333','7c984c','356332']),True)

def bed():
    for x in (-43,43):
        for y in (-86,86):
            cyl(x,y,9,18,7,coal,2,(0,90,0))
            for shift in (-4,4):cyl(x+shift,y,9,11,1.5,steel,.7,(0,90,0))
            cyl(x,y,18,7,13,steel)
            b(x,y+3,18,11,16,3,iron,1)
        for y in (-60,60):
            b(x,y,36,6,8,34,steel,1,rot=(25,0,0))
        b(x,0,24,9,183,6,iron,2)
        for y in (-49,47):
            for j in (-37,37):cyl(x*1.26,y+j,65,3.5,29,steel)
            b(x*1.26,y,68,4,79,17,ivory,1.9)
            b(x*1.26,y,81,5,81,4,steel,1.8)
            b(x*1.26,y,79,4,77,3,'e6e2d8',1)
    b(0,0,47,108,205,7,iron,3)
    b(0,0,52,109,206,5,ivory,2)
    b(0,0,62,100,197,20,'e9e6e2',8)
    cloth(0,-49,74,101,106,9,'fffefd',slope=8)
    cloth(-1,-74,89,77,47,15,'faf8f6',True,8)
    cloth(0,34,71,105,128,11,'71ada4')
    cloth(0,-22,78,105,18,5,'a0cfc4')
    for y in (-104,104):
        b(0,y,65,110,7,30,ivory,3)
        for sign in (-1,1):
            b(sign*50,y,84,10,7,17,ivory,3)
            b(sign*43,y,55,9,9,25,steel,2)
        tube([(-51,y,85),(-48,y,91),(-43,y,93),(43,y,93),(48,y,91),(51,y,85)],3.8,ivory)
        b(0,y*1.034,67,78,1.9,17,'b6c6c3',.85)
        b(0,y*1.05,67,35,2,11,'45737c',.9)
        for x in (-10,0,10):b(x,y*1.065,67,5,1,3,linen)
        for x in (-43,43):b(x,y*1.044,67,5,1,10,'6e938a',.45)
def chair():
    for x in (-30,30):
        for y in (-29,29):
            cyl(x,y,15,4.8,29,'977343',1,(y*.2,x*.18,0))
        b(x*1.17,0,46,14,80,44,'819680',6.8)
        b(x*1.17,0,65,15,78,11,'98aa91',5.2)
    b(0,0,31,75,74,18,'7d917a',7)
    b(0,4,43,61,66,19,'9fad95',8.8)
    b(0,-31,66,75,19,74,'8fa48c',9,rot=(7,0,0))
    b(0,-21,72,59,14,53,'9eaf97',6.8,rot=(9,0,0))
def stand():
    for i in range(3):
        a=i*2*pi/3
        tube([(19*cos(a),19*sin(a),1),(12*cos(a),12*sin(a),45)],1.8,'a47e57')
    cyl(0,0,46,46,4,oak,1.7)
    for j,col in enumerate(['526b77','f9f2dc','436375','f9f2dc','7795a7']):
        b(1,-1,48.3+j*.55,20,27,.53,col,.15,rot=(0,0,-16))
    b(1,-7,51,16,3,.3,linen,rot=(0,0,-16))
    b(-1,1,51,12,9,.3,'dbe1e3',rot=(0,0,-16))
def picture():
    b(0,0,0,4,85,68,'a78060',.9)
    b(-2,0,0,1,80,63,'f8eee2')
    b(-3,0,0,1,68,52,'a4cad3')
    for j,c in enumerate(['bbc897','7b9e78','42786e']):
        for i in range(34):
            h=22-6*j+6*sin(i/7+j*2)
            b(-4-j,i*2-33,h/2-26,1,2.05,h,c)
def table():
    b(0,0,34,55,51,63,'cbbb9f',2)
    b(0,0,67,58,54,5,'f0e2ce',1)
    for z,h in [(25,37),(54,18)]:
        b(0,26,z,52,3,h,'f1e8d9',1)
        b(0,29,z+4,19,3,2,iron,.8)
    flowers(-4,0,70,1.15)
    cyl(18,4,76,9,13,'738671',1)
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
def desk(title='Пост медсестры'):
    # Curved reception millwork: recessed toe, illuminated reveal, fascia and cap.
    for z,w,d,h,r,c in [(6,496,64,12,29,'5c685d'),(50,506,70,83,33,'9aa58e'),
                         (94,508,72,7,34,'d4c6b0'),(99,511,75,6,35,'f6ead9')]:
        panel(0,56,z,w,d,h,r,c)
    for x in (-218,218):
        panel(x,-24,48,69,176,89,27,'9aa58e')
        panel(x,-24,95,72,179,8,29,'f6ead9')
    b(0,91,55,390,3.5,73,'e6d6c0',1.5)
    b(0,92,20,389,2,4,'fff5bd',.9)
    luminous=mat('fff5bd').node_tree.nodes['Principled BSDF']
    luminous.inputs['Emission Color'].default_value=(1,.84,.52,1)
    luminous.inputs['Emission Strength'].default_value=4.2
    b(-109,94,57,30,3,30,'255544',1)
    b(-109,96,57,21,1,6,linen);b(-109,96,57,6,1,21,linen)
    bpy.ops.object.text_add(location=(-80,-95,46),rotation=(pi/2,0,0))
    text=bpy.context.object
    text.data.font=bpy.data.fonts.load(str(Path(os.environ['ENGINE'])/'engine/assets/fonts/ui.ttf'))
    text.data.body=title;text.data.size=33;text.data.extrude=.5;text.data.materials.append(mat('23443b'))
    for x in [-92,92]:
        cyl(x,-30,21,8,42,iron);b(x,-29,45,56,52,12,'859781',5)
        b(x,-56,71,56,12,57,'869c82',5.8,rot=(6,0,0))
        for off in [-28,28]:b(x+off,-28,61,5,39,5,iron,1)
        b(x,55,104,30,19,4,iron,1);cyl(x,55,118,5,30,iron)
        b(x,55,134,65,7,40,'232729',3)
        b(x,59,134,26,4,16,'41464c',1)
        b(x,50,134,61,2,36,'6b8a90',.7)
        b(x,32,104,43,14,2,coal,.8)
        for k in range(4):b(x,27+k*3,105,40,1,.7,'697071')
        b(x-47,55,108,20,23,10,ivory,3)
        cyl(x+48,57,111,11,19,steel)
        for j in range(5):cyl(x+46+j,57,122,1.2,19,coal,.3,(j*3,j*4-9,0))
    # Filing credenza, printer and work surface inside the open back.
    for x in (-72,0,72):
        b(x,-104,42,71,46,83,'d5c8b2',1)
        for j in range(3):
            b(x,-80,16+j*26,69,2,25,'e4daca',.9);b(x,-78,22+j*26,17,2,2,iron,.5)
    b(0,-104,85,218,49,5,ivory,2)
    b(79,-105,105,51,40,34,'c5bcaf',3)
    b(79,-86,110,45,6,7,coal,2)
    flowers(-20,-105,88,1.2)
    for i in range(5):
        b(-222+i*8,-68,124,7,27,50,['68757c','eee5d7','b7a895'][i%3],1)
        b(-222+i*8,-54,133,5,1,12,linen)
    plant(-167,56,102,.43);plant(194,51,102,.61)
    for i in range(3):
        pts=[(190+i*9+3*sin(t*.5),55+min(t*5,40),112-max(0,t-8)*(4+i)) for t in range(21)]
        tube(pts,.65,'436134')
        for j,(x,y,z) in enumerate(pts[4:]):
            b(x+4*cos(j*3),y,z,9,4,12,'517337',0,'sphere',(15,j*38,45))
def window():
    b(0,-7,96,180,14,192,'dccdbc',1)
    b(0,1,115,170,4,139,'c8dab9')
    glass=mat('c8dab9').node_tree.nodes['Principled BSDF']
    glass.inputs['Emission Color'].default_value=(.95,1,.72,1)
    glass.inputs['Emission Strength'].default_value=1.15
    # Foliage in the reveal, warm glazing and slats with lift cords.
    rng=random.Random(61)
    for _ in range(195):
        x=rng.uniform(-81,81);z=rng.uniform(55,174)
        b(x,3,z,rng.uniform(3,12),2,rng.uniform(3,13),rng.choice(['798e53','a6b763','d3d793','728841','b1c580','e6e9bd','849963']),0,'sphere')
    for x in [-84,-42,0,42,84]:
        b(x,6,116,5 if x%84 else 8,8,142,'f4ebdc',.8)
    for z in [46,112,183]:
        b(0,6,z,176,9,6,'fff5de',.8)
    b(0,13,45,184,27,6,'ffeed9',1)
    for j in range(12):b(0,11,184-j*3.4,169,7,1.7,'e5d5b9',.5,rot=(-20,0,0))
    for x in [-72,-13,13,72]:cyl(x,14,165,.65,44,'b49e83')
    plant(45,15,49,.38)
def door():
    for x in (-52,52):b(x,0,65,8,16,130,'baa185',1)
    b(0,0,129,112,17,9,'ccb497',1)
    before=set(sc.objects)
    b(-44,0,61,87,5,122,'889782',2)
    b(-44,3,86,30,2,52,'efdfc7',.8)
    b(-44,4,86,24,1,46,'c4cfc6')
    cyl(-75,4,50,8,3,steel,1,(90,0,0))
    b(-67,7,50,18,3,3,steel,1)
    bpy.context.view_layer.update()
    for o in set(sc.objects)-before:
        o.matrix_world=Matrix.Translation((49,0,0))@Matrix.Rotation(radians(58),4,'Z')@o.matrix_world
def rail():
    b(0,0,0,178,10,18,'738580',2)
    b(0,6,0,174,4,12,'c7c4b4',1)
    for i in range(13):
        x=-78+i*13
        b(x,9,0,10,2,9,ivory,.6)
        cyl(x,11,0,6,3,['538b85','a75241','787773','727668'][i%4],.7,(90,0,0))
    for x in [-61,52]:tube([(x,10,0),(x,14,-22),(x+4,12,-34),(x+9,12,-34),(x+14,10,-4)],.85,iron)
    b(0,0,34,98,9,9,'d4c9b5',1.5);b(0,6,34,93,6,5,'fff5bd',1.5)
def reception():
    desk('Регистрация')
def stairs():
    for i in range(10):
        h=15*(i+1)
        b(0,126-i*28,h/2,148,28,h,'ccc7ba',.4)
        b(0,138-i*28,h,148,4,2,'656e70',.3)
    for x in (-71,71):
        for i in (0,3,6,9):
            cyl(x,126-i*28,15*(i+1)+40,4,80,steel)
        tube([(x,126,95),(x,-126,230)],3.5,steel)
def lift():
    b(0,0,92,220,22,184,'67737b',1)
    for x in (-41,41):
        b(x,13,84,80,7,168,'bbc6ca',1)
        b(x,17,78,80,1,8,teal)
    b(0,14,176,35,4,11,coal,1)
    b(0,17,176,4,2,8,teal)
    b(98,14,89,13,4,29,iron,1)
    for z in [83,95]:cyl(98,17,z,6,2,linen,.5,(90,0,0))
    b(0,19,2,172,20,4,iron)

def scanner():
    panel(0,-89,14,212,104,28,18,'67757b')
    b(0,-89,61,189,92,88,ivory,13)
    for y,r,t,c in [(-90,71,29,ivory),(-74,72,28,ivory),(-61,72,25,linen),(-43,66,8,teal),(-37,56,5,'61767b')]:
        tube([(r*cos(i*pi/40),y,109+r*sin(i*pi/40)) for i in range(80)],t,c,True)
    for x in [-78,78]:
        b(x,-35,111,21,9,26,iron,3)
        b(x,-30,116,16,2,11,'b8ece8',1)
    panel(0,59,9,74,164,16,10,iron)
    b(0,56,41,54,110,62,ivory,8)
    panel(0,43,76,68,214,13,12,'eff1e9')
    panel(0,43,85,60,208,6,9,'80b6bd')
    b(0,-27,93,40,45,11,linen,5)
def therapy():
    for x in (-42,42):
        tube([(x,-96,7),(x,-90,104),(x,90,104),(x,96,7)],3.5,steel)
        for y in (-72,72):
            cyl(x,y,52,7,99,steel)
            cyl(x,y,4,23,7,coal,2)
    panel(0,0,4,108,208,7,6,'99b6a7')
    for y in range(-80,90,20):b(0,y,8,80,1,1,'d9ded3')
def entrance():
    for x in [-107,-54,54,107]:
        b(x,0,83,6,14,166,steel,1)
    for x in [-80,80]:
        b(x,0,78,49,6,153,'91bfc4',2)
        b(x,4,78,50,2,11,teal)
    b(0,0,163,220,16,20,coal,2)
    for i in [-1,1]:
        b(i*21,10,163,31,2,5,linen,.8,rot=(0,i*26,0))
    panel(0,44,3,188,87,6,7,'486662')
    for i in [-1,1]:
        b(i*13,42,6.6,32,5,1,linen,.2,rot=(0,0,-i*32))

def sanitary():
    # Compact pair of fixtures against the plumbing wall. Units are cm.
    b(-36,-23,45,39,17,75,ivory,5)
    b(-36,-23,83,41,19,5,linen,2)
    b(-36,6,20,32,42,39,ivory,9)
    b(-36,7,35,41,53,21,linen,9,'sphere')
    b(-36,7,44,31,41,4,'a9bfbd',1,'sphere')
    tube([(-36+18*cos(i*pi/24),7+23*sin(i*pi/24),45) for i in range(48)],3,linen,True)
    b(35,-10,43,56,42,80,'a0b5a5',3)
    panel(35,-10,85,62,46,7,8,linen)
    b(35,-7,89,45,28,4,'bed0ce',1,'sphere')
    cyl(35,-7,91,5,1,iron)
    tube([(35,-28,87),(35,-28,104),(35,-16,104),(35,-16,100)],2,steel)
    b(35,-32,134,57,3,65,steel,1)
    b(35,-30,134,52,1,60,'b7d4dc')
def hub():
    cyl(0,0,3,25,6,ivory,2);cyl(0,0,6,20,5,linen,2);cyl(0,0,9,7,2,green)
    for i in range(18):cyl(8*cos(i*.349),8*sin(i*.349),9,1.3,1,iron)
if __name__=='__main__':
    for fn,span in [(lift,380),(stairs,490),(scanner,425),(therapy,290),(entrance,360),(reception,660),(sanitary,235),(desk,660),(bed,320),(chair,235),(table,200),(wheelchair,240),(plant,270),(cabinet,390),(iv,360),(hub,48),(door,260),(window,330),(rail,210),(stand,140),(picture,200)]:
        if os.environ.get('MODEL') and fn.__name__ not in os.environ['MODEL'].split(','):continue
        before=set(sc.objects);fn()
        models=list(set(sc.objects)-before)
        bpy.context.view_layer.update()
        basis=[o.matrix_world.copy() for o in models]
        if fn==chair:
            basis=[Matrix.Rotation(radians(54),4,'Z')@m for m in basis]
        for i in range(4 if fn not in [plant,hub,iv,window,rail,door,picture] else 1):
            for o,m in zip(models,basis):o.matrix_world=Matrix.Rotation(-pi*i/2,4,'Z')@m
            sc.render.resolution_x=sc.render.resolution_y=max(240,int(span*1.65))
            camera.data.ortho_scale=span
            stem=output/(fn.__name__+str(i))
            sc.render.filepath=str(stem)+'.png'
            bpy.ops.render.render(write_still=True)
            with Image.open(sc.render.filepath) as im:im.save(str(stem)+'.webp',quality=91)
            Path(sc.render.filepath).unlink()
        for o in models:bpy.data.objects.remove(o,do_unlink=True)
