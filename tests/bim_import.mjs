import test from 'node:test'
import assert from 'node:assert/strict'
import {importBimPreview} from '../panel/bimImport.js'
const id=n=>String(n).padStart(22,'0')
const room=(n,bounds,storey=2)=>({id:id(n),storey:id(storey),name:'Room '+n,bounds})
const door=(n,bounds)=>({id:id(n),storey:id(2),name:'Door',openingId:id(n+100),bounds})
const model={schema:1,format:'aiverse-bim',synthetic:true,units:'m',ifcSchema:'IFC4',buildings:[{id:id(1),name:'Demo'}],storeys:[{id:id(2),building:id(1),name:'Ground',elevation:0},{id:id(3),building:id(1),name:'Upper',elevation:3.4}],spaces:[room(4,[100,200,104,204,0,3]),room(5,[100,204,104,208,0,3]),room(6,[100,200,104,204,3.4,6.4],3)],doors:[door(7,[101,203.9,102,204.1,0,2])],diagnostics:[]}
test('units, stable IDs, storeys and exact common boundary',()=>{
  const before=JSON.stringify(model),r=importBimPreview(model)
  assert.equal(JSON.stringify(model),before)
  assert.equal(r.roomCount,3);assert.equal(r.doorCount,1);assert.equal(r.levelCount,2)
  const d=r.plan.items.find(o=>o.kind==='door')
  assert.deepEqual([d.x,d.y,d.w,d.d],[100,400,100,0])
  assert.equal(d.ifcGlobalId,id(7));assert.equal(d.ifcOpeningId,id(107))
  assert.deepEqual(r.plan.items.filter(o=>o.kind==='room').map(o=>o.use),['other','other','other'])
  assert.equal(r.plan.levels[1].ifcElevationM,3.4)
  assert.deepEqual(importBimPreview({...model,spaces:[...model.spaces].reverse()}),r)
})
test('gaps, overlaps and exterior doors are diagnosed without snapping or guessing',()=>{
  const changed={...model,spaces:[model.spaces[0],room(5,[100,204.001,104,208,0,3]),room(8,[101,201,102,202,0,3])],doors:[model.doors[0],door(9,[101,199.9,102,200.1,0,2])]}
  const r=importBimPreview(changed)
  assert.equal(r.roomCount,2);assert.equal(r.doorCount,0);assert.equal(r.diagnostics.length,3)
})
test('reject real data, invalid units, duplicate IDs and invalid storeys',()=>{
  for(const m of [{...model,synthetic:false},{...model,units:'mm'},{...model,spaces:[...model.spaces,model.spaces[0]]},{...model,storeys:[{...model.storeys[0],building:id(99)}]}])assert.throws(()=>importBimPreview(m))
})
test('high opening and unsupported schema are not converted',()=>{
  const r=importBimPreview({...model,doors:[door(7,[101,203.9,102,204.1,1,2.5])]})
  assert.equal(r.doorCount,0);assert.equal(r.diagnostics.length,1)
  assert.throws(()=>importBimPreview({...model,ifcSchema:'IFC4X3'}))
})
