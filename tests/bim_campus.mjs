import test from 'node:test'
import assert from 'node:assert/strict'
import {importBimCampus} from '../panel/bimCampus.js'
const id=n=>String(n).padStart(22,'0')
const b=(n)=>({id:id(n),name:'Building '+n})
const s=(n,building,elevation)=>({id:id(n),building:id(building),name:'Storey '+n,elevation})
const r=(n,storey,x,y,z)=>({id:id(n),storey:id(storey),name:'Room '+n,bounds:[x,y,x+4,y+4,z,z+3]})
const model={schema:1,format:'aiverse-bim',synthetic:true,units:'m',ifcSchema:'IFC4',buildings:[b(1),b(2)],storeys:[s(3,1,-1.2),s(4,1,2.1),s(5,2,0.3)],spaces:[r(6,3,100,200,-1.2),r(7,4,100,200,2.1),r(8,5,120,230,.3)],doors:[],diagnostics:[]}
test('campus preserves common horizontal and vertical datum, identities and local floors',()=>{
  const before=JSON.stringify(model),out=importBimCampus(model),p=out.plan
  assert.equal(JSON.stringify(model),before)
  assert.equal(out.buildingCount,2);assert.equal(out.levelCount,3)
  assert.deepEqual(p.bimSource.originM,[100,200]);assert.equal(p.bimSource.verticalDatumM,-1.2)
  assert.deepEqual(p.buildings.map(b=>b.site),[{x:0,y:0,angle:0},{x:2000,y:3000,angle:0}])
  assert.deepEqual(p.levels.map(l=>[l.level,l.elevationCm]),[[1,0],[2,330],[1,150]])
  assert.equal(p.items[2].building,'ifc-building-'+id(2));assert.equal(p.items[2].ifcGlobalId,id(8))
  assert.deepEqual(importBimCampus({...model,buildings:[...model.buildings].reverse(),storeys:[...model.storeys].reverse(),spaces:[...model.spaces].reverse()}),out)
})
test('single building remains compatible and no cross-building links are invented',()=>{
  const out=importBimCampus({...model,buildings:[b(1)],storeys:model.storeys.slice(0,2),spaces:model.spaces.slice(0,2)})
  assert.equal(out.buildingCount,1);assert.equal(out.roomCount,2);assert.equal(out.doorCount,0)
  assert.equal(out.plan.buildings[0].id,'main');assert.equal(out.plan.levels[1].elevationCm,330)
})
test('reject broken ancestry, duplicate global IDs and empty building',()=>{
  for(const changed of [{...model,spaces:[...model.spaces,r(8,3,150,200,0)]},{...model,spaces:[...model.spaces,r(9,99,150,200,0)]},{...model,buildings:[...model.buildings,b(9)]}])assert.throws(()=>importBimCampus(changed))
})
test('reject levels too close to represent or out-of-range placement',()=>{
  assert.throws(()=>importBimCampus({...model,storeys:[s(3,1,-1.2),s(4,1,0),s(5,2,.3)],spaces:[model.spaces[0],r(7,4,100,200,0),model.spaces[2]]}))
  assert.throws(()=>importBimCampus({...model,spaces:[...model.spaces.slice(0,2),r(8,5,6000,230,.3)]}))
})

test('split-level spaces are diagnosed instead of moved to the storey base',()=>{
  const out=importBimCampus({...model,spaces:[...model.spaces,r(9,3,106,200,-.7)]})
  assert.equal(out.roomCount,3);assert.equal(out.diagnostics[0].id,id(9))
})
