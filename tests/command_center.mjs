import test from 'node:test'
import assert from 'node:assert/strict'
import {occupancyPercent,bedSegments,attentionItems,commandCenterRequest,canOpenCommandCenter,snapshotIsCurrent} from '../panel/commandCenter.js'

test('occupancy never converts unknown or empty capacity to zero',()=>{
  assert.equal(occupancyPercent({unknown:0,capacity:8,percentTenths:625}),62.5)
  for(const beds of [null,{unknown:1,capacity:8,percentTenths:625},{unknown:0,capacity:0,percentTenths:0},{unknown:0,capacity:8}])
    assert.equal(occupancyPercent(beds),null)
  assert.equal(occupancyPercent({unknown:0,capacity:8,percentTenths:0}),0)
})
test('bed segments account for all statuses, including unavailable and unknown',()=>{
  const b={total:10,occupied:5,free:2,closed:1,unknown:2}
  assert.deepEqual(bedSegments(b).map(x=>[x.key,x.count,x.percent]),[['occupied',5,50],['free',2,20],['closed',1,10],['unknown',2,20]])
  assert.deepEqual(bedSegments({...b,total:9}),[])
  assert.deepEqual(bedSegments({...b,unknown:-2}),[])
})
test('attention is factual counters only, not a medical severity score',()=>{
  const rows=attentionItems({beds:{unknown:4},escalatedOpenTasks:2,waiting:0,lowStockItems:1,finance:{tasksWithoutRate:3}})
  assert.deepEqual(rows.map(x=>[x.id,x.count]),[['unknownBeds',4],['escalated',2],['stock',1],['rates',3]])
  assert.deepEqual(attentionItems(null),[])
  assert.deepEqual(attentionItems({waiting:NaN}),[])
})
test('request requires admitted role, explicit synthetic source and bounded interval',()=>{
  assert.deepEqual(commandCenterRequest('coordinator','480'),{action:'command_center_read',role:'coordinator',source:'demo',windowMinutes:480})
  assert.equal(canOpenCommandCenter('tester'),true)
  for(const r of ['observer','nurse','finance','relative',undefined]) assert.throws(()=>commandCenterRequest(r,60))
  for(const w of ['',0,10081,1.5]) assert.throws(()=>commandCenterRequest('tester',w))
  assert.equal(snapshotIsCurrent({requestedWindowMinutes:480},'480'),true)
  assert.equal(snapshotIsCurrent({requestedWindowMinutes:480},60),false)
})
