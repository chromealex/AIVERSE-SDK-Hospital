import test from 'node:test'
import assert from 'node:assert/strict'
import {inspectStairParts} from '../panel/bimStairParts.js'
const id=n=>String(n).padStart(22,'0')
const stair=id(1),flight=id(2),rail=id(3),post=id(4),c=Math.SQRT1_2
const items=[{connector:'stairs',ifcConnectorId:stair}]
const connectors=[{id:stair,kind:'stairs',stairFlightId:flight}]
const box={centerM:[1,2,3],axes:[[c,0,-c],[0,1,0],[c,0,c]],halfExtentsM:[.05,.1,1.5]}
const r={id:rail,connectorId:stair,flightId:flight,kind:'handrail',source:'ifc-aggregate-oriented-box',orientedBox:box}
const p={id:post,connectorId:stair,flightId:flight,railId:rail,kind:'post',source:'ifc-aggregate-rectangular-solid',bounds:[0,0,.1,.1,0,1]}
const run=(rs,cs=connectors)=>inspectStairParts(rs,items,new Set([stair]),cs)
test('oriented rail, source flight and explicit post independent of order',()=>{
  const before=JSON.stringify([r,p,items]),out=run([p,r])
  assert.equal(out.evidence.length,2);assert.deepEqual(out.diagnostics,[])
  assert.equal(out.evidence[0].heightM,3);assert.ok(Math.abs(out.evidence[0].inclinationDeg-45)<1e-8)
  assert.equal(out.evidence[1].railId,rail);assert.equal(out.evidence[1].flightId,flight)
  assert.deepEqual(run([r,p]),out);assert.equal(JSON.stringify([r,p,items]),before)
})
test('reject skewed or reflected frames, invalid dimensions, incompatible shape forms',()=>{
  for(const b of [{...box,axes:[[1,0,0],[1,1,0],[0,0,1]]},{...box,axes:[[-1,0,0],[0,1,0],[0,0,1]]},{...box,halfExtentsM:[0,1,1]},{...box,centerM:[Infinity,0,0]}])assert.equal(run([{...r,orientedBox:b},p]).evidence.length,0)
  assert.equal(run([{...r,kind:'landing'}]).evidence.length,0)
  assert.equal(run([{...r,bounds:[0,0,1,1,0,1]}]).evidence.length,0)
})
test('reject fabricated flight, orphan post and duplicate flight identity',()=>{
  assert.equal(run([r],[]).evidence.length,0)
  assert.equal(run([p]).evidence.length,0)
  assert.equal(run([r,{...p,flightId:undefined}]).evidence.length,1)
  assert.throws(()=>run([r], [...connectors,{id:id(8),kind:'stairs',stairFlightId:flight}]))
  assert.throws(()=>run([{...r,id:flight}]))
})
