import json
import math
import os
from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from bim_mesh_preview import load_kernel
from bim_stair_parts_preview import preview

KERNEL=load_kernel(os.environ['AIVERSE_ORIENTED_MESH'])
C=math.sqrt(.5)
DOC={'schema':1,'format':'aiverse-stair-parts-fixture','synthetic':True,
     'flights':[{'id':'flight','connectorId':'stair','lowerEdgeM':[[0,0,0],[0,1,0]],'upperEdgeM':[[2,0,3],[2,1,3]]}],
     'parts':[{'id':'rail','connectorId':'stair','flightId':'flight','kind':'handrail','source':'ifc-aggregate-oriented-box','orientedBox':{'centerM':[1,0,2],'axes':[[C,0,C],[0,1,0],[-C,0,C]],'halfExtentsM':[1.4,.05,.05]}},
              {'id':'post','connectorId':'stair','flightId':'flight','railId':'rail','kind':'post','source':'ifc-aggregate-rectangular-solid','bounds':[.95,-.05,1.05,.05,1,2]},
              {'id':'landing','connectorId':'stair','kind':'landing','source':'ifc-aggregate-rectangular-solid','bounds':[2,-.2,4,1.2,2.8,3]}],
     'landingChecks':[{'flightId':'flight','landingId':'landing','terminal':'upper'}]}

class Preview(unittest.TestCase):
    def test_alignment(self):
        data,r=preview(DOC,KERNEL);n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
        self.assertEqual(g['extras']['sourceAnchorM'],r['sourceAnchorM']);self.assertEqual(len(g['nodes']),3)
        for b,node in zip(r['boxes'],g['nodes']):
            self.assertEqual(b['id'],node['name']);self.assertEqual(b['centerM'],node['translation'])
            ac=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
            for k in range(3):
                extent=sum(abs(a[k])*h for a,h in zip(b['axes'],b['halfExtentsM']))
                self.assertAlmostEqual(ac['min'][k],-extent,places=6);self.assertAlmostEqual(ac['max'][k],extent,places=6)
        self.assertEqual(preview({**DOC,'parts':DOC['parts'][::-1]},KERNEL),(data,r))
    def test_contacts(self):
        _,r=preview(DOC,KERNEL)
        self.assertNotEqual(r['postRailChecks'][0]['relation'],'separated');self.assertTrue(r['landingChecks'][0]['rimMatch'])
        parts=[dict(x) for x in DOC['parts']];parts[1]['bounds']=[.95,-.05,1.05,.05,.1,.2];parts[2]['bounds']=[2.1,-.2,4,1.2,2.8,3]
        _,r=preview({**DOC,'parts':parts},KERNEL)
        self.assertEqual(r['postRailChecks'][0]['relation'],'separated');self.assertFalse(r['landingChecks'][0]['rimMatch'])
    def test_reject(self):
        for d in ({**DOC,'synthetic':False},{**DOC,'parts':DOC['parts'][1:]},{**DOC,'parts':DOC['parts']+[DOC['parts'][0]]},{**DOC,'landingChecks':DOC['landingChecks']*2}):
            with self.assertRaises(ValueError):preview(d,KERNEL)

if __name__=='__main__':unittest.main()
