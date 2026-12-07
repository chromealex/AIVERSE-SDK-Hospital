import json
import os
from pathlib import Path
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from bim_mesh_preview import load_kernel
from bim_lift_doors_preview import preview

KERNELS=[load_kernel(Path(os.environ['AIVERSE_BIM_DIR'])/name) for name in ('lift_doors.py','lift_cabin.py','lift_shaft.py','orthogonal_mesh.py')]
DOC=json.loads((ROOT/'examples/bim-lift-doors.json').read_text())

class Preview(unittest.TestCase):
    def test_alignment(self):
        for stop,fraction in [('stop-0',0),('stop-1',.5),('stop-1',1)]:
            data,report=preview(DOC,*KERNELS,stop,fraction)
            n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
            self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
            self.assertEqual(g['extras']['sourceAnchorM'],report['sourceAnchorM'])
            self.assertEqual(len(g['nodes']),16);self.assertEqual(len(report['resources']),16)
            for r,node in zip(report['resources'],g['nodes'],strict=True):
                self.assertEqual(r['id'],node['name']);self.assertEqual(r['translationM'],node['translation'])
                ac=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
                for k in range(3):
                    ext=lambda b:sum(abs(a[k])*h for a,h in zip(b['axes'],b['halfExtentsM']))
                    self.assertAlmostEqual(ac['min'][k],min(b['centerM'][k]-ext(b) for b in r['boxes']),places=6)
                    self.assertAlmostEqual(ac['max'][k],max(b['centerM'][k]+ext(b) for b in r['boxes']),places=6)
    def test_stop_pose(self):
        _,closed=preview(DOC,*KERNELS,'stop-0',0);_,opened=preview(DOC,*KERNELS,'stop-1',1)
        self.assertEqual(closed['sourceAnchorM'],opened['sourceAnchorM'])
        self.assertEqual(opened['floorY']-closed['floorY'],3)
        a={r['id']:r for r in closed['resources']};b={r['id']:r for r in opened['resources']}
        self.assertEqual(len(opened['movingIds']),8)
        self.assertEqual(b['c-opening-left']['group'],'cabin-door');self.assertEqual(b['opening-1-left']['group'],'landing-door')
        self.assertAlmostEqual(b['c-opening-left']['translationM'][0]-a['c-opening-left']['translationM'][0],-.35)
        self.assertAlmostEqual(b['c-opening-left']['translationM'][1]-a['c-opening-left']['translationM'][1],3)
        self.assertEqual(b['opening-0-left'],a['opening-0-left']);self.assertEqual(b['opening-1-left']['openFraction'],1)
    def test_reject(self):
        for doc,stop,f in (({**DOC,'synthetic':False},'stop-0',0),(DOC,'missing',0),(DOC,'stop-0',1.1)):
            with self.assertRaises(ValueError):preview(doc,*KERNELS,stop,f)

if __name__=='__main__':unittest.main()
