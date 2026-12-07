import test from 'node:test'
import assert from 'node:assert/strict'
import {inspectStairGeometry} from '../panel/bimStairGeometry.js'
const d={id:'stair',risers:3,treads:3,riserHeightM:.2,treadLengthM:.3}
const profile=[[0,0,0],[0,0,.2],[.3,0,.2],[.3,0,.4],[.6,0,.4],[.6,0,.6],[.9,0,.6],[.9,0,0]]
const g={source:'ifc-stepped-profile-extrusion',profileM:profile,extrusionM:[0,1.2,0],lowerEdgeM:[[0,0,0],[0,1.2,0]],upperEdgeM:[[.9,0,.6],[.9,1.2,.6]],widthM:1.2,runM:.9}
const r={id:'stair',stairGeometry:g}
const items=[{ifcConnectorId:'stair',ifcGlobalId:'a',level:1},{ifcConnectorId:'stair',ifcGlobalId:'b',level:2}]
const spaces=[{id:'a',bounds:[-1,-1,.1,2,0,2]},{id:'b',bounds:[.8,-1,2,2,.6,3]}]
const check=(geometry=g,ds=[d],rooms=items,ss=spaces)=>inspectStairGeometry([{...r,stairGeometry:geometry}],ds,rooms,ss)
test('valid geometry derives an independent profile preview without plan mutation',()=>{
  const before=JSON.stringify(items),out=check()
  assert.equal(out.evidence.length,1);assert.deepEqual(out.diagnostics,[])
  assert.equal(out.evidence[0].widthM,1.2);assert.equal(out.evidence[0].axis,'X');assert.ok(Math.abs(out.evidence[0].riseM-.6)<1e-8)
  assert.equal(JSON.stringify(items),before)
  assert.equal(check({...g,profileM:[...profile].reverse()}).evidence.length,1)
})
test('reject tampered width, end edge, profile, units and missing dimension evidence',()=>{
  for(const x of [{...g,widthM:2},{...g,upperEdgeM:[[.8,0,.6],[.8,1.2,.6]]},{...g,profileM:profile.slice(1)},{...g,extrusionM:[0,1.2,.1]},{...g,source:'unknown'},null]){
    const out=check(x);assert.equal(out.evidence.length,0);assert.equal(out.diagnostics.length,1)
  }
  assert.equal(check(g,[]).evidence.length,0)
  assert.equal(check(g,[d],items,spaces.slice(0,1)).evidence.length,0)
})
test('legacy and rejected topology remain without geometry',()=>{
  assert.deepEqual(inspectStairGeometry([{id:'stair'}],[d],items,spaces),{evidence:[],diagnostics:[]})
  assert.deepEqual(check(g,[d],[]),{evidence:[],diagnostics:[]})
})
