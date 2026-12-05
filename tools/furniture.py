"""Rebuild the orthographic catalogue from the editable models with bpy 4.3 and Pillow."""
from pathlib import Path
from math import sin, cos, pi, radians
import random
import os
import bpy
from mathutils import Vector, Matrix
from PIL import Image
from functools import lru_cache
import signs as signage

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
# Scene signage is a textured quad, never text geometry. The exporter maps the
# quad into the shared sign atlas by its HospitalSign:<key> material.
used_signs={}
def sign_quad(spec,x,y,z,w,h):
    used_signs[spec['key']]=spec
    name=signage.MATERIAL_PREFIX+spec['key']
    data=bpy.data.meshes.new(name)
    # Kit y is towards the visitor (Blender -Y); the quad faces the visitor.
    data.from_pydata([(x-w/2,-y,z-h/2),(x+w/2,-y,z-h/2),(x+w/2,-y,z+h/2),(x-w/2,-y,z+h/2)],[],[(0,1,2,3)])
    uv=data.uv_layers.new(name='UVMap')
    for loop,(u,v) in zip(data.loops,[(0,0),(1,0),(1,1),(0,1)]):uv.data[loop.index].uv=(u,v)
    data.update()
    obj=bpy.data.objects.new(name,data)
    sc.collection.objects.link(obj)
    material=bpy.data.materials.get(name)
    if material is None:
        material=bpy.data.materials.new(name)
        material.use_nodes=True
        bs=material.node_tree.nodes['Principled BSDF']
        bs.inputs['Base Color'].default_value=(1,1,1,1);bs.inputs['Roughness'].default_value=.6
    data.materials.append(material)
    return obj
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
            cyl(x,y,14.554,4.8,29,'977343',1,(y*.2,x*.18,0))
        b(x*1.17,0,46,14,80,44,'819680',6.8)
        b(x*1.17,0,65,15,78,11,'98aa91',5.2)
    b(0,0,31,75,74,18,'7d917a',7)
    b(0,4,43,61,66,19,'9fad95',8.8)
    b(0,-31,66,75,19,74,'8fa48c',9,rot=(7,0,0))
    b(0,-21,72,59,14,53,'9eaf97',6.8,rot=(9,0,0))
def stand():
    for i in range(3):
        a=i*2*pi/3
        tube([(19*cos(a),19*sin(a),.27),(12*cos(a),12*sin(a),45)],1.8,'a47e57')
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
    b(0,0,32.75,55,51,65.5,'cbbb9f',2)
    b(0,0,67,58,54,5,'f0e2ce',1)
    for z,h in [(25,37),(54,18)]:
        b(0,26,z,52,3,h,'f1e8d9',1)
        b(0,29,z+4,19,3,2,iron,.8)
    flowers(-4,0,69.5,1.15)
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
        cyl(20*cos(a),20*sin(a),4.25,7,8.5,coal)
    cyl(0,0,99,3,185,steel)
    b(0,0,189,43,3,3,steel,1)
    b(0,3,103,21,14,24,ivory,2);b(0,11,105,15,2,11,'3e6575')
    for x in [-15,15]:
        b(x,0,167,13,6,30,'c3dfed',2)
        b(x,4,168,11,1,12,linen)
        cyl(x,0,125,1,58,steel)
def car():
    # Parked compact car for garage decks: rounded body, tinted cabin, roof, wheels and lamps. Length along Y.
    paint='71808c'
    panel(0,0,50,178,440,40,34,paint,3)
    panel(0,-8,86,164,300,32,44,'26313a',2)
    panel(0,-8,105,152,236,6,40,paint,2)
    for x in (-82,82):
        for y in (-140,146):
            cyl(x,y,33,66,24,coal,2,(0,90,0))
            cyl(x*1.04,y,33,40,4,steel,1,(0,90,0))
    for x in (-58,58):
        b(x,-219,62,34,4,9,'fff1c9',1)
        b(x,219,62,34,4,9,'b23a33',1)
