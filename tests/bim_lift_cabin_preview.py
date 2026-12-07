import json
import os
from pathlib import Path
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from bim_mesh_preview import load_kernel
from bim_lift_cabin_preview import preview

KERNELS=[load_kernel(Path(os.environ['AIVERSE_BIM_DIR'])/name) for name in ('lift_cabin.py','lift_shaft.py','orthogonal_mesh.py')]
DOC=json.loads((ROOT/'examples/bim-lift-cabin.json').read_text())

class Preview(unittest.TestCase):
    def test_alignment(self):
        data,report=preview(DOC,*KERNELS)
        n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
        self.assertEqual(g['extras']['sourceAnchorM'],report['sourceAnchorM'])
        self.assertEqual(len(g['nodes']),10);self.assertEqual(len(report['resources']),10)
        for r,node in zip(report['resources'],g['nodes'],strict=True):
            self.assertEqual(r['id'],node['name']);self.assertEqual(r['translationM'],node['translation'])
            ac=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
            for k in range(3):
                ext=lambda b:sum(abs(a[k])*h for a,h in zip(b['axes'],b['halfExtentsM']))
                self.assertAlmostEqual(ac['min'][k],min(b['centerM'][k]-ext(b) for b in r['boxes']),places=6)
                self.assertAlmostEqual(ac['max'][k],max(b['centerM'][k]+ext(b) for b in r['boxes']),places=6)
    def test_moving_group_and_stops(self):
        _,r=preview(DOC,*KERNELS)
        moving=[x['id'] for x in r['resources'] if x['group']=='cabin']
        self.assertEqual(moving,r['movingIds']);self.assertEqual(len(moving),6)
        self.assertEqual(r['servedFloorRangeY'],[1,4]);self.assertEqual(r['referenceFloorY'],1)
        self.assertEqual([x['floorY'] for x in r['alignments']],[1,4]);self.assertEqual([x['offsetM'] for x in r['alignments']],[0,3])
    def test_reject_incomplete(self):
        for d in ({**DOC,'synthetic':False},{**DOC,'cabin':{**DOC['cabin'],'completeShell':False}},{**DOC,'cabin':{**DOC['cabin'],'openings':[]}}):
            with self.assertRaises(ValueError):preview(d,*KERNELS)

if __name__=='__main__':unittest.main()
