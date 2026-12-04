import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {placementBox,doorwayLight,roomLayers,preset,position,loop,nearestWall,item,area,metres,boundary,solid,overlaps} from '../panel/plan.js'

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

import { ocean, valley } from '../panel/hospitals.js'
for (const [key,make] of [['valley',valley],['ocean-b',ocean]]) {
  test(key+' · installed layout matches example and every object fits its own level',()=>{
    const p=make()
    assert.deepEqual(p,JSON.parse(readFileSync(new URL('../examples/'+key+'.json',import.meta.url))))
    assert.equal(new Set(p.items.map(o=>o.id)).size,p.items.length)
    assert.ok(p.items.length<=768)
    const errors=p.items.flatMap(o=>{const issue=position(o,p.items);return issue?[o.id+' '+issue]:[]})
    assert.deepEqual(errors,[])
    const ofKind=k=>p.items.filter(o=>o.kind===k)
    if(key==='valley'){
      assert.equal(ofKind('entrance').length,3)
      for(const kind of ['mri', 'xray', 'couch', 'labbench', 'dispensary', 'treadmill', 'galley', 'utility', 'sofa', 'visitor', 'berry', 'dining', 'coffee', 'stool', 'swivel', 'workdesk', 'meeting', 'cafe']) assert.ok(ofKind(kind).length,kind)
      // The lobby spine and the link from the kitchen to the terrace must stay clear.
      for(const [code,x,y,w,d] of [['LOBBY',330,0,200,700],['LOBBY',0,345,330,105],['CAFE',0,580,740,180]]){
        const r=ofKind('room').find(o=>o.code===code)
        const path={x:r.x+x,y:r.y+y,w,d}
        assert.deepEqual(p.items.filter(o=>o.level===r.level && solid(o) && overlaps(o,path)),[])
      }
      assert.equal(ofKind('bed').length,33)
      assert.equal(ofKind('room').filter(o=>o.connector).length,4)
      for(const entrance of ofKind('entrance')){
        const containing=ofKind('room').filter(r=>r.level===entrance.level && boundary(r,entrance))
        assert.equal(containing.length,1)
        assert.ok(['ENTRY','ER','CAFE'].includes(containing[0].code))
      }
    }else{
      assert.equal(ofKind('bed').length,12)
      assert.equal(ofKind('sanitary').length,12)
      assert.equal(ofKind('desk').length,2)
    }
    p.items[0].x+=200
    assert.notEqual(make().items[0].x,p.items[0].x)
  })
}

test('shared walls occlude the far room regardless of insertion order',()=>{
  const wards=preset(true).items.filter(o=>o.kind==='room')
  const ids=rooms=>roomLayers(rooms).map(o=>o.id)
  assert.deepEqual(ids(wards),['R205','R204','C1'])
  assert.deepEqual(ids([...wards].reverse()),ids(wards))
  const left={id:'left',x:0,y:0,w:400,d:600}
  const right={id:'right',x:400,y:150,w:400,d:450}
  const above={id:'above',x:400,y:0,w:400,d:150}
  assert.deepEqual(ids([left,right,above]),['above','right','left'])
  assert.deepEqual(ids([left,{...right,level:2}]),['left','right'])
})

test('daylight crosses shared doors once and follows the current openings', () => {
  const {items} = preset(true)
  const hall = items.find(o => o.id === 'C1')
  const ids = list => doorwayLight(list).get(hall)?.map(o => o.id)
  assert.deepEqual(ids(items), ['DOOR-1', 'DOOR-2'])
  for (const id of ['DOOR-1', 'WINDOW-1']) {
    assert.deepEqual(ids(items.filter(o => o.id !== id)), ['DOOR-2'])
  }
  assert.equal(doorwayLight(items.filter(o => o !== hall)).size, 0)
  const dark = {kind:'room', x:1080, y:450, w:500, d:515}
  const side = {kind:'door', x:1080, y:600, w:0, d:110}
  const wing = [...items, dark, side]
  assert.equal(doorwayLight(wing).has(dark), false)
  assert.deepEqual(doorwayLight([...wing, {kind:'window', x:0, y:520, w:0, d:180}]).get(dark), [side])
})