def wheelchair():
    for x in [-31,31]:
        for radius,c in [(31,coal),(28,steel)]:
            bpy.ops.mesh.primitive_torus_add(major_radius=radius,minor_radius=2,location=(x,12,33),rotation=(0,pi/2,0))
            bpy.context.object.data.materials.append(mat(c))
        for i in range(12):b(x,-12,33,1,1,58,steel,rot=(i*15,0,0))
        cyl(x,34,7,14,4,coal,1,(0,90,0))
        tube([(x,34,7),(x,27,18),(x,22,44)],1.6,steel)
        cyl(x,-33,56,3,97,iron);b(x,-36,105,5,20,5,coal,2)
        b(x,0,61,7,55,6,coal,2);b(x/1.7,42,16,21,21,3,iron,1)
        cyl(x*.8,28,32,3,38,steel)
    b(0,0,46,55,49,9,coal,3);b(0,-29,75,56,7,53,coal,3)
def desk(sign='nurse-station'):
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
    # English sign texture on the fascia; no modelled letters or cross.
    sign_quad(signage.sign(sign),13,93.6,55,270,67.5)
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
        b(x-47,55,107,20,23,10,ivory,3)
        cyl(x+48,57,111,11,19,steel)
        for j in range(5):cyl(x+46+j,57,122,1.2,19,coal,.3,(j*3,j*4-9,0))
    # Filing credenza, printer and work surface inside the open back.
    for x in (-72,0,72):
        b(x,-104,42,71,46,83,'d5c8b2',1)
        for j in range(3):
            b(x,-80,16+j*26,69,2,25,'e4daca',.9);b(x,-78,22+j*26,17,2,2,iron,.5)
    b(0,-104,85,218,49,5,'eee6d7',2)  # Dedicated worktop material for contact AO.
    b(79,-105,105,51,40,34,'c5bcaf',3)
    b(79,-86,110,45,6,7,coal,2)
    flowers(-20,-105,87.5,1.2)
    for i in range(5):
        b(-222+i*8,-68,124,7,27,50,['68757c','eee5d7','b7a895'][i%3],1)
        b(-222+i*8,-54,133,5,1,12,linen)
    plant(-167,56,102,.43);plant(194,51,102,.61)
    for i in range(3):
        pts=[(190+i*9+3*sin(t*.5),55+min(t*5,40),112-max(0,t-8)*(4+i)) for t in range(21)]
        tube(pts,.65,'436134')
        for j,(x,y,z) in enumerate(pts[4:]):
            b(x+4*cos(j*3),y,z,9,4,12,'517337',0,'sphere',(15,j*38,45))
