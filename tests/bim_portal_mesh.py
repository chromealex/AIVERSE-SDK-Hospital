"""Cross-language synthetic BIM -> plan -> thick-wall box assembly."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from portal_mesh import build_portal_walls,solid_boxes

class Pipeline(unittest.TestCase):
    def test_imported_geometry(self):
        script="""import {readFileSync} from 'node:fs';
import {importBimCampus} from './panel/bimCampus.js';
console.log(JSON.stringify(importBimCampus(JSON.parse(readFileSync('examples/bim-portal-synthetic.json','utf8')))));"""
        data=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],cwd=root,text=True))
        self.assertEqual(data['diagnostics'],[])
        items=data['plan']['items']
        self.assertEqual(data['roomCount'],2)
        self.assertEqual(data['doorCount'],1)
        group,=build_portal_walls(items)
        self.assertEqual(group['strip'],(0,400,400,25))
        self.assertEqual(group['wallHeight'],300)
        primary=next(p for p in solid_boxes(group) if p['primary'])
        self.assertEqual(primary['id'],'ifc-0000000000000000000005')
        self.assertEqual(primary['boxes'],[(100,400,-12,100,25,12),(100,400,200,100,25,100)])

if __name__=='__main__':unittest.main()
