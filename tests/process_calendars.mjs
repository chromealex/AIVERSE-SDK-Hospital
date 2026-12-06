import test from 'node:test'
import assert from 'node:assert/strict'
import {dailyCalendar,applyResourceCalendar,defaultCalendarForm} from '../panel/processCalendars.js'
import {makeProcessComparison,makeSurgicalComparison,makeLayoutComparison,defaultProcessForm,defaultSurgicalForm} from '../panel/processScenario.js'
const MIN=60000
const at=(t,c)=>({atMs:t*MIN,capacity:c})
test('daily calendar repeats and clips at horizon, including empty and adjacent windows',()=>{
  assert.deepEqual(dailyCalendar(2,1500*MIN,[[60,120],[180,240]]),[at(0,0),at(60,2),at(120,0),at(180,2),at(240,0)])
  assert.deepEqual(dailyCalendar(3,1510*MIN,[[0,60],[60,120]]),[at(0,3),at(120,0),at(1440,3)])
  assert.deepEqual(dailyCalendar(1,30*MIN,[]),[at(0,0)])
})
test('schedule preserves demand and isolates shifts and equipment',()=>{
  const f={...defaultProcessForm,calendarEnabled:1,horizon:800,urgentEvery:5,downtimeMinutes:30}
  const {baselineScenario:b,variantScenario:v}=makeProcessComparison(f)
  assert.deepEqual(b.jobs,v.jobs)
  assert.equal(b.jobs.filter(j=>j.priority===100).length,12)
  assert.equal(b.pools[0].calendar,undefined)
  assert.deepEqual(b.pools[1].calendar,[at(0,2),at(240,0),at(270,2),at(480,0)])
  assert.deepEqual(v.pools[1].calendar,[at(0,3),at(240,0),at(270,3),at(720,0)])
  assert.deepEqual(b.pools[3].calendar,[at(0,1),at(360,0),at(390,1)])
})
test('surgical calendar leaves retained beds and room capacity independent',()=>{
  const f={...defaultSurgicalForm,calendarEnabled:1,urgentEvery:4}
  const r=makeSurgicalComparison(f)
  assert.equal(r.baselineScenario.pools[4].calendar,undefined)
  assert.ok(r.baselineScenario.pools[5].calendar.length)
  assert.deepEqual(r.baselineScenario.jobs[3].retainedPools,[5])
  const ctx={publishedRevision:1,flowRevision:0,rooms:[{id:'W'}]}
  const linked=makeLayoutComparison(f,ctx,{1:'W',2:'W',3:'W',4:'W'},'walk','surgery')
  assert.deepEqual(linked.baselineScenario,r.baselineScenario)
})
test('invalid schedule or priority fields reject; defaults preserve legacy shape',()=>{
  const request={baselineScenario:{jobs:[],pools:[]},variantScenario:{jobs:[],pools:[]}}
  assert.equal(applyResourceCalendar(request,defaultCalendarForm,'ed'),request)
  for(const change of [{shiftEndBase:0},{shiftStart:500},{breakStart:470},{downtimeMinutes:1200},{urgentEvery:-1}])
    assert.throws(()=>makeSurgicalComparison({...defaultSurgicalForm,calendarEnabled:1,...change}))
})
