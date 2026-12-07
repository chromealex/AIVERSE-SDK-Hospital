import test from 'node:test'
import assert from 'node:assert/strict'
import {inspectStairParts} from '../panel/bimStairParts.js'
const id=n=>String(n).padStart(22,'0')
const stair=id(1),r={id:id(2),connectorId:stair,kind:'landing',source:'ifc-aggregate-rectangular-solid',bounds:[0,0,2,1,3,3.2]}
const items=[{connector:'stairs',ifcConnectorId:stair}]
const run=(rs,rooms=items,occupied=new Set([stair]))=>inspectStairParts(rs,rooms,occupied)
test('valid explicit parts are sorted and preview does not mutate plan',()=>{
  const before=JSON.stringify(items),rail={...r,id:id(3),kind:'handrail'}
  const out=run([rail,r]);assert.equal(out.evidence.length,2);assert.deepEqual(out.diagnostics,[])
  assert.equal(out.evidence[0].widthM,2);assert.ok(Math.abs(out.evidence[0].heightM-.2)<1e-9)
  assert.deepEqual(run([r,rail]),out);assert.equal(JSON.stringify(items),before)
})
test('unsupported source, bounds, kind and absent owner are diagnosed',()=>{
  for(const x of [{...r,source:'guessed'},{...r,kind:'unknown'},{...r,bounds:[0,0,0,1,3,3.2]},{...r,bounds:[-1e308,0,1e308,1,0,1]},{...r,connectorId:id(9)}]){
    const out=run([x]);assert.equal(out.evidence.length,0);assert.equal(out.diagnostics.length,1)
  }
  assert.equal(run([r],[{connector:'lift',ifcConnectorId:stair}]).evidence.length,0)
})
test('identity collisions and budget rejected; legacy remains unchanged',()=>{
  assert.throws(()=>run([r,r]));assert.throws(()=>run([{...r,id:stair}]))
  assert.throws(()=>run([r],items,new Set([r.id])));assert.throws(()=>run(Array(2049).fill(r)))
  assert.deepEqual(run([]),{evidence:[],diagnostics:[]})
})
