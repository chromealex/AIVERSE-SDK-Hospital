import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from floor_elevation import anchors_for,base_cm

class FloorElevation(unittest.TestCase):
    def test_anchors_and_legacy(self):
        p={'levels':[{'level':3,'elevationCm':811},{'level':1,'elevationCm':150},{'building':'B','level':1,'elevationCm':0}]}
        a=anchors_for(p,'main')
        self.assertEqual([base_cm(a,l,360) for l in range(5)],[-210,150,480,811,1171])
        self.assertEqual(base_cm(anchors_for(p,'B'),2,360),360)
        self.assertEqual([base_cm([],l,360) for l in range(4)],[-360,0,360,720])
    def test_invalid(self):
        for rows in [[(1,0),(1,300)],[(1,0),(2,199)],[(1,-1)],[(32,0)],[(1,False)]]:
            with self.assertRaises(ValueError):
                anchors_for({'levels':[{'level':l,'elevationCm':e} for l,e in rows]},'main')
        with self.assertRaises(ValueError):base_cm([],1,0)

if __name__=='__main__':unittest.main()
