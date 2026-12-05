import test from 'node:test'
import assert from 'node:assert/strict'
import {displayName, parseImport, placementRequest, identity, byDepartment, freeBeds} from '../panel/registry.js'

test('masked observer names are shown as returned, full names joined', () => {
  assert.equal(displayName({masked:true, name:'M.'}), 'M.')
  assert.equal(displayName({surname:'Marlow', givenName:'Iris'}), 'Marlow Iris')
  assert.equal(displayName(null), '—')
})
test('import file shape: id from file or fallback, both lists optional but not both empty', () => {
  assert.deepEqual(parseImport('{"importId":"a","episodes":[{"externalId":"E"}]}'),
    {importId:'a', staff:[], episodes:[{externalId:'E'}]})
  assert.equal(parseImport('{"staff":[{}]}', 'file.json').importId, 'file.json')
  assert.throws(() => parseImport('{"staff":[]}', 'x'), /Пустой/)
  assert.throws(() => parseImport('[1]'), /объект/)
  assert.throws(() => parseImport('nope'), /JSON/)
  assert.throws(() => parseImport('{"staff":[{}]}'), /importId/)
})
test('requests carry the nurse identity and optimistic revisions; transfer names the source bed', () => {
  assert.deepEqual(identity({role:'nurse', staffId:'S1'}), {role:'nurse', staffId:'S1'})
  assert.deepEqual(identity({role:'observer', staffId:'S1'}), {role:'observer'})
  const r = placementRequest({role:'nurse', staffId:'S1'}, 'transfer', {episodeId:'E1', bed:'B2', fromBed:'B1'},
    {draft:3, registry:7}, 'c1')
  assert.deepEqual(r, {action:'placement_set', role:'nurse', staffId:'S1', placement:'transfer', episodeId:'E1',
    bed:'B2', fromBed:'B1', commandId:'c1', revision:3, registryRevision:7})
  assert.equal('fromBed' in placementRequest({role:'coordinator'}, 'admit', {episodeId:'E1', bed:'B2'}, {draft:1, registry:1}, 'c'), false)
})
test('episodes group by department in plan order', () => {
  const plan = {departments:[{id:'D2', name:'Two'}, {id:'D1', name:'One'}]}
  const groups = byDepartment(plan, [{id:'E10', departmentId:'D1'}, {id:'E2', departmentId:'D1'}, {id:'E3', departmentId:'D2'}, {id:'E4', departmentId:'DX'}])
  assert.deepEqual(groups.map(g => [g.id, g.name, g.episodes.map(e => e.id)]),
    [['D2', 'Two', ['E3']], ['D1', 'One', ['E2', 'E10']], ['DX', 'DX', ['E4']]])
})
test('free beds exclude occupied, closed, placed and other departments', () => {
  const occupancy = {beds:{
    'BED-2':{eligible:true, status:'free', departmentId:'D1'},
    'BED-10':{eligible:true, status:'unknown', departmentId:'D1'},
    'BED-1':{eligible:true, status:'occupied', departmentId:'D1'},
    'BED-3':{eligible:true, status:'closed', departmentId:'D1'},
    'BED-4':{eligible:false, status:'unknown'},
    'BED-5':{eligible:true, status:'free', departmentId:'D2'},
  }}
  assert.deepEqual(freeBeds(occupancy, 'D1'), ['BED-2', 'BED-10'])
  assert.deepEqual(freeBeds(occupancy), ['BED-2', 'BED-5', 'BED-10'])
})
