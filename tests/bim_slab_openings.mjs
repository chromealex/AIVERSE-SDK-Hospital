import test from 'node:test'
import assert from 'node:assert/strict'
import {inspectSlabOpenings} from '../panel/bimSlabOpenings.js'
const id=n=>String(n).padStart(22,'0')
const r={id:id(1),slabId:id(2),storey:id(3),slabBounds:[0,0,10,10,3,3.3],bounds:[1,2,4,5,2.9,3.4]}
const run=rs=>inspectSlabOpenings(rs,new Map([[id(3),{}]]),new Set([id(3)]))
test('valid through void returns preview-only dimensions',()=>{
  const before=JSON.stringify(r),out=run([r]);assert.equal(out.evidence.length,1);assert.deepEqual(out.diagnostics,[])
  assert.equal(out.evidence[0].widthM,3);assert.ok(Math.abs(out.evidence[0].thicknessM-.3)<1e-9);assert.equal(JSON.stringify(r),before)
})
test('reject partial depth and edge notches, unknown level, overlapping or inconsistent slab group',()=>{
  for(const rs of [[{...r,bounds:[1,2,4,5,3.1,3.4]}],[{...r,bounds:[0,2,4,5,2.9,3.4]}],[{...r,storey:id(4)}],[r,{...r,id:id(4)}],[r,{...r,id:id(4),slabBounds:[0,0,11,10,3,3.3],bounds:[6,6,8,8,2.9,3.4]}]]){
    const out=run(rs);assert.equal(out.evidence.length,0);assert.equal(out.diagnostics.length,1)
  }
})
test('multiple disjoint voids and legacy; conflicting identities reject',()=>{
  assert.deepEqual(run([]),{evidence:[],diagnostics:[]})
  assert.equal(run([r,{...r,id:id(4),bounds:[6,6,8,8,2.9,3.4]}]).evidence.length,2)
  assert.throws(()=>run([r,r]));assert.throws(()=>run([{...r,id:id(3)}]));assert.throws(()=>run([{...r,id:r.slabId}]))
})