def courtyard():
    """Shallow scenic relief behind the sash. Batch the foliage by finish."""
    rng=random.Random(61)
    layers={}
    def patch(points,depth,color):
        polygon=list(dict.fromkeys((max(-83,min(83,x)),depth,max(49,min(181,z))) for x,z in points))
        if len(polygon)<3:return
        verts,faces=layers.setdefault(color,([],[]))
        start=len(verts)
        verts.extend(polygon)
        faces.append(tuple(range(start,len(verts))))
    def crown(x,z,r,depth,color):
        # Clockwise in the XZ plane. The kit reverses winding on export.
        angles=[-j*pi/6 for j in range(12)]
        patch([(x+r*cos(a),z+.82*r*sin(a)) for a in angles],depth,color)

    for i,(base,tint) in enumerate([(126,'c3d1bd'),(107,'a5ba8b'),(82,'8ea675')]):
        for j in range(12):
            x=-82+15*j
            top=base+9*sin(.07*x+i)+rng.uniform(-5,5)
            patch([(x-12,48),(x-12,top),(x+12,top),(x+12,48)],3.06+i*.09+j*.004,tint)
            crown(x,top,17,3.11+i*.09+j*.003,tint)

    for trunk,side in [(-56,1),(62,-1)]:
        for i in range(6):
            x=trunk+side*(i*4-6)
            z=63+i*17
            patch([(x-2,z-18),(x+3,z+18),(x+5,z+18),(x+2,z-18)],3.38+i*.01,'8a8764')
            for sign in (-1,1):
                tx=x+sign*rng.uniform(13,34)
                tz=z+rng.uniform(12,25)
                patch([(x,z),(tx,tz),(tx+.7,tz),(x+1.8,z)],3.46+i*.01,'878366')
                for j in range(5):
                    cx=tx+rng.gauss(0,11)
                    cz=tz+rng.gauss(0,9)
                    if abs(cx)>84 or cz>178:continue
                    sun=cz>126 or rng.random()<.35
                    colors=('adb978','c5ce8a','d6dc94','e7e4ae') if sun else ('738d58','86a263','9fb96c','bac878')
                    depth=3.6+rng.random()*.68
                    crown(cx,cz,10,depth,colors[0])
                    for k in range(24):
                        dx=rng.gauss(0,6)
                        dz=rng.gauss(0,6)
                        lx,lz=cx+dx,cz+dz
                        if abs(lx)>81 or not 52<lz<178:continue
                        shade=max(0,min(3,int(1.5+dz*.16+rng.uniform(-1.4,1.4))))
                        crown(lx,lz,rng.uniform(1.2,4.4),depth+.018+k*.004,colors[shade])
    for color,(verts,faces) in layers.items():
        obj=mesh('Courtyard',verts,faces,color)
        bs=obj.data.materials[0].node_tree.nodes['Principled BSDF']
        bs.inputs['Emission Color'].default_value=bs.inputs['Base Color'].default_value
        bs.inputs['Emission Strength'].default_value=.65

def window():
    # Centred on the same axis as the wall. The sill and head are solid,
    # leaving the glazed part of the opening clear.
    b(0,0,17,180,14,58,'c8bcaf')
    b(0,0,188,180,14,16,'c8bcaf')
    b(0,0,196.25,180,14.8,1.8,'e1d8d3')
    for side in (-1,1):
        b(0,side*7.4,7.5,180,1.8,17,'91977d')
        b(side*86,0,115,12,19,146,'f4ebdc',.65)
    b(0,1,115,170,4,139,'c8dab9')
    glass=mat('c8dab9').node_tree.nodes['Principled BSDF']
    glass.inputs['Emission Color'].default_value=(.95,1,.72,1)
    glass.inputs['Emission Strength'].default_value=1.15
    courtyard()
    for x in [-42,0,42]:
        b(x,6,116,5,8,142,'f4ebdc',.8)
    for z in [46,112,183]:
        b(0,6,z,182,9,6,'fff5de',.8)
    b(0,9,45,186,34,6,'ffeed9',1)
    for j in range(8):b(0,11,184-j*3.4,169,7,1.7,'e5d5b9',.5,rot=(-20,0,0))
    for x in [-72,-13,13,72]:cyl(x,14,171,.65,30,'b49e83')
    plant(45,15,48,.38)
def glazing(x,z,w,h):
    # One optical surface so a sightline is tinted only once in either direction.
    color='95c9d3'
    glass=mat(color)
    glass.use_backface_culling=False
    glass.surface_render_method='BLENDED'
    bs=glass.node_tree.nodes['Principled BSDF']
    bs.inputs['Alpha'].default_value=.27
    bs.inputs['Roughness'].default_value=.10
    bs.inputs['IOR'].default_value=1.52
    mesh('Vision glass',[(x+i*w/2,0,z+j*h/2) for i,j in
         [(-1,-1),(1,-1),(1,1),(-1,1)]],[(0,1,2,3)],color)

