import json
import os
from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from bim_mesh_preview import load_kernel,preview_glb

KERNEL=load_kernel(os.environ['AIVERSE_ORTHOGONAL_MESH'])
DOC={'schema':1,'format':'aiverse-bim-mesh-fixture','synthetic':True,
     'stairs':[{'id':'flight','profileM':[[100,200,0],[100,200,1],[101,200,1],[101,200,2],[102,200,2],[102,200,0]],'extrusionM':[0,1,0]}],
     'slabs':[{'id':'floor','bounds':[99,199,105,205,1.8,2],'openings':[[100.5,199.9,102,201.1,1,3]],'complete':True}]}

class Preview(unittest.TestCase):
    def test_glb(self):
        data=preview_glb(DOC,KERNEL)
        self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
        n,kind=struct.unpack_from('<I4s',data,12);self.assertEqual(kind,b'JSON')
        g=json.loads(data[20:20+n]);size,kind=struct.unpack_from('<I4s',data,20+n)
        self.assertEqual(kind,b'BIN\0');self.assertEqual(size,g['buffers'][0]['byteLength'])
        self.assertEqual(g['extras']['sourceAnchorM'],[99,199,0]);self.assertEqual(g['nodes'][0]['translation'],[1,0,-1])
        self.assertEqual(len(g['meshes']),2)
        for i,m in enumerate(g['meshes']):
            p=m['primitives'][0];self.assertEqual(p['material'],i)
            attrs=p['attributes'];a=[g['accessors'][attrs[k]] for k in ('POSITION','NORMAL','TEXCOORD_0')]
            self.assertEqual(a[0]['count'],a[1]['count']);self.assertEqual(a[0]['count'],a[2]['count'])
            def read(accessor,width):
                b=g['bufferViews'][accessor['bufferView']];start=28+n+b['byteOffset']
                return list(struct.iter_unpack('<'+'f'*width,data[start:start+b['byteLength']]))
            pos,norm=read(a[0],3),read(a[1],3)
            for k in range(0,len(pos),3):
                u=[x-y for x,y in zip(pos[k+1],pos[k])];v=[x-y for x,y in zip(pos[k+2],pos[k])]
                cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
                self.assertGreater(sum(x*y for x,y in zip(cross,norm[k])),0)
        self.assertEqual(data,preview_glb(DOC,KERNEL))
    def test_reject_incomplete_or_real(self):
        for d in ({**DOC,'synthetic':False},{**DOC,'slabs':[{**DOC['slabs'][0],'complete':False}]},{**DOC,'stairs':DOC['stairs']*2}):
            with self.assertRaises(ValueError):preview_glb(d,KERNEL)

if __name__=='__main__':unittest.main()
