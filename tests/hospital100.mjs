import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {hospital100} from '../panel/hospitals.js'
import {position,floorLevels,boundary} from '../panel/plan.js'
import {bedRoom,searchObjects} from '../panel/occupancy.js'
test('100 physical beds on five independent connected floors',()=>{
 const plan=hospital100()
 assert.deepEqual(plan,JSON.parse(readFileSync(new URL('../examples/hospital100.json',import.meta.url))))
 const beds=plan.items.filter(o=>o.kind==='bed'),rooms=plan.items.filter(o=>o.kind==='room')
 assert.equal(beds.length,100)
 assert.equal(rooms.length,60)
 assert.deepEqual(floorLevels(plan),[1,2,3,4,5])
 assert.equal(new Set(plan.items.map(o=>o.id)).size,plan.items.length)
 assert.ok(plan.items.length<=768)
 for(const o of plan.items) assert.equal(position(o,plan.items),'',o.id)
 for(const bed of beds){
  assert.ok(bedRoom(plan,bed),bed.id)
  assert.equal(searchObjects(plan,bed.code)[0].object.id,bed.id)
 }
 const links=plan.items.filter(o=>o.kind==='door').map(d=>rooms.filter(r=>boundary(r,d)))
 assert.ok(links.every(p=>p.length===2))
 const landings=rooms.filter(r=>r.connectorId==='LIFT-A')
 assert.equal(landings.length,5)
 assert.equal(links.length+landings.length-1,59)
})
