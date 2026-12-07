import test from 'node:test'
import assert from 'node:assert/strict'
import {archiveRequest,canArchive,reportComparable,reportDiff,reportMetrics,createRefreshGate} from '../panel/scenarioReports.js'
const request={action:'process_optimize',scenario:{jobs:[{id:1}],horizonMs:100},limits:{seed:3,objective:'lowestCost'}}
const result={schema:1,synthetic:true,writesToWorkingJournal:0,feasible:2,ranked:[{cost:10,meanWaitMs:60000,meanElapsedMs:120000,worstCompleted:1,holdout:{nominal:{passed:3,repeats:4},peak:{passed:1,repeats:4}}}]}
const a={reportSchema:1,modelFingerprint:'test-model',action:request.action,request,result}
test('archive accepts only successful allowlisted synthetic calculations and stable IDs',()=>{
  const completed={id:'run-1',request,result}
  assert.deepEqual(archiveRequest('tester',completed),{action:'scenario_report_save',role:'tester',source:'demo',reportId:'run-1',request})
  assert.equal(canArchive({action:'save'},result),false)
  assert.equal(canArchive(request,{...result,synthetic:false}),false)
  assert.throws(()=>archiveRequest('observer',completed))
  assert.throws(()=>archiveRequest('tester',{...completed,id:'../x'}))
})
test('comparison only calculates deltas for same model, limits and revisions',()=>{
  const b={...a,request:{limits:{objective:'lowestCost',seed:3},scenario:request.scenario,action:request.action},result:{...result,ranked:[{...result.ranked[0],cost:15}]}}
  assert.equal(reportComparable(a,b),true)
  assert.equal(reportComparable(a,{...b,modelFingerprint:'other-model'}),false)
  assert.equal(reportComparable({...a,modelFingerprint:'unversioned'},{...b,modelFingerprint:'unversioned'}),false)
  assert.equal(reportDiff(a,b).find(x=>x.key==='cost').delta,5)
  assert.equal(reportComparable(a,{...b,request:{...b.request,flowRevision:2}}),false)
  assert.equal(reportDiff(a,{...b,request:{...b.request,limits:{...request.limits,seed:4}}}).find(x=>x.key==='cost').delta,null)
  assert.equal(reportComparable(a,{...b,request:{...b.request,scenario:{...request.scenario,horizonMs:200}}}),false)
  assert.equal(reportMetrics(a).find(x=>x.key==='holdout-peak').value,25)
})
test('no feasible solution does not invent metrics',()=>{
  assert.deepEqual(reportMetrics({...a,result:{feasible:0,ranked:[]}}),[{key:'feasible',label:'Допустимо конфигураций',value:0,unit:''}])
})
test('refresh gate rejects concurrent work and ignores invalidated responses',()=>{
  const gate=createRefreshGate(), first=gate.begin()
  assert.equal(gate.begin(),null);assert.equal(gate.current(first),true)
  gate.invalidate();const next=gate.begin()
  assert.equal(gate.current(first),false);gate.finish(first);assert.equal(gate.current(next),true)
  gate.finish(next);assert.equal(gate.current(next),false);assert.notEqual(gate.begin(),null)
})
