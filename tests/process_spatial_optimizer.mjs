import test from 'node:test'
import assert from 'node:assert/strict'
import {makeProcessComparison,defaultProcessForm,makeSurgicalComparison,defaultSurgicalForm} from '../panel/processScenario.js'
import {makeSpatialOptimizationRequest,defaultOptimizer,primaryPoolIds} from '../panel/processOptimizer.js'
const context={publishedRevision:3,flowRevision:7,rooms:[{id:'A'},{id:'B'}]}
const map={1:'A',2:'A',3:'B',4:'A',5:'A'}
test('linked optimization pins revisions, carries cost and enumerates explicit placements',()=>{
  const c=makeProcessComparison(defaultProcessForm), before=JSON.stringify(c)
  const r=makeSpatialOptimizationRequest(c,{...defaultOptimizer,objective:'lowestElapsed'}, {},context,map,'trolley',{3:'A'},50)
  assert.equal(JSON.stringify(c),before)
  assert.equal(r.action,'process_layout_optimize');assert.equal(r.publishedRevision,3);assert.equal(r.flowRevision,7)
  assert.equal(r.mode,'trolley');assert.equal(r.limits.objective,'lowestElapsed');assert.equal(r.limits.maxMeanElapsedMs,1440*60000)
  assert.equal(r.placements.length,2);assert.equal(r.placements[1].cost,50)
  assert.deepEqual(r.placements[1].poolRooms.map(x=>x.roomId),['A','A','A','A','A'])
  assert.equal(r.choices.reduce((n,x)=>n*x.options.length,1),4)
})
test('placement-only search uses identity resource choice, fixed costs supplied by operator',()=>{
  const c=makeProcessComparison({...defaultProcessForm,triageVariant:2,examVariant:2})
  const r=makeSpatialOptimizationRequest(c,defaultOptimizer,{},context,map,'walk',{3:'A'},0)
  assert.equal(r.choices.length,1);assert.equal(r.choices[0].options[0].cost,0)
  assert.throws(()=>makeSpatialOptimizationRequest(c,defaultOptimizer,{},context,map))
})
test('surgical auxiliary and retained pools need no room; invalid mappings rejected',()=>{
  const c=makeSurgicalComparison(defaultSurgicalForm)
  assert.deepEqual(primaryPoolIds(c),[1,2,3,4])
  const r=makeSpatialOptimizationRequest(c,defaultOptimizer,{},context,map,'walk',{},0)
  assert.equal(r.placements[0].poolRooms.length,4)
  for(const [ctx,rooms,alt] of [[null,map,{}],[context,{...map,1:'Z'},{}],[context,map,{2:'Z'}]])
    assert.throws(()=>makeSpatialOptimizationRequest(c,defaultOptimizer,{},ctx,rooms,'walk',alt,0))
  assert.throws(()=>makeSpatialOptimizationRequest(c,defaultOptimizer,{},context,map,'walk',{2:'B'},-1))
})
