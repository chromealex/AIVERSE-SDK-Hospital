import json
import os
from pathlib import Path
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from bim_mesh_preview import load_kernel
from bim_lift_shaft_preview import preview

KERNELS=[load_kernel(Path(os.environ['AIVERSE_BIM_DIR'])/name) for name in ('lift_shaft.py','orthogonal_mesh.py')]
DOC=json.loads((ROOT/'examples/bim-lift-shaft.json').read_text())

class Preview(unittest.TestCase):
    def test_alignment(self):
        data,report=preview(DOC,*KERNELS)
        n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
        self.assertEqual(g['extras']['sourceAnchorM'],report['sourceAnchorM'])
        self.assertEqual(len(g['nodes']),4);self.assertEqual(len(report['resources']),4)
        for r,node in zip(report['resources'],g['nodes'],strict=True):
            self.assertEqual(r['id'],node['name']);self.assertEqual(r['translationM'],node['translation'])
            ac=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
            for k in range(3):
                ext=lambda b:sum(abs(a[k])*h for a,h in zip(b['axes'],b['halfExtentsM']))
                self.assertAlmostEqual(ac['min'][k],min(b['centerM'][k]-ext(b) for b in r['boxes']),places=6)
                self.assertAlmostEqual(ac['max'][k],max(b['centerM'][k]+ext(b) for b in r['boxes']),places=6)
        self.assertEqual(preview({**DOC,'stops':DOC['stops'][::-1],'walls':DOC['walls'][::-1]},*KERNELS),(data,report))
    def test_travel_and_openings(self):
        _,r=preview(DOC,*KERNELS)
        self.assertEqual([s['floorY'] for s in r['stops']],[1,4])
        self.assertEqual(r['cabinTravel']['servedFloorRangeY'],[1,4]);self.assertAlmostEqual(r['cabinTravel']['floorRangeY'][0],.1)
        self.assertAlmostEqual(r['cabinTravel']['floorRangeY'][1],5.6)
        self.assertEqual(r['clearShaftVolume']['halfExtentsM'],[1,4,1])
        for s in r['stops']:
            p=s['openingVolume']['centerM'];wall=next(x for x in r['resources'] if x['id']==s['wallId'])
            local=[x-y for x,y in zip(p,wall['translationM'])]
            for b in wall['boxes']:
                delta=[x-y for x,y in zip(local,b['centerM'])]
                self.assertFalse(all(abs(sum(x*y for x,y in zip(delta,a)))<h for a,h in zip(b['axes'],b['halfExtentsM'])))
        self.assertIsNone(preview({k:v for k,v in DOC.items() if k!='cabinEnvelope'},*KERNELS)[1]['cabinTravel'])
    def test_reject_incomplete(self):
        for d in ({**DOC,'synthetic':False},{**DOC,'completeWalls':False},{**DOC,'completeOpenings':False},{**DOC,'stops':DOC['stops'][:1]}):
            with self.assertRaises(ValueError):preview(d,*KERNELS)

if __name__=='__main__':unittest.main()
