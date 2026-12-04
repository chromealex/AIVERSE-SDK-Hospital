import test from 'node:test'
import assert from 'node:assert/strict'
import {empty,addBuilding,addFloor,removeFloor,removeBuilding} from '../panel/plan.js'
import {calibrate,heightCm,setUnderlay,findUnderlay,storeRaster,readRaster} from '../panel/underlay.js'
const ref={assetId:'a'.repeat(32),pixelWidth:2000,pixelHeight:1000,x:0,y:0,widthCm:2000,opacity:55,calibrated:false}
test('10 m calibration preserves anchor and aspect ratio',()=>{
 const a=[400,200],b=[900,200],r=calibrate(ref,a,b,1000)
 assert.equal(r.widthCm,4000)
 assert.equal(heightCm(r),2000)
 assert.equal(r.x,-400)
 assert.equal(r.y,-200)
 assert.ok(r.calibrated)
 assert.equal(calibrate(ref,a,a,1000),null)
 assert.equal(calibrate(ref,a,[2500,0],1000),null)
 assert.equal(calibrate(ref,a,b,0),null)
})
test('underlays are isolated by building and floor; removal does not mutate prior draft',()=>{
 const {plan,id}=addBuilding(empty())
 const floors=addFloor(plan,2,id)
 const main=setUnderlay(floors,'main',1,ref)
 const both=setUnderlay(main,id,2,{...ref,assetId:'b'.repeat(32)})
 assert.equal(findUnderlay(both,id,2).assetId,'b'.repeat(32))
 assert.equal(findUnderlay(both,'main',1).assetId,ref.assetId)
 assert.equal(findUnderlay(main,id,2),undefined)
 assert.equal(removeFloor(both,2,id),null)
 assert.equal(removeBuilding(both,id),null)
 const removed=setUnderlay(both,id,2,null)
 assert.ok(removeFloor(removed,2,id))
})
test('raster chunks round trip without embedding bytes in plan',async()=>{
 const rows=new Map(),api=async req=>{
  if(req.action==='underlay_put'){rows.set(req.index,req);return {stored:true}}
  return rows.get(req.index)
 }
 const r=await storeRaster(api,ref.assetId,{mime:'image/png',pixelWidth:2000,pixelHeight:1000,chunks:['iVBORw0KGgo=']})
 assert.equal(r.data,undefined)
 assert.equal(await readRaster(api,r),'data:image/png;base64,iVBORw0KGgo=')
})
