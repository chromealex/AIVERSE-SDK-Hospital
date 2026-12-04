import test from 'node:test'
import assert from 'node:assert/strict'
import {preset,item,position} from '../panel/plan.js'
import {searchObjects,bedRoom,occupiedConflict} from '../panel/occupancy.js'
test('global search returns 100 uniquely coded beds and exact code first',()=>{
 const plan=preset(false)
 const room=plan.items.find(o=>o.kind==='room')
 plan.items=Array.from({length:100},(_,i)=>({...item('bed',0,0,[]),id:'bed-'+i,code:'BED-'+i,level:i%3+1,building:i%2?'B2':'main'}))
 plan.items.push(room)
 assert.equal(searchObjects(plan,'BED-17')[0].object.id,'bed-17')
 assert.equal(searchObjects(plan,'BED',100).length,100)
 assert.equal(searchObjects(plan,'missing').length,0)
})
test('occupied bed can be renamed, not deleted or relocated',()=>{
 const plan=preset(false),bed=plan.items.find(o=>o.kind==='bed')
 const status={[bed.id]:{status:'occupied'}}
 assert.equal(bedRoom(plan,bed).id,'R204')
 const renamed={...plan,items:plan.items.map(o=>o===bed?{...o,code:'NEW',name:'New'}:o)}
 assert.equal(occupiedConflict(plan,renamed,status),null)
 const deleted={...plan,items:plan.items.filter(o=>o!==bed)}
 assert.equal(occupiedConflict(plan,deleted,status),bed.id)
 const outside={...bed,y:510}
 assert.match(position(outside,plan.items),/палате|стену|занято/)
 assert.equal(occupiedConflict(plan,{...plan,items:plan.items.map(o=>o===bed?outside:o)},status),bed.id)
})
