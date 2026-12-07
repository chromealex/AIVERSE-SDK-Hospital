import json
import os
from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from bim_mesh_preview import load_kernel,preview_glb
from bim_collision_preview import collision_preview

KERNEL=load_kernel(os.environ['AIVERSE_ORTHOGONAL_MESH'])
DOC={'schema':1,'format':'aiverse-bim-mesh-fixture','synthetic':True,
     'stairs':[{'id':'flight','profileM':[[100,200,0],[100,200,1],[101,200,1],[101,200,2],[102,200,2],[102,200,0]],'extrusionM':[0,1,0]}],
     'slabs':[{'id':'floor','bounds':[99,199,105,205,1.8,2],'openings':[[100.5,199.9,102,201.1,1,3]],'complete':True}]}

class Preview(unittest.TestCase):
    def test_alignment(self):
        c=collision_preview(DOC,KERNEL);data=preview_glb(DOC,KERNEL)
        n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        self.assertEqual(c['sourceAnchorM'],g['extras']['sourceAnchorM'])
        for obj,node in zip(c['compounds'],g['nodes'],strict=True):
            self.assertEqual(obj['id'],node['name']);self.assertEqual(obj['translationM'],node['translation'])
            a=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
            for k in range(3):
                self.assertAlmostEqual(min(b['centerM'][k]-b['halfExtentsM'][k] for b in obj['boxes']),a['min'][k],places=6)
                self.assertAlmostEqual(max(b['centerM'][k]+b['halfExtentsM'][k] for b in obj['boxes']),a['max'][k],places=6)
        self.assertEqual(c,collision_preview(DOC,KERNEL))
    def test_hole_and_step(self):
        flight,floor=collision_preview(DOC,KERNEL)['compounds']
        def hit(p,obj):
            return any(all(abs(x-c)<h for x,c,h in zip(p,b['centerM'],b['halfExtentsM'])) for b in obj['boxes'])
        self.assertFalse(hit([.5,1.5,-.5],flight));self.assertTrue(hit([1.5,1.5,-.5],flight))
        self.assertFalse(hit([2, .1,-1.5],floor));self.assertTrue(hit([.5,.1,-.5],floor))
    def test_reject(self):
        for d in ({**DOC,'synthetic':False},{**DOC,'slabs':[{**DOC['slabs'][0],'complete':False}]},{**DOC,'stairs':DOC['stairs']*2}):
            with self.assertRaises(ValueError):collision_preview(d,KERNEL)

if __name__=='__main__':unittest.main()
