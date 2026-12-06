import test from 'node:test'
import assert from 'node:assert/strict'
import {defaultSurgicalForm, makeSurgicalComparison, makeLayoutComparison, layoutResources} from '../panel/processScenario.js'

test('surgery acquires complete bundle and holds a bed through cleanup', () => {
  const request = makeSurgicalComparison(defaultSurgicalForm)
  const b = request.baselineScenario, v = request.variantScenario
  assert.equal(b.jobs.length,20)
  assert.deepEqual(b.jobs,v.jobs)
  for (const j of b.jobs) {
    assert.deepEqual(j.retainedPools,[5])
    assert.deepEqual(j.steps.map(s => s.pool),[1,2,3,4])
    assert.deepEqual(j.steps[1].additionalPools,[6,7,8])
    assert.deepEqual(j.steps[0].additionalPools,[9])
    assert.deepEqual(j.steps[2].additionalPools,[9])
  }
  assert.equal(b.pools[4].capacity,4)
  assert.equal(v.pools[4].capacity,6)
  assert.equal(b.pools[5].capacity,1)
  assert.equal(v.pools[5].capacity,2)
})
test('surgical layout requires only primary room IDs', () => {
  const context = {publishedRevision:1,flowRevision:0,rooms:[{id:'W'},{id:'O'}]}
  const roomMap = {1:'W',2:'O',3:'W',4:'W'}
  assert.equal(layoutResources('surgery').length,4)
  const r = makeLayoutComparison(defaultSurgicalForm,context,roomMap,'trolley','surgery')
  assert.deepEqual(r.poolRooms,[{pool:1,roomId:'W'},{pool:2,roomId:'O'},{pool:3,roomId:'W'},{pool:4,roomId:'W'}])
  assert.deepEqual(r.baselineScenario.jobs[0].retainedPools,[5])
  assert.throws(() => makeLayoutComparison(defaultSurgicalForm,context,{...roomMap,4:'missing'},'walk','surgery'))
})
test('invalid surgical capacities and out-of-horizon arrivals are rejected', () => {
  for (const change of [{bedsBase:0},{surgeonsVariant:1.5},{equipmentVariant:''},{horizon:30},{repeats:101}])
    assert.throws(() => makeSurgicalComparison({...defaultSurgicalForm,...change}))
})
