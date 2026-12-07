import json
import os
from pathlib import Path
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from bim_mesh_preview import load_kernel
from bim_stair_assembly_preview import preview

KERNELS=[load_kernel(Path(os.environ['AIVERSE_BIM_DIR'])/name) for name in ('stair_assembly.py','orthogonal_mesh.py','oriented_box_mesh.py')]
DOC=json.loads((ROOT/'examples/bim-stair-assembly.json').read_text())

class Preview(unittest.TestCase):
    def test_alignment(self):
        data,report=preview(DOC,*KERNELS)
        n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
        self.assertEqual(g['extras']['sourceAnchorM'],report['sourceAnchorM'])
        self.assertEqual(len(g['nodes']),7);self.assertEqual(len(report['resources']),7)
        for r,node in zip(report['resources'],g['nodes'],strict=True):
            self.assertEqual(r['id'],node['name']);self.assertEqual(r['translationM'],node['translation'])
            ac=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
            for k in range(3):
                ext=lambda b:sum(abs(a[k])*h for a,h in zip(b['axes'],b['halfExtentsM']))
                self.assertAlmostEqual(ac['min'][k],min(b['centerM'][k]-ext(b) for b in r['boxes']),places=6)
                self.assertAlmostEqual(ac['max'][k],max(b['centerM'][k]+ext(b) for b in r['boxes']),places=6)
        self.assertEqual(len(report['postRailChecks']),2)
        self.assertEqual(preview({**DOC,'parts':DOC['parts'][::-1]},*KERNELS),(data,report))
    def test_reject_incomplete(self):
        for d in ({**DOC,'synthetic':False},{**DOC,'parts':DOC['parts'][1:]},{**DOC,'slabs':[{**DOC['slabs'][0],'complete':False}]}):
            with self.assertRaises(ValueError):preview(d,*KERNELS)

if __name__=='__main__':unittest.main()
