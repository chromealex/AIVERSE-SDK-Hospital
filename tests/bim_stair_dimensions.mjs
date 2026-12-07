import test from 'node:test'
import assert from 'node:assert/strict'
import {inspectStairDimensions} from '../panel/bimStairDimensions.js'
const d={source:'ifc-stair-flight-attributes',risers:18,treads:17,riserHeightM:.18,treadLengthM:.28}
const r={id:'stair',kind:'stairs',stairDimensions:d}
const items=[1,2].map(level=>({building:'main',level,ifcConnectorId:'stair'}))
const levels=[{building:'main',level:1,ifcElevationM:10},{building:'main',level:2,ifcElevationM:13.24}]
test('valid evidence is preview-only and uses original source datum',()=>{
  const before=JSON.stringify(items)
  assert.deepEqual(inspectStairDimensions([r],items,levels),{evidence:[{id:'stair',risers:18,treads:17,riserHeightM:.18,treadLengthM:.28}],diagnostics:[]})
  assert.equal(JSON.stringify(items),before)
})
test('invalid evidence never authorizes geometry',()=>{
  for(const record of [{...r,kind:'lift'},{...r,stairDimensions:null},...([{risers:true},{treads:3},{riserHeightM:.2},{treadLengthM:Infinity},{source:'unknown'}].map(x=>({...r,stairDimensions:{...d,...x}})))]){
    const out=inspectStairDimensions([record],items,levels)
    assert.equal(out.evidence.length,0);assert.equal(out.diagnostics.length,1)
  }
  assert.equal(inspectStairDimensions([r],items,levels.slice(0,1)).evidence.length,0)
})
test('legacy and rejected topology do not create evidence',()=>{
  assert.deepEqual(inspectStairDimensions([{id:'stair',kind:'stairs'}],items,levels),{evidence:[],diagnostics:[]})
  assert.deepEqual(inspectStairDimensions([r],[],levels),{evidence:[],diagnostics:[]})
})
