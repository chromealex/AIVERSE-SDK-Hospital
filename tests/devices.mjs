import test from 'node:test'
import assert from 'node:assert/strict'
import {guessKind, ago, batteryText, environmentText, assigneeText, mergeProfiles, openAlerts, assignTypes} from '../panel/devices.js'

test('kind guess, age, battery and environment text', () => {
  assert.equal(guessKind('app:watch-7'), 'watch')
  assert.equal(guessKind('ruuvi-rawv2:c6'), 'sensor')
  assert.equal(guessKind('ibeacon:f7:1:2'), 'badge')
  assert.equal(ago(0, 5), '—')
  assert.equal(ago(1000, 31000), '30 с назад')
  assert.equal(ago(0 + 1, 1 + 7200000), '2 ч назад')
  assert.equal(batteryText({percent: 40}), '40 %')
  assert.equal(batteryText({millivolts: 2971}), '2.97 В')
  assert.equal(environmentText({temperatureCenti: 2532, humidityCenti: 5573}), '25.3 °C · 56 %')
})
test('assignee text respects masking and room names', () => {
  const room = id => 'Палата ' + id
  assert.equal(assigneeText({kind: 'badge', assignedTo: {type: 'staff', id: 'S1', person: {surname: 'Brook', givenName: 'Ada'}}}, room), 'Brook Ada')
  assert.equal(assigneeText({kind: 'badge', assignedTo: {type: 'staff', id: 'S1', person: {masked: true, name: 'B.'}}}, room), 'B.')
  assert.equal(assigneeText({kind: 'receiver', room: 'R1'}, room), 'Палата R1')
  assert.equal(assigneeText({kind: 'sensor', assignedTo: {type: 'room', id: 'R2'}}, room), 'Палата R2')
  assert.equal(assigneeText({kind: 'tag'}, room), 'не назначено')
  assert.deepEqual(assignTypes.watch, ['staff', 'episode'])
})
test('profile files merge by id and reject shapeless JSON', () => {
  const merged = mergeProfiles([{id: 'a', kind: 'frame', v: 1}], ['{"id":"a","kind":"frame","v":2}', '{"profiles":[{"id":"b","kind":"envelope"}]}'])
  assert.deepEqual(merged.map(p => [p.id, p.v]), [['a', 2], ['b', undefined]])
  assert.throws(() => mergeProfiles([], ['{"id":"x"}']), /kind/)
  assert.throws(() => mergeProfiles([], ['nope']), /JSON/)
})
test('open alerts newest first', () => {
  assert.deepEqual(openAlerts([{seq: 1}, {seq: 3, acknowledged: true}, {seq: 2}]).map(a => a.seq), [2, 1])
})
