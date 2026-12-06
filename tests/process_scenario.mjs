import test from 'node:test'
import assert from 'node:assert/strict'
import {defaultProcessForm, makeProcessComparison} from '../panel/processScenario.js'
test('synthetic ED preset shares population and changes only capacity', () => {
  const r = makeProcessComparison(defaultProcessForm)
  assert.equal(r.repeats, 20)
  assert.equal(r.baselineScenario.jobs.length, 60)
  assert.deepEqual(r.baselineScenario.jobs, r.variantScenario.jobs)
  assert.deepEqual(r.baselineScenario.pools.map(p => p.capacity), [1,2,2,1,1])
  assert.deepEqual(r.variantScenario.pools.map(p => p.capacity), [1,3,3,1,1])
  assert.equal(r.baselineScenario.jobs.filter(j => j.steps.some(s => s.pool === 4)).length, 20)
  assert.equal(r.baselineScenario.jobs.at(-1).arrivalMs, 59 * 3 * 60000)
})
test('reject invalid fields and arrivals outside horizon', () => {
  for (const change of [{patients:0}, {repeats:101}, {horizon:30}, {examVariant:1.5}, {interval:''}])
    assert.throws(() => makeProcessComparison({...defaultProcessForm, ...change}))
})
