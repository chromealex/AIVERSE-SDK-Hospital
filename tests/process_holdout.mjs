import test from 'node:test'
import assert from 'node:assert/strict'
import {makeProcessComparison,defaultProcessForm} from '../panel/processScenario.js'
import {makeOptimizationRequest,makeSpatialOptimizationRequest,defaultOptimizer} from '../panel/processOptimizer.js'
const comparison=makeProcessComparison(defaultProcessForm)
test('holdout defaults and explicit controls preserve demand and search limits',()=>{
  const r=makeOptimizationRequest(comparison,defaultOptimizer)
  assert.deepEqual(r.limits.holdout,{repeats:20,arrivalJitterMs:300000,peakPermille:2000})
  assert.deepEqual(r.scenario,comparison.baselineScenario)
  const altered=makeOptimizationRequest(comparison,{...defaultOptimizer,holdoutRepeats:40,holdoutJitterMinutes:2,holdoutPeakPercent:350})
  assert.deepEqual(altered.limits.holdout,{repeats:40,arrivalJitterMs:120000,peakPermille:3500})
  const disabled=makeOptimizationRequest(comparison,{...defaultOptimizer,holdoutEnabled:0})
  assert.equal(disabled.limits.holdout,undefined)
  const {holdout,...limits}=r.limits
  assert.deepEqual(limits,disabled.limits)
})
test('invalid holdout input rejected before calling API',()=>{
  for(const changes of [{holdoutRepeats:0},{holdoutRepeats:101},{holdoutJitterMinutes:-1},{holdoutPeakPercent:401},{holdoutPeakPercent:99},{holdoutEnabled:2}])
    assert.throws(()=>makeOptimizationRequest(comparison,{...defaultOptimizer,...changes}))
})
test('linked optimizer passes same holdout settings with pinned layout',()=>{
  const context={publishedRevision:3,flowRevision:4,rooms:[{id:'A'}]}
  const r=makeSpatialOptimizationRequest(comparison,defaultOptimizer,{},context,{1:'A',2:'A',3:'A',4:'A',5:'A'})
  assert.equal(r.action,'process_layout_optimize')
  assert.deepEqual(r.limits.holdout,{repeats:20,arrivalJitterMs:300000,peakPermille:2000})
  assert.equal(r.publishedRevision,3)
})
