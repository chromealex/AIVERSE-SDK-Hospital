import test from 'node:test'
import assert from 'node:assert/strict'
import {inspectStairVoids} from '../panel/bimStairVoids.js'
const g={lowerEdgeM:[[0,0,0],[0,1,0]],upperEdgeM:[[3,0,3],[3,1,3]],profileM:[[0,0,0],[0,0,1],[1,0,1],[1,0,2],[2,0,2],[2,0,3],[3,0,3],[3,0,0]]}
const s={id:'s',kind:'stairs',stairGeometry:g}
const v={id:'v',slabId:'p',storey:'upper',slabBounds:[-1,-1,5,3,2.7,3],bounds:[1.9,-.1,3,1.1,2.6,3.1]}
const link={connectorId:'s',openingId:'v',source:'geometric-candidate'}
const items=[{ifcConnectorId:'s',ifcGlobalId:'a',level:1},{ifcConnectorId:'s',ifcGlobalId:'b',level:2}]
const spaces=[{id:'a',storey:'lower'},{id:'b',storey:'upper'}]
const run=(links=[link],ss=[s],vs=[v],ge=ss,ve=vs,rooms=items)=>inspectStairVoids(links,ss,vs,ge,ve,rooms,spaces)
test('valid candidate does not change plan',()=>{
  const before=JSON.stringify(items)
  assert.deepEqual(run(),{evidence:[{connectorId:'s',openingId:'v',slabId:'p',storey:'upper'}],diagnostics:[]})
  assert.equal(JSON.stringify(items),before)
})
test('reject tampered rim, narrow opening, wrong storey and unvalidated records',()=>{
  for(const x of [{...v,bounds:[2.1,-.1,3,1.1,2.6,3.1]},{...v,bounds:[1.9,-.1,3.1,1.1,2.6,3.1]},{...v,storey:'lower'}])assert.equal(run([link],[s],[x]).evidence.length,0)
  assert.equal(run([link],[s],[v],[]).evidence.length,0)
  assert.equal(run([link],[s],[v],[s],[]).evidence.length,0)
  assert.equal(run([{...link,source:'semantic'}]).evidence.length,0)
})
test('reject shared and ambiguous matches; legacy is unchanged',()=>{
  assert.equal(run([link],[s],[v,{...v,id:'w',slabId:'q'}]).evidence.length,0)
  const t={...s,id:'t'},rooms=[...items,...items.map(o=>({...o,ifcConnectorId:'t'}))]
  assert.equal(run([link],[s,t],[v],[s,t],[v],rooms).evidence.length,0)
  assert.deepEqual(run([]),{evidence:[],diagnostics:[]})
  assert.throws(()=>run([link,link]))
})
