"""Probe exported wall/trim contacts in metres. Pass mini, lower and main project roots."""
import json
from pathlib import Path
import struct
import sys

examples = Path(__file__).resolve().parents[1] / 'examples'


def geometry(path):
    data = path.read_bytes()
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+size])

    def values(index, fmt):
        a = doc['accessors'][index]
        v = doc['bufferViews'][a['bufferView']]
        start = 28 + size + v['byteOffset']
        return list(struct.iter_unpack(fmt, data[start:start+v['byteLength']]))

    for prim in doc['meshes'][0]['primitives']:
        color = doc['materials'][prim['material']].get('name')
        if color not in {'c8bcaf','54696a','ba9e6e','d6ccbd','998e83','b3704a',
                         'baa185','b9ad9d','b0b9bc','f4ebdc','91977d'}:
            continue
        vertices = values(prim['attributes']['POSITION'], '<3f')
        indices = values(prim['indices'], '<I')
        yield color, vertices, [vertices[i] for i, in indices]


def crossings(triangles, axis, height, depth):
    # Intersect each triangle with the line parallel to the wall at this height and depth.
    hits = []
    for i in range(0,len(triangles),3):
        a,b,c = triangles[i:i+3]
        u,v = b[1]-a[1], c[1]-a[1]
        j,k = b[2-axis]-a[2-axis], c[2-axis]-a[2-axis]
        det = u*k-v*j
        if abs(det)<1e-11:
            continue
        h,d = height-a[1],depth-a[2-axis]
        s,t = (h*k-v*d)/det,(u*d-h*j)/det
        if min(s,t,1-s-t)>=-1e-6:
            hits.append(a[axis]+s*(b[axis]-a[axis])+t*(c[axis]-a[axis]))
    return hits


def check(root, example, level):
    plan = json.loads((examples / (example+'.json')).read_text())
    items = [o for o in plan['items'] if o.get('level',1)==level]
    types = json.loads((root/'rules.json').read_text())['types']
    entities = json.loads((root/'maps/floor.json').read_text())['entities']
    models = {types[e['type']]['name']:(e['pos'],root/types[e['type']]['view']['model']) for e in entities}
    walls = []
    for name, ((x,z),path) in models.items():
        if '.Wall' not in name:
            continue
        for color,verts,_ in geometry(path):
            if color not in {'c8bcaf','54696a','ba9e6e'}:
                continue
            xs,ys,zs = zip(*verts)
            assert min(ys)<=.021, (name,'exposed slab edge',min(ys))
            walls.append((x+min(xs),z+min(zs),x+max(xs),z+max(zs),max(ys)))
    assert walls
    # Walk each perimeter as intervals. A seam can sit halfway down a
    # straight run, well outside the corner and frame sampling points.
    def covered(start,end,ranges,code):
        tip=start
        for lo,hi in sorted(ranges):
            if lo>tip+.0001:break
            tip=max(tip,hi)
        assert tip>=end-.0001,(code,'wall gap',tip,end)

    count = 0
    for o in items:
        code = o['code']
        if o['kind']=='room':
            (cx,cz),path = models[code+'.Floor']
            x0,x1=cx-o['w']/200,cx+o['w']/200
            z0,z1=cz-o['d']/200,cz+o['d']/200
            for vertical,lines,start,end in [(False,(z0,z1),x0,x1),(True,(x0,x1),z0,z1)]:
                for line in lines:
                    ranges=[]
                    for l,t,r,b,top in walls:
                        if vertical and l<=line-.069 and r>=line+.069:ranges.append((t,b))
                        if not vertical and t<=line-.069 and b>=line+.069:ranges.append((l,r))
                    for aperture in items:
                        if aperture['kind'] not in ('window','door','entrance'):continue
                        size=aperture['d' if vertical else 'w']/200
                        x,z=models[aperture['code']][0]
                        mid,across=(z,x) if vertical else (x,z)
                        if size and abs(across-line)<.0001:ranges.append((mid-size,mid+size))
                    covered(start,end,ranges,code)
            _,verts,_ = next(g for g in geometry(path) if g[0] in {'d6ccbd','998e83','b3704a'})
            for sx in (-1,1):
                for sz in (-1,1):
                    assert any(abs(x-sx*o['w']/200)<.0001 and abs(z-sz*o['d']/200)<.0001
                               and abs(y-.14)<.0001 for x,y,z in verts),(code,'slab edge')
        if o['kind'] not in {'window','door','entrance'}:
            continue
        (x,z),path = models[code]
        meshes = {m:t for m,_,t in geometry(path)}
        axis = 0 if o['w'] else 2
        half = (o['w'] or o['d'])/200
        window = o['kind']=='window'
        frame = {'door':'baa185','window':'f4ebdc','entrance':'b0b9bc'}[o['kind']]
        for offset in (-.063,.001,.063):
            for h in ([.23,.64,1.24,1.85,2.04] if window else [.18,.81,1.37]):
                material = 'c8bcaf' if window and (h<.6 or h>1.94) else frame
                hits = crossings(meshes[material],axis,h,offset)
                assert hits and min(hits)<=-half+.0001 and max(hits)>=half-.0001,(code,h,offset,hits)
                for sign in (-1,1):
                    a,b = sign*(half+.0005),offset
                    px,pz = (x+a,z+b) if axis==0 else (x+b,z+a)
                    assert any(l<=px<=r and t<=pz<=bottom and top>=h for l,t,r,bottom,top in walls), (code,'wall',h,offset,sign)
            if not window:
                threshold = meshes['b9ad9d' if o['kind']=='door' else 'b0b9bc']
                hits = crossings(threshold,axis,.142,offset)
                assert hits and min(hits)<=-half and max(hits)>=half,(code,'threshold')
        count += 1
    print(example,level,len(walls),'wall runs,',count,'frames checked at both edges and three depths')


if __name__ == '__main__':
    assert len(sys.argv)==4,'Pass mini, lower and main projects'
    for root,(name,level) in zip(sys.argv[1:],[('mini',1),('valley',0),('valley',1)]):
        check(Path(root),name,level)
