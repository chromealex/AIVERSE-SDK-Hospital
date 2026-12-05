import test from 'node:test'
import assert from 'node:assert/strict'
import {parseRecords,viewerArgs,freeBeds,episodeRows,journalText} from '../panel/registry.js'

test('records from lines and JSON, with explicit errors', () => {
  assert.deepEqual(parseRecords('staff;N-17;Dana Reed;D1;nurse\nepisode;EP-1;John Carter;D1'), [
    {kind:'staff',externalId:'N-17',name:'Dana Reed',departmentId:'D1',role:'nurse'},
    {kind:'episode',externalId:'EP-1',name:'John Carter',departmentId:'D1'}])
  assert.equal(parseRecords('[{"kind":"episode","externalId":"E","name":"A","departmentId":"D1"}]').length,1)
  assert.throws(()=>parseRecords(''),/Нет записей/)
  assert.throws(()=>parseRecords('bed;1;x;D1'),/staff или episode/)
  assert.throws(()=>parseRecords('episode;1;x'),/Строка 1/)
})
test('viewer arguments carry staffId only for a nurse', () => {
  assert.deepEqual(viewerArgs({role:'nurse',staffId:'S-N-17'}),{role:'nurse',staffId:'S-N-17'})
  assert.deepEqual(viewerArgs({role:'observer',staffId:'S-N-17'}),{role:'observer'})
})
test('free beds, episode rows and journal lines', () => {
  const view={beds:[{id:'B1',status:'free',departmentId:'D1',roomId:'R1'},{id:'B2',status:'occupied',departmentId:'D1',roomId:'R1',episodeId:'E-2'},
    {id:'B3',status:'free',departmentId:'D2',roomId:'R9'}],episodes:[{id:'E-2',departmentId:'D1',bed:'B2',name:'x'},{id:'E-1',departmentId:'D1',name:'y'}]}
  assert.deepEqual(freeBeds(view,'D1').map(b=>b.id),['B1'])
  assert.deepEqual(freeBeds(view).map(b=>b.id),['B1','B3'])
  assert.deepEqual(episodeRows(view).map(e=>[e.id,e.room]),[['E-1',undefined],['E-2','R1']])
  assert.equal(journalText({action:'placement_transfer',episodeId:'E-1',from:'B1',to:'B3',staffId:'S-N-17'}),'Перевод E-1 · B1 → B3 · S-N-17')
  assert.equal(journalText({action:'import',importId:'seed',added:2,updated:0,byDepartment:{D1:2}}),'Импорт seed: +2, изменено 0 · D1 2')
})
