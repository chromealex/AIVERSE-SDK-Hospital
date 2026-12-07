"""H15 full-profile acceptance, using handcrafted neutral synthetic JSON."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from headless import Ward

def main(profile):
    cmd="""import {readFileSync} from 'node:fs';
import {importBimPreview} from './panel/bimImport.js';
console.log(JSON.stringify(importBimPreview(JSON.parse(readFileSync('examples/bim-synthetic.json','utf8'))).plan));"""
    imported=json.loads(subprocess.check_output(['node','--input-type=module','-e',cmd],cwd=root,text=True))
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)
        service=Ward(profile,path)
        def call(action,**kw):
            return service(dict(action=action,role='tester',**kw))
        def documents():
            with sqlite3.connect(path/'.hospital-demo/foundation.sqlite') as db:
                return db.execute('SELECT id,data FROM documents ORDER BY id').fetchall()
        def reject(action,**kw):
            try:
                call(action,**kw)
            except ValueError:
                return
            raise AssertionError('Expected rejection: '+action)
        result=call('validate',plan=imported)
        assert not (path/'.hospital-demo').exists()
        assert len(result['links'])==1 and result['links'][0]['door']=='IFC-0000000000000000000005'
        assert result['issues']  # room purpose deliberately unassigned
        original=json.loads((root/'examples/ward.json').read_text())
        revision=call('save',plan=original,revision=0)['draft']['revision']
        call('layout_publish',revision=revision,publishedRevision=0)
        published=call('layout_published')
        before=documents()
        assert call('validate',plan=imported)==result and documents()==before
        store=call('occupancy_read')
        call('occupancy_set',id='BED-1',status='occupied',commandId='bim-occupancy',
             revision=revision,occupancyRevision=store['revision'])
        before=documents()
        reject('save',plan=imported,revision=revision)
        assert documents()==before and call('layout_published')==published
        print('H15 native plan validation, read-only preview and occupied-bed rejection PASS')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
