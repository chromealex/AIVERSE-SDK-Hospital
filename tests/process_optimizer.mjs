import test from 'node:test'
import assert from 'node:assert/strict'
import {makeProcessComparison,makeSurgicalComparison,defaultProcessForm,defaultSurgicalForm} from '../panel/processScenario.js'
import {makeOptimizationRequest,defaultOptimizer,scheduledSlotMs} from '../panel/processOptimizer.js'
const MIN=60000
const opt=(r,p=defaultOptimizer,rates={})=>makeOptimizationRequest(r,p,rates)
test('enumerates all intermediate capacities and uses explicit per-resource rates',()=>{
  const c=makeProcessComparison({...defaultProcessForm,examVariant:4})
  const before=JSON.stringify(c)
  const r=opt(c,defaultOptimizer,{2:10,3:20})
  assert.equal(JSON.stringify(c),before)
  assert.equal(r.action,'process_optimize')
  assert.deepEqual(r.choices.map(x=>x.pool),[2,3])
  assert.deepEqual(r.choices[1].options.map(x=>x.capacity),[2,3,4])
  assert.deepEqual(r.choices[1].options.map(x=>x.cost),[320,480,640])
  assert.equal(r.limits.minCompleted,54)
  assert.equal(r.limits.maxMeanWaitMs,480*MIN)
})
test('crosses two schedules with capacities, prices scheduled slot-hours',()=>{
  const c=makeProcessComparison({...defaultProcessForm,horizon:800,calendarEnabled:1,urgentEvery:5})
  const r=opt(c)
  const options=r.choices[0].options
  assert.equal(options.length,4)
  assert.deepEqual(options.map(x=>x.cost),[15,23,23,35])
  assert.equal(scheduledSlotMs(options[0],800*MIN),900*MIN)
  assert.equal(r.scenario.jobs.filter(j=>j.priority===100).length,12)
})
test('surgical choices and rejection of oversized or empty grids',()=>{
  const r=opt(makeSurgicalComparison(defaultSurgicalForm))
  assert.deepEqual(r.choices.map(x=>x.pool),[5,6,7])
  assert.throws(()=>opt(makeProcessComparison({...defaultProcessForm,triageVariant:2,examVariant:2})))
  assert.throws(()=>opt(makeProcessComparison({...defaultProcessForm,triageVariant:100})))
  assert.throws(()=>opt(makeProcessComparison(defaultProcessForm),{...defaultOptimizer,budget:-1}))
  assert.throws(()=>opt(makeProcessComparison(defaultProcessForm),defaultOptimizer,{2:1.5}))
})
