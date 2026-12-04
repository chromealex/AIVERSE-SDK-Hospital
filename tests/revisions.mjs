import test from 'node:test'
import assert from 'node:assert/strict'
import {preset} from '../panel/plan.js'
import {equalPlan,comparePlans,mergePlans} from '../panel/revisions.js'
const edit=(plan,id,patch)=>({...plan,items:plan.items.map(o=>o.id===id?{...o,...patch}:o)})
test('distinct object edits merge; shared changes need explicit resolution',()=>{
 const base=preset(false),local=edit(base,'BED-1',{name:'Local'}),remote=edit(base,'R204',{name:'Remote'})
 const result=mergePlans(base,local,remote)
 assert.equal(result.conflicts.length,0)
 assert.equal(result.plan.items.find(o=>o.id==='BED-1').name,'Local')
 assert.equal(result.plan.items.find(o=>o.id==='R204').name,'Remote')
 const conflict=mergePlans(base,local,edit(base,'BED-1',{name:'Remote'}))
 assert.equal(conflict.plan,null)
 assert.deepEqual(conflict.conflicts.map(c=>c.key),['item:BED-1'])
 assert.equal(mergePlans(base,local,edit(base,'BED-1',{name:'Remote'}),{'item:BED-1':'local'}).plan.items.find(o=>o.id==='BED-1').name,'Local')
 assert.equal(comparePlans(base,local).length,1)
 assert.ok(equalPlan({a:1,b:2},{b:2,a:1}))
})
test('delete versus edit, metadata collision and no common ancestor',()=>{
 const base=preset(false),local={...base,items:base.items.filter(o=>o.id!=='BED-1'),levels:[{level:2}]}
 const remote={...edit(base,'BED-1',{name:'Remote'}),levels:[{level:3}]}
 const m=mergePlans(base,local,remote)
 assert.equal(m.plan,null)
 assert.deepEqual(new Set(m.conflicts.map(c=>c.key)),new Set(['item:BED-1','field:levels']))
 const resolved=mergePlans(base,local,remote,{'item:BED-1':'remote','field:levels':'local'})
 assert.ok(resolved.plan.items.some(o=>o.id==='BED-1'))
 assert.deepEqual(resolved.plan.levels,[{level:2}])
 assert.equal(mergePlans(null,local,remote).plan,null)
})
test('disjoint additions and item order are preserved without duplicate IDs',()=>{
 const base={items:[{id:'a'},{id:'b'}]},local={items:[{id:'b'},{id:'a'},{id:'c'}]},remote={items:[{id:'a'},{id:'b'},{id:'d'}]}
 assert.deepEqual(mergePlans(base,local,remote).plan.items.map(o=>o.id),['b','a','d','c'])
})
