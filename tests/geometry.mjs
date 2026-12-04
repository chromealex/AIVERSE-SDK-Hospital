import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {preset,position,loop,nearestWall,item,area,metres,boundary} from '../panel/plan.js'

test('presets are clean copies, all items fit, exports match',()=>{
 for(const mini of [true,false]){
  const p=preset(mini),key=mini?'mini':'ward'
  assert.deepEqual(p,JSON.parse(readFileSync(new URL('../examples/'+key+'.json',import.meta.url))))
  for(const q of p.items)assert.equal(position(q,p.items),'',q.id)
  p.items[0].x+=250
  assert.equal(preset(mini).items[0].x,0)
 }
})
test('four snapped walls become an editable room',()=>{
 const items=[]
 for(const [x,y,w,d] of [[0,0,400,0],[400,0,0,350],[0,350,400,0],[0,0,0,350]]){
  assert.equal(loop(items),undefined)
  items.push(item('wall',x,y,items,{w,d}))
 }
 const [r]=loop(items)
 assert.equal(r.kind,'room')
 assert.equal(area(r),'14 м²')
 assert.equal(metres(r.d),'3,5 м')
})
test('door attaches to the shared wall, not a free interior point',()=>{
 const {items}=preset(false)
 const door=items.find(o=>o.kind==='door')
 const moved=nearestWall(door,items,200,451)
 assert.equal(moved.y,450)
 assert.equal(items.filter(o=>o.kind==='room'&&boundary(o,moved)).length,2)
 assert.ok(position({...moved,y:400},items))
})
test('occupied and out-of-bounds placement, duplicate identifiers and resizing',()=>{
 const {items}=preset(true)
 const bed=items.find(o=>o.kind==='bed')
 const duplicate=item('bed',bed.x,bed.y,items)
 assert.notEqual(duplicate.code,bed.code)
 assert.ok(position(duplicate,items))
 assert.ok(position({...bed,x:-10},items))
 assert.ok(position({...items[0],w:850},items))
 assert.equal(position(item('room',-400,450,items),items),'')
})
