import unittest
from portal_mesh import build_portal_walls, face_cuts, solid_boxes

def room(id,x,y,w,d):
    return dict(id=id,code=id,kind='room',x=x,y=y,w=w,d=d)
def door(id,x,y,w,d,pair=('a','b'),depth=25,**kw):
    return dict(id=id,code=id,kind='door',x=x,y=y,w=w,d=d,portalRooms=list(pair),portalDepthCm=depth,**kw)
def fixture():
    return [room('a',0,0,400,400),room('b',0,425,400,400),door('d',100,400,100,0,portalHeightCm=210,portalWallHeightCm=300)]
class Mesh(unittest.TestCase):
    def test_horizontal(self):
        g,=build_portal_walls(fixture())
        self.assertEqual(g['strip'],(0,400,400,25))
        self.assertEqual(face_cuts([g],False,400),[(0,400)])
        self.assertEqual(face_cuts([g],False,425),[(0,400)])
        self.assertEqual(face_cuts([g],False,410),[])
        parts=solid_boxes(g)
        self.assertEqual(len(parts),3)
        p=next(x for x in parts if x['primary'])
        self.assertEqual(p['id'],'d')
        self.assertEqual(p['boxes'],[(100,400,-12,100,25,12),(100,400,210,100,25,90)])
        self.assertEqual(sum(b[3]*b[4]*b[5] for part in parts for b in part['boxes']),400*25*312-100*25*210)
    def test_vertical_multiple(self):
        items=[room('a',0,0,400,400),room('b',425,0,400,400),door('d',400,50,0,90),door('e',400,250,0,100)]
        g,=build_portal_walls(items)
        self.assertEqual(g['strip'],(400,0,25,400))
        self.assertEqual(len([p for p in solid_boxes(g) if p['primary']]),2)
        self.assertEqual(face_cuts([g],True,425),[(0,400)])
        self.assertEqual(build_portal_walls(list(reversed(items))),[g])
    def test_invalid(self):
        for edit in [
            lambda p:p[2].update(portalDepthCm=24),
            lambda p:p[2].update(x=1),
            lambda p:p[2].update(portalHeightCm=300),
            lambda p:p[2].pop('portalHeightCm'),
            lambda p:p[2].pop('portalRooms'),
            lambda p:p.append(room('c',10,405,20,10)),
            lambda p:p.append(door('e',150,400,100,0)),
            lambda p:p.append(dict(id='w',code='w',kind='window',x=250,y=425,w=60,d=0)),
            lambda p:p.append(dict(id='w',code='w',kind='wall',x=150,y=395,w=0,d=40)),
            lambda p:p.append(dict(id='w',code='w',kind='wall',x=110,y=412,w=50,d=0)),
            lambda p:p[1].update(shell=300),
            lambda p:p[1].update(level=2)
        ]:
            p=fixture();edit(p)
            with self.assertRaises(ValueError):build_portal_walls(p)
    def test_legacy(self):
        self.assertEqual(build_portal_walls([room('a',0,0,100,100)]),[])
        g,=build_portal_walls([*fixture()[:2],door('d',100,400,100,0)])
        self.assertEqual(g['wallHeight'],240)
        self.assertEqual(g['openings'][0]['height'],200)
if __name__=='__main__':unittest.main()
