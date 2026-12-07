import test from 'node:test'
import assert from 'node:assert/strict'
import {attachVerticalConnectors} from '../panel/bimVertical.js'
const id=n=>String(n).padStart(22,'0')
const room=(n,level,building='main')=>({id:'ifc-'+id(n),ifcGlobalId:id(n),kind:'room',level,building})
const rooms=[room(1,1),room(2,2),room(3,3),room(4,1),room(5,3),room(6,2,'B')]
const stair={id:id(10),kind:'stairs',spaceIds:[id(2),id(1)]}
const lift={id:id(11),kind:'lift',spaceIds:[id(5),id(4)]}
test('explicit stair and lift groups attach deterministically without changing room geometry',()=>{
  const before=JSON.stringify(rooms),r=attachVerticalConnectors(rooms,[stair,lift])
  assert.equal(JSON.stringify(rooms),before)
  assert.equal(r.verticalConnectorCount,2);assert.deepEqual(r.diagnostics,[])
  assert.equal(r.items[0].connector,'stairs')
  assert.equal(r.items[0].connectorId,'ifc-vertical-'+id(10))
  assert.equal(r.items[1].ifcLandingCount,2)
  assert.equal(r.items[4].connector,'lift');assert.equal(r.items[2].connector,undefined)
  assert.deepEqual(attachVerticalConnectors(rooms,[lift,stair]),r)
})
test('unproven or broken groups do not create a partial connector',()=>{
  for(const r of [{...stair,spaceIds:[id(1),id(3)]},{...lift,spaceIds:[id(4),id(6)]},
    {...stair,spaceIds:[id(1),id(99)]},{...stair,spaceIds:[id(1),id(1)]},
    {...stair,spaceIds:[id(1),id(4)]},{...stair,kind:'escalator'}]){
    const out=attachVerticalConnectors(rooms,[r])
    assert.equal(out.verticalConnectorCount,0);assert.equal(out.diagnostics.length,1);assert.deepEqual(out.items,rooms)
  }
})
test('shared landing excludes both associations and duplicate connector ID is invalid',()=>{
  const out=attachVerticalConnectors(rooms,[stair,{...lift,spaceIds:[id(1),id(3)]}])
  assert.equal(out.verticalConnectorCount,0);assert.equal(out.diagnostics.length,2)
  assert.throws(()=>attachVerticalConnectors(rooms,[stair,stair]))
})
test('legacy neutral document has no inferred vertical association',()=>{
  assert.deepEqual(attachVerticalConnectors(rooms,[]),{items:rooms,diagnostics:[],verticalConnectorCount:0})
})

test('complete neutral campus import preserves distinct stairs and express lift',async()=>{
  const {readFileSync}=await import('node:fs')
  const {importBimCampus}=await import('../panel/bimCampus.js')
  const source=JSON.parse(readFileSync(new URL('../examples/bim-vertical-synthetic.json',import.meta.url),'utf8'))
  const r=importBimCampus(source)
  assert.equal(r.verticalConnectorCount,2);assert.equal(r.roomCount,5);assert.equal(r.diagnostics.length,0)
  assert.deepEqual(r.plan.levels.map(l=>l.elevationCm),[0,330,780])
  assert.deepEqual(r.plan.items.filter(o=>o.connector==='stairs').map(o=>o.level),[1,2,3])
  assert.deepEqual(r.plan.items.filter(o=>o.connector==='lift').map(o=>o.level),[1,3])
  const without=importBimCampus({...source,verticalConnectors:undefined})
  assert.equal(without.verticalConnectorCount,0)
  assert.ok(without.plan.items.every(o=>!o.connector))
  assert.throws(()=>importBimCampus({...source,verticalConnectors:[{...source.verticalConnectors[0],id:source.spaces[0].id}]}))
})
