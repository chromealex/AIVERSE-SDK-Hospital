import test from 'node:test'
import assert from 'node:assert/strict'
import {importBimPreview} from '../panel/bimImport.js'
import {validPortal,portalFar,portalStrip,openingConflict,allPortalsValid,portalFaceCuts} from '../panel/portalGeometry.js'
const id=n=>String(n).padStart(22,'0')
const model={schema:1,format:'aiverse-bim',synthetic:true,units:'m',ifcSchema:'IFC4',buildings:[{id:id(1),name:'Demo'}],
 storeys:[{id:id(2),building:id(1),elevation:0,name:'Ground'}],spaces:[
 {id:id(3),storey:id(2),name:'A',bounds:[0,0,4,4,0,3]},
 {id:id(4),storey:id(2),name:'B',bounds:[0,4.25,4,8.25,0,3]}],
 doors:[{id:id(5),storey:id(2),name:'D',openingId:id(6),spaceIds:[id(4),id(3)],bounds:[1,3.98,2,4.27,0,2]}],diagnostics:[]}
test('explicit 25 cm throat preserves both rooms and creates one stable door',()=>{
  const r=importBimPreview(model),p=r.plan.items.find(o=>o.kind==='door'),rooms=r.plan.items.filter(o=>o.kind==='room')
  assert.equal(r.doorCount,1);assert.equal(r.diagnostics.length,0)
  assert.deepEqual(rooms.map(o=>[o.x,o.y,o.w,o.d]),[[0,0,400,400],[0,425,400,400]])
  assert.deepEqual([p.x,p.y,p.w,p.d,p.portalDepthCm],[100,400,100,0,25])
  assert.deepEqual(p.portalRooms,['ifc-'+id(3),'ifc-'+id(4)])
  assert.equal(p.portalHeightCm,200);assert.equal(p.portalWallHeightCm,300)
  assert.equal(validPortal(p,rooms),true)
  assert.equal(portalFar(p).y,425);assert.equal(portalStrip(p).d,25)
  const cuts=portalFaceCuts(r.plan.items).filter(o=>o.kind==='door')
  assert.equal(cuts.length,2);assert.equal(cuts[1].portalFarCut,true)
  assert.equal(allPortalsValid(r.plan.items),true)
})
test('unproven topology, wrong IDs or insufficient opening span never connect',()=>{
  const d=model.doors[0]
  for(const changed of [{...d,spaceIds:undefined},{...d,spaceIds:[id(3),id(99)]},{...d,spaceIds:[id(3),id(3)]},{...d,bounds:[1,3.98,2,4.1,0,2]}]){
    const r=importBimPreview({...model,doors:[changed]});assert.equal(r.doorCount,0);assert.equal(r.diagnostics.length,1)
  }
})
test('editing endpoint, removing room, or overlapping far opening rejected',()=>{
  const p=importBimPreview(model).plan.items,d=p.find(o=>o.kind==='door')
  assert.equal(allPortalsValid(p.filter(o=>o.id!==d.portalRooms[1])),false)
  assert.equal(allPortalsValid(p.map(o=>o.id===d.portalRooms[1]?{...o,y:426}:o)),false)
  const far={...portalFar(d),id:'window',kind:'window',portalDepthCm:undefined,portalRooms:undefined,portalHeightCm:undefined,portalWallHeightCm:undefined}
  assert.equal(openingConflict(d,far),true);assert.equal(allPortalsValid([...p,far]),false)
})
test('vertical portal and third room intersection',()=>{
  const a={kind:'room',id:'a',x:0,y:0,w:400,d:400},b={kind:'room',id:'b',x:425,y:0,w:400,d:400}
  const p={kind:'door',id:'d',x:400,y:100,w:0,d:100,portalDepthCm:25,portalRooms:['a','b']}
  assert.equal(validPortal(p,[a,b]),true)
  assert.equal(validPortal(p,[a,b,{kind:'room',id:'c',x:405,y:120,w:10,d:20}]),false)
  assert.equal(validPortal({...p,portalDepthCm:101},[a,b]),false)
  assert.equal(validPortal(p,[a,{...b,level:2}]),false)
})

test('height pair and coplanar threshold validation',()=>{
  const d=model.doors[0],r=importBimPreview({...model,doors:[{...d,bounds:[1,3.98,2,4.27,.02,2]}]})
  assert.equal(r.doorCount,0)
  const p=importBimPreview(model).plan.items,portal=p.find(o=>o.kind==='door')
  assert.equal(allPortalsValid(p.map(o=>o===portal?{...o,portalHeightCm:301}:o)),false)
  assert.equal(allPortalsValid(p.map(o=>o===portal?{...o,portalWallHeightCm:undefined}:o)),false)
})