test('desk and reception include rear cabinets on all sides without shifting the saved pivot', () => {
  const room = item('room', 0, 0, [], {w: 1200, d: 1200})
  const limits = [[344,471,512,230], [499,344,230,512], [344,499,512,230], [471,344,230,512]]
  for (const kind of ['desk','reception']) for (const [angle, expected] of limits.entries()) {
    const counter = item(kind, 0, 0, [], {angle})
    if (angle % 2) [counter.w,counter.d] = [counter.d,counter.w]
    counter.x = 600 - counter.w / 2
    counter.y = 600 - counter.d / 2
    const box = placementBox(counter)
    assert.deepEqual([box.x,box.y,box.w,box.d], expected)
    const flush = {...counter, x: counter.x - box.x, y: counter.y - box.y}
    assert.equal(position(flush,[room]), '')
    assert.match(position({...flush, y: flush.y-1},[room]), /стену/)
    const hub = item('hub',box.x,box.y,[])
    assert.match(position(hub,[room,counter]), /занято/)
    assert.match(position(counter,[room,hub]), /занято/)
    assert.equal(position({...hub,x:box.x-hub.w},[room,counter]), '')
  }
})

test('H02 explicit empty floors are immutable, bounded and cannot delete occupied floors', async () => {
  const { floorLevels, addFloor, removeFloor, maxLevel } = await import('../panel/plan.js')
  const original = preset(false)
  const lower = addFloor(original, 0)
  const upper = addFloor(lower, 2)
  assert.deepEqual(floorLevels(original), [1])
  assert.deepEqual(floorLevels(upper), [0,1,2])
  assert.deepEqual(floorLevels(JSON.parse(JSON.stringify(upper))), [0,1,2])
  for (const n of [-1, 1, 2, 1.5, maxLevel+1]) assert.equal(addFloor(upper,n), null)
  const occupied = {...upper,items:[...upper.items,item('room',0,0,upper.items,{level:2})]}
  assert.equal(removeFloor(occupied,2),null)
  assert.equal(removeFloor(upper,1),null)
  assert.deepEqual(floorLevels(removeFloor(upper,2)),[0,1])
  assert.equal(position(occupied.items.at(-1),occupied.items),'')
})

test('H02 campus: identical coordinates stay independent and metadata is immutable', async () => {
  const {buildings,buildingOf,addBuilding,renameBuilding,removeBuilding,addDepartment,renameDepartment,removeDepartment,departments,floorLevels,addFloor,removeFloor} = await import('../panel/plan.js')
  const original=preset(false)
  const {plan:campus,id}=addBuilding(original)
  assert.deepEqual(buildings(original).map(b=>b.id),['main'])
  assert.deepEqual(buildings(campus).map(b=>b.id),['main',id])
  const named=renameBuilding(campus,id,'Восточный корпус')
  assert.equal(buildings(named).at(-1).name,'Восточный корпус')
  const upper=addFloor(named,2,id)
  assert.deepEqual(floorLevels(upper,id),[1,2])
  assert.deepEqual(floorLevels(upper),[1])
  assert.deepEqual(floorLevels(removeFloor(upper,2,id),id),[1])
  const grouped=addDepartment(upper,id)
  const dept=departments(grouped,id)[0].id
  const renamed=renameDepartment(grouped,dept,'Диагностика')
  assert.equal(departments(renamed,id)[0].name,'Диагностика')
  assert.deepEqual(departments(renamed,'main'),[])
  const room=item('room',0,0,renamed.items,{building:id,w:540,d:450,departmentId:dept})
  const placed={...renamed,items:[...renamed.items,room]}
  assert.equal(position(room,placed.items),'')
  assert.equal(boundary(room,original.items.find(o=>o.kind==='door')),false)
  assert.equal(removeBuilding(placed,id),null)
  assert.equal(removeDepartment(placed,dept),null)
  assert.equal(removeBuilding(renamed,id),null)
  assert.deepEqual(buildings(removeBuilding(removeDepartment(renamed,dept),id)).map(b=>b.id),['main'])
  const bed=item('bed',150,26,placed.items,{building:id})
  assert.equal(position(bed,placed.items),'')
  assert.match(position(bed,original.items),/стену/)
  assert.equal(buildingOf(bed),id)
})