def door():
    for x in (-53,53):b(x,0,64,10,19,130,'baa185',.65)
    b(0,0,.1,111,16,.6,'b9ad9d')
    b(0,0,129,116,20,9,'ccb497',.65)
    before=set(sc.objects)
    # Leave a 34 x 58 cm through-opening in the leaf, including the rebate.
    leaf='889782'
    for x in (-74.25,-13.75):
        b(x,0,61,26.5,5,122,leaf)
    b(-44,0,27.5,34,5,55,leaf)
    b(-44,0,117.5,34,5,9,leaf)
    for x in (-60,-28):b(x,0,84,3,6,58,'35494b')
    for z in (56,112):b(-44,0,z,30,6,3,'35494b')
    glazing(-44,84,30,54)
    for side in (-1,1):
        for x in (-61,-27):b(x,side*3,84,3,1.6,61,'efdfc7',.38)
        for z in (55,113):b(-44,side*3,z,31,1.6,3,'efdfc7',.38)
        cyl(-75,side*4,50,8,3,steel,1,(90,0,0))
        b(-67,side*7,50,18,3,3,steel,1)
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
    desk('reception')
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

# Decorative equipment for the teaching model. All dimensions are in cm.
def mri():
    panel(0,-78,14,230,174,28,16,iron)
    b(0,-78,46,197,164,67,'eceae6',12)
    for y in range(-144,1,24):
        tube([(76*cos(i*pi/40),y,111+76*sin(i*pi/40)) for i in range(80)],32,'eceae6',True)
    for y,r,t,c in [(16,79,26,linen),(36,74,12,'698ca7'),(43,58,5,'9fe3e2')]:
        tube([(r*cos(i*pi/40),y,111+r*sin(i*pi/40)) for i in range(80)],t,c,True)
    for x in (-91,91):
        b(x,31,99,19,11,34,iron,3)
        b(x,37,104,15,2,16,'96d2df',1)
    panel(0,110,9,77,122,16,10,iron)
    b(0,102,41,54,96,59,ivory,7)
    panel(0,70,72,72,210,12,10,linen)
    panel(0,70,81,61,210,6,8,'8ba8c2')
    for y in (15,21,27):
        tube([(25*cos(i*pi/24),y,83+22*sin(i*pi/24)) for i in range(25)],2,linen)

def xray():
    panel(0,0,6,285,143,12,8,'879397')
    b(-12,15,40,118,48,60,ivory,6)
    panel(-12,15,76,218,76,12,7,linen)
    panel(-12,15,84,209,70,5,6,'96bebe')
    b(113,-48,104,34,34,196,'d2dce0',4)
    b(113,-29,108,12,6,178,iron,1)
    b(63,-43,175,133,22,24,ivory,4)
    b(0,-15,174,20,67,20,steel,3)
    b(0,15,151,42,39,32,linen,6)
    b(0,36,153,29,3,18,'496b80',1)
    b(0,15,129,29,28,14,iron,2)
    for x in (-25,25): tube([(x,12,140),(x,35,140),(x,35,165),(x,12,165)],2,teal)

def couch():
    for x in (-72,72):
        b(x,0,6.5,25,68,13,iron,3)
        b(x,0,37,17,45,58,ivory,2)
    b(0,0,64,191,70,10,steel,3)
    b(27,0,75,140,74,14,'5b9f9a',6)
    b(-71,0,84,55,74,14,'5b9f9a',6,rot=(0,18,0))
    b(-78,0,96,31,55,9,linen,4,rot=(0,18,0))
    cyl(94,0,56,12,62,linen,2,(90,0,0))

def counter(tint):
    for x in (-90,0,90):
        b(x,0,44.25,89,80,88.5,tint,2)
        for z in (24,53,75):
            b(x,41,z,85,2,19,tint,1)
            b(x,44,z+5,26,3,2,steel,1)
    panel(0,0,92,278,94,7,5,'d9e2e1')

