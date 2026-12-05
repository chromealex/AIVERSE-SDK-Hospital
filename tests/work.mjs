import test from 'node:test'
import assert from 'node:assert/strict'
import {clock, actions, byStatus, personName} from '../panel/work.js'

test('virtual clock text', () => {
  assert.equal(clock(0), '00:00:00')
  assert.equal(clock(300000), '00:05:00')
  assert.equal(clock((2 * 3600 + 61) * 1000), '02:01:01')
})
test('actions follow role, candidacy and assignment', () => {
  const coord = {role: 'coordinator'}, a1 = {role: 'nurse', staffId: 'S1', departmentId: 'D1'}, b1 = {role: 'nurse', staffId: 'S4', departmentId: 'D2'}
  assert.deepEqual(actions({status: 'open'}, coord), ['offer', 'cancel'])
  assert.deepEqual(actions({status: 'offered', candidates: ['S1']}, a1), ['accept'])
  assert.deepEqual(actions({status: 'offered', candidates: ['S2']}, a1), [])
  assert.deepEqual(actions({status: 'accepted', assignee: 'S1'}, a1), ['start', 'done'])
  assert.deepEqual(actions({status: 'started', assignee: 'S1'}, a1), ['done'])
  assert.deepEqual(actions({status: 'requested', toDepartment: 'D2'}, b1), ['confirm'])
  assert.deepEqual(actions({status: 'requested', toDepartment: 'D2'}, a1), [])
  assert.deepEqual(actions({status: 'done'}, coord), [])
  assert.deepEqual(actions({status: 'offered'}, {role: 'observer'}), [])
})
test('tasks sort by urgency then ID', () => {
  assert.deepEqual(byStatus([{id: 'T10', status: 'done'}, {id: 'T2', status: 'offered'}, {id: 'T9', status: 'requested'}, {id: 'T1', status: 'offered'}]).map(t => t.id),
    ['T9', 'T1', 'T2', 'T10'])
  assert.equal(personName({masked: true, name: 'B.'}), 'B.')
  assert.equal(personName({surname: 'Brook', givenName: 'Ada'}), 'Brook Ada')
})
