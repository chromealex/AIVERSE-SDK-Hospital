import json
import hashlib
import io
import zipfile
import os
from pathlib import Path
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from bim_mesh_preview import load_kernel
from bim_lift_motion_preview import preview, runtime_bundle
from bim_lift_runtime_bundle import verify_runtime_bundle

KERNELS=[load_kernel(Path(os.environ['AIVERSE_BIM_DIR'])/name) for name in ('lift_motion_layout.py','lift_doors.py','lift_cabin.py','lift_shaft.py','orthogonal_mesh.py')]
DOC=json.loads((ROOT/'examples/bim-lift-doors.json').read_text())

class Preview(unittest.TestCase):
    def test_reference_glb(self):
        data,l=preview(DOC,*KERNELS)
        n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        self.assertEqual(struct.unpack_from('<4sII',data),(b'glTF',2,len(data)))
        self.assertEqual(l['sourceAnchorM'],g['extras']['sourceAnchorM'])
        self.assertEqual(len(l['nodes']),16);self.assertEqual(len(g['nodes']),16)
        for binding,node in zip(l['nodes'],g['nodes'],strict=True):
            self.assertEqual(binding['id'],node['name'])
            for x,y in zip(binding['closedMm'],node['translation']):self.assertAlmostEqual(x/1000,y,places=7)
        self.assertEqual(l['referencePlatformYmm'],900);self.assertEqual(l['floorThicknessMm'],100)
        self.assertEqual([x['platformYmm'] for x in l['floors']],[900,3900])
        self.assertEqual(preview({**DOC,'doors':DOC['doors'][::-1]},*KERNELS),(data,l))
    def test_masks_and_slides(self):
        _,l=preview(DOC,*KERNELS);n={r['id']:r for r in l['nodes']}
        self.assertEqual(n['c-opening-left']['stopMask'],3);self.assertEqual(n['opening-0-left']['stopMask'],1)
        self.assertEqual(n['opening-1-right']['stopMask'],2);self.assertEqual(n['c-opening-left']['slideMm'],[-350,0,0])
        self.assertEqual(n['c-floor']['stopMask'],0);self.assertEqual(n['s']['slideMm'],[0,0,0])
    def test_runtime_bundle(self):
        data=runtime_bundle(DOC,*KERNELS)
        self.assertEqual(data,runtime_bundle(DOC,*KERNELS))
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(set(archive.namelist()),{'manifest.json','lift-reference.glb','lift-collision-layout.json'})
            manifest=json.loads(archive.read('manifest.json'))
            self.assertTrue(manifest['synthetic'] and manifest['experimental'])
            for name,entry in manifest['files'].items():
                payload=archive.read(name)
                self.assertEqual(entry['sha256'],hashlib.sha256(payload).hexdigest())
                self.assertEqual(entry['bytes'],len(payload))
            glb,motion=preview(DOC,*KERNELS)
            self.assertEqual(archive.read('lift-reference.glb'),glb)
            self.assertEqual(manifest['nodeIds'],[node['id'] for node in motion['nodes']])
            self.assertEqual(json.loads(archive.read('lift-collision-layout.json'))['motion'],motion)
        with self.assertRaises(ValueError):
            runtime_bundle({**DOC,'synthetic':False},*KERNELS)

    def test_runtime_bundle_intake(self):
        manifest, payloads = verify_runtime_bundle(runtime_bundle(DOC,*KERNELS))
        self.assertEqual(len(manifest['nodeIds']),16)
        self.assertEqual(set(payloads),{'manifest.json','lift-reference.glb','lift-collision-layout.json'})

        def repack(files):
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as archive:
                for name,payload in sorted(files.items()):archive.writestr(name,payload)
            return out.getvalue()

        bad=dict(payloads)
        bad['lift-reference.glb']=b'X'+bad['lift-reference.glb'][1:]
        with self.assertRaises(ValueError):verify_runtime_bundle(repack(bad))
        bad=dict(payloads)
        bad['../unexpected']=b'x'
        with self.assertRaises(ValueError):verify_runtime_bundle(repack(bad))
        # Even with a recomputed digest, a changed motion binding must
        # not be accepted against the unchanged reference GLB.
        bad=dict(payloads)
        changed=json.loads(bad['lift-collision-layout.json'])
        changed['motion']['nodes'][0]['closedMm'][0]+=10
        raw=json.dumps(changed,sort_keys=True).encode()
        bad['lift-collision-layout.json']=raw
        altered=json.loads(bad['manifest.json'])
        altered['files']['lift-collision-layout.json']={
            'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        bad['manifest.json']=json.dumps(altered,sort_keys=True).encode()
        with self.assertRaises(ValueError):verify_runtime_bundle(repack(bad))

    def test_reject_real(self):
        with self.assertRaises(ValueError):preview({**DOC,'synthetic':False},*KERNELS)

    def test_collision_layout(self):
        data,motion=preview(DOC,*KERNELS)
        layout=KERNELS[0].collision_layout(DOC,*KERNELS[1:])
        self.assertEqual(layout['motion'],motion)
        self.assertEqual(layout['format'],'aiverse-lift-collision-layout')
        n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n])
        for r,node in zip(layout['boxes'],g['nodes'],strict=True):
            self.assertEqual(r['id'],node['name'])
            ac=g['accessors'][g['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
            for i in range(3):
                self.assertAlmostEqual(min(b[i] for b in r['boundsMm'])/1000,ac['min'][i],places=6)
                self.assertAlmostEqual(max(b[i+3] for b in r['boundsMm'])/1000,ac['max'][i],places=6)

if __name__=='__main__':unittest.main()