def labbench():
    counter('7b9baf')
    b(-64,-6,124.75,111,64,58.5,linen,5)
    b(-64,-6,155,109,62,6,'566879',2)
    b(-64,27,127,94,3,16,iron,1)
    for x in (-100,-83,-66,-49):b(x,29,129,9,2,4,'85dcd1',.5)
    b(74,-22,122,8,10,54,steel,1)
    b(74,-20,147,67,9,42,coal,3)
    b(74,-15,147,61,2,36,'577f94',1)
    for z in (138,146,154):
        b(66,-13,z,38,1,2,'a8dadb')
    b(74,18,97.75,55,19,4.5,coal,1)
    b(20,19,100,20,17,9,ivory,2)

def dispensary():
    b(0,-21,95,230,6,190,ivory,1)
    for x in (-112,0,112):b(x,0,95,5,45,190,ivory,1)
    for i in range(5):
        z=8+36*i
        b(0,0,z,229,48,4,'a0ada9',1)
        for j in range(10):
            x=(j%5)*21-98+112*(j//5)
            h=17+((i+j)%3)*5
            b(x,0,z+2+h/2,18,34,h,linen,1)
            b(x,17,z+8,17,1,6,[teal,'dc9b62','88a4c5','a6ba85'][(i+j//3)%4])
    b(0,0,189,230,49,5,ivory,1)

def treadmill():
    b(0,0,10.5,92,204,21,iron,5)
    b(0,2,21,70,180,6,coal,2)
    for x in (-43,43):
        tube([(x,-74,12),(x,-66,121),(x,12,104)],4,steel)
        b(x,0,24,6,177,5,ivory,1)
    b(0,-66,119,94,26,15,iron,4)
    b(0,-68,138,52,12,36,coal,3,rot=(-16,0,0))
    b(0,-61,139,46,3,29,'588ca1',1,rot=(-16,0,0))
    for x in (-20,0,20):cyl(x,-58,128,6,3,teal if x else 'de735b')

def galley():
    counter('abb6ba')
    for x in (-79,0):
        b(x,0,97,70,64,3,iron,2)
        b(x,0,99,60,54,3,'687d86',2)
        cyl(x,0,101,6,1,steel)
    tube([(-40,-36,96),(-40,-36,136),(-40,-7,136),(-40,-7,124)],2.5,steel)
    for i in range(7):cyl(87,4,98+i*2,40,3,linen,1)
    for y in (-28,27):b(87,y,98,76,3,4,steel,1)

def utility():
    b(0,0,95,177,77,190,'8f9ca3',4)
    for x in (-43,43):
        b(x,39,96,83,4,180,'c2cacc',2)
        b(x+29,43,94,5,5,34,coal,1)
        for i in range(8):b(x,42,21+i*5,55,2,2,iron)
        b(x,42,155,50,4,25,iron,1)
        for i in range(3):cyl(x-14+i*14,45,155,6,3,teal if i else 'ebb464',.5,(90,0,0))

# Colour references and limitations are documented in docs/valley.md.
walnut='6a442f'
cream='eae9e4'
plum='91637c'
def guest_seat(color):
    for x in (-30,30):
        for y in (-27,26):
            b(x,y,31,5,5,62,walnut,1)
        b(x,0,63,7,62,5,walnut,1.8)
        b(x,0,31,4,57,6,walnut,1)
    b(0,1,42,56,56,14,color,5)
    b(0,-27,66,56,12,58,color,5,rot=(-6,0,0))
    b(0,28,36,56,4,6,walnut,.8)
def visitor():
    guest_seat(cream)
def berry():
    guest_seat(plum)
def sofa():
    for x in (-88,88):
        for y in (-31,31):b(x,y,11,7,7,22,walnut,1)
    b(0,0,24,196,80,21,'a89c86',5)
    for x in (-90,90):
        b(x,0,47,16,82,47,'bdb49c',5)
        b(x,0,71,14,76,4,walnut,1.8)
    for x in (-55,0,55):
        b(x,7,42,54,64,16,'d9d7cd',5)
        b(x,-30,69,54,18,58,'d9d7cd',7,rot=(-8,0,0))
def dining():
    cyl(0,0,3.75,60,7.5,iron,2)
    cyl(0,0,40,11,70,steel)
    cyl(0,0,73,106,6,walnut,2)
    cyl(0,0,76,105,2,'d6b993',.7)
def coffee():
    for x in (-45,45):
        for y in (-21,21):b(x,y,21,5,5,42,walnut,.9)
    panel(0,0,12,93,46,4,4,walnut)
    panel(0,0,44,111,60,6,8,'97694e')
    b(-22,3,47.8,32,21,1.6,'517578',.3,rot=(0,0,8))
    b(-17,0,50,27,21,2,ivory,.3,rot=(0,0,-7))
def stool():
    for x in (-22,22):
        for y in (-20,20):cyl(x,y,22,3,44,iron)
        tube([(x,-20,35),(x,-22,59),(x,-27,86)],1.8,steel)
    b(0,0,45,50,48,7,walnut,3)
    b(0,-25,74,50,5,31,'987255',2,rot=(-7,0,0))
def swivel():
    for i in range(5):
        a=i*2*pi/5
        x,y=29*cos(a),29*sin(a)
        tube([(0,0,15),(x,y,8)],2.4,coal)
        cyl(x,y,4.5,9,5,iron,1,(0,90,0))
    cyl(0,0,27,9,33,steel,1)
    b(0,0,45,54,51,11,coal,4)
    b(0,-25,74,52,10,57,'394149',4,rot=(-7,0,0))
    for x in (-28,28):
        b(x,0,57,5,6,26,iron,1)
        b(x,0,70,7,33,5,coal,2)
def workdesk():
    for x in (-68,68):b(x,0,36,5,70,72,walnut,1)
    b(0,-31,45,136,5,50,'ae8e72',1)
    panel(0,0,75,152,76,6,5,'ab8461')
    b(-46,2,35.25,38,62,70.5,'87674e',1)
    for h in (22,43,64):b(-46,34,h,18,3,2,steel,.5)
    b(14,-14,80,29,20,4,iron,1);cyl(14,-14,91,5,21,iron)
    b(14,-14,110,61,6,38,coal,2)
    b(14,-10,110,56,2,33,'638598',.6)
    b(14,17,80,48,15,4,iron,1)
    b(51,17,80,7,11,4,coal,1,'sphere')
def meeting():
    for x in (-96,96):
        b(x,0,36.75,16,96,73.5,walnut,3)
    panel(0,0,75,310,124,7,29,'9a7351')
    for x in (-74,74):b(x,0,79,32,10,2,iron,.7)
def cafe():
    b(0,0,48.25,338,84,96.5,'333436',2)
    for i in range(24):b(-161+i*14,42,54,13.5,4,83,['696e70','75797b','666b70'][i%3],.6)
    panel(0,0,100,350,96,7,4,'34373a')
    b(0,0,130.75,99,52,54.5,'96918b',4)
    b(0,26,134,93,6,32,coal,2)
    for x in (-32,-10,12,34):
        cyl(x,30,133,10,5,steel,.7,(90,0,0))
    for x in (90,125):
        cyl(x,0,125,25,42,steel,2)
        cyl(x,0,148,25,6,coal,2)
        b(x,15,127,6,11,9,coal,1)
    for x in (-122,-96,-70):
        for z in range(108,131,5):cyl(x,8,z,13,10,linen,1)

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
            cyl(x,y,3.75,23,7.5,coal,2)
    panel(0,0,4,108,208,7,6,'99b6a7')
    for y in range(-80,90,20):b(0,y,8,80,1,1,'d9ded3')
def entrance():
    b(0,0,.1,221,16,.6,steel)
    for x in [-108,-54,54,108]:
        b(x,0,82,9 if abs(x)>100 else 6,19,166,steel,.65)
    for x in [-80,80]:
        glazing(x,78,48,152)
        for z in (3,152):b(x,0,z,48,8,5,steel,.45)
        for side in (-1,1):b(x,side*.6,78,48,1,11,teal)
    b(0,0,163,225,20,20,coal,1)
    for i in [-1,1]:
        b(i*21,10,163,31,2,5,linen,.8,rot=(0,i*26,0))
    panel(0,44,3,188,87,6,7,'486662')
    for i in [-1,1]:
        b(i*13,42,6.6,32,5,1,linen,.2,rot=(0,0,-i*32))

def sanitary():
    # Compact pair of fixtures against the plumbing wall. Units are cm.
    b(-36,-23,45,39,17,75,ivory,5)
    b(-36,-23,83,41,19,5,linen,2)
    b(-36,6,19.75,32,42,39.5,ivory,9)
    b(-36,7,35,41,53,21,linen,9,'sphere')
    b(-36,7,44,31,41,4,'a9bfbd',1,'sphere')
    tube([(-36+18*cos(i*pi/24),7+23*sin(i*pi/24),45) for i in range(48)],3,linen,True)
    b(35,-10,42.5,56,42,85,'a0b5a5',3)
    panel(35,-10,85,62,46,7,8,linen)
    b(35,-7,89,45,28,4,'bed0ce',1,'sphere')
    cyl(35,-7,91,5,1,iron)
    tube([(35,-28,87),(35,-28,104),(35,-16,104),(35,-16,100)],2,steel)
    b(35,-32,134,57,3,65,steel,1)
    b(35,-30,134,52,1,60,'b7d4dc')
def hub():
    cyl(0,0,3,25,6,ivory,2);cyl(0,0,6,20,5,linen,2);cyl(0,0,9,7,2,green)
    for i in range(18):cyl(8*cos(i*.349),8*sin(i*.349),9,1.3,1,iron)
def catalogue():
    for fn,span in [(sofa,300),(visitor,188),(berry,188),(dining,194),(coffee,165),(stool,164),(swivel,190),(workdesk,250),(meeting,390),(cafe,465),(mri,510),(xray,455),(couch,285),(labbench,420),(dispensary,430),(treadmill,320),(galley,400),(utility,400),(lift,380),(stairs,490),(scanner,425),(therapy,290),(entrance,360),(reception,660),(sanitary,235),(desk,660),(bed,320),(chair,235),(table,200),(wheelchair,240),(plant,270),(cabinet,390),(iv,360),(hub,48),(door,260),(window,330),(rail,210),(stand,140),(picture,200)]:
        if os.environ.get('MODEL') and fn.__name__ not in os.environ['MODEL'].split(','):continue
        before=set(sc.objects);fn()
        models=list(set(sc.objects)-before)
        bpy.context.view_layer.update()
        basis=[o.matrix_world.copy() for o in models]
        if fn==chair:
            basis=[Matrix.Rotation(radians(54),4,'Z')@m for m in basis]
        turns=2 if fn in (window,door) else 1 if fn in (plant,hub,iv,rail,picture) else 4
        for i in range(turns):
            for o,m in zip(models,basis):o.matrix_world=Matrix.Rotation(-pi*i/2,4,'Z')@m
            bpy.context.view_layer.update()
            yield fn.__name__+str(i), span, models
        for o in models:bpy.data.objects.remove(o,do_unlink=True)


if __name__=='__main__':
    for name,span,models in catalogue():
        sc.render.resolution_x=sc.render.resolution_y=max(240,int(span*1.65))
        camera.data.ortho_scale=span
        stem=output/name
        sc.render.filepath=str(stem)+'.png'
        bpy.ops.render.render(write_still=True)
        with Image.open(sc.render.filepath) as im:im.save(str(stem)+'.webp',quality=91)
        Path(sc.render.filepath).unlink()
