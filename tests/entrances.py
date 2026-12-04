"""Check actual exported wall meshes against every exterior opening on both levels."""
import json
from pathlib import Path
import struct
import sys

plan = json.loads((Path(__file__).resolve().parents[1]/'examples/valley.json').read_text())
for level, directory in enumerate(sys.argv[1:]):
    project=Path(directory)
    types=json.loads((project/'rules.json').read_text())['types']
    entities=json.loads((project/'maps/floor.json').read_text())['entities']
    positions={types[e['type']]['name']:e['pos'] for e in entities}
    walls=[]
    furniture={q['code']: q for q in plan['items'] if q['level']==level and q['kind'] in
               ['mri', 'xray', 'couch', 'labbench', 'dispensary', 'treadmill', 'galley', 'utility', 'sofa', 'visitor', 'berry', 'dining', 'coffee', 'stool', 'swivel', 'workdesk', 'meeting', 'cafe']}
    for entity in entities:
        t=types[entity['type']]
        path=project/t['view']['model']
        assert path.is_file() and path.resolve().is_relative_to(project.resolve())
        if '.Wall' not in t['name'] and t['name'] not in furniture:
            continue
        x,z=entity['pos']
        with path.open('rb') as f:
            n=struct.unpack('<5I',f.read(20))[3]
            g=json.loads(f.read(n))
        for prim in g['meshes'][0]['primitives']:
            a=g['accessors'][prim['attributes']['POSITION']]
            if t['name'] in furniture:
                obj=furniture[t['name']]
                for axis,key in [(0,'w'),(2,'d')]:
                    span=max(abs(a['min'][axis]),abs(a['max'][axis]))
                    assert span <= obj[key]/200+.015,(t['name'],key,span,obj[key])
                continue
            walls.append((x+a['min'][0],z+a['min'][2],x+a['max'][0],z+a['max'][2]))
    assert walls
    items=[o for o in plan['items'] if o['level']==level]
    for obj in items:
        if obj['kind']=='room':
            assert obj['code']+'.Floor' in positions
            if obj.get('connector'):
                assert obj['code']+'.Landing' in positions
        else:
            assert obj['code'] in positions
    entrances=[o for o in items if o['kind']=='entrance']
    assert len(entrances)==level+1
    for o in entrances:
        x,z=positions[o['code']]
        # Keep 10 cm clear of the jambs. A continuous wall used to cross the entrance.
        dx=max(.03,o['w']/200-.1)
        dz=max(.03,o['d']/200-.1)
        for a,b,c,d in walls:
            assert not (a<x+dx and b<z+dz and c>x-dx and d>z-dz),o['name']
    print(level,len(entities),'entities,',len(entrances),'wall openings clear')
assert len(sys.argv)==3, 'Pass lower project, then main project'
