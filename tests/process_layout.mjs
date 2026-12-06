import test from 'node:test'
import assert from 'node:assert/strict'
import {defaultProcessForm, makeLayoutComparison} from '../panel/processScenario.js'
const context = {publishedRevision:3, flowRevision:5, rooms:[{id:'A'},{id:'B'}]}
const roomMap = {1:'A',2:'A',3:'B',4:'B',5:'A'}
test('bind all resources to published room IDs and pin revisions', () => {
  const r = makeLayoutComparison(defaultProcessForm, context, roomMap, 'trolley')
  assert.equal(r.action,'process_layout_compare')
  assert.equal(r.publishedRevision,3)
  assert.equal(r.flowRevision,5)
  assert.equal(r.mode,'trolley')
  assert.deepEqual(r.poolRooms,[{pool:1,roomId:'A'},{pool:2,roomId:'A'},{pool:3,roomId:'B'},{pool:4,roomId:'B'},{pool:5,roomId:'A'}])
  assert.deepEqual(r.baselineScenario.jobs,r.variantScenario.jobs)
})
test('reject unpublished layout, stale room selection and invalid mode', () => {
  for (const c of [null,{...context,publishedRevision:0},{...context,flowRevision:-1}])
    assert.throws(() => makeLayoutComparison(defaultProcessForm,c,roomMap))
  assert.throws(() => makeLayoutComparison(defaultProcessForm,context,{...roomMap,3:'missing'}))
  assert.throws(() => makeLayoutComparison(defaultProcessForm,context,roomMap,'flight'))
})
