// Render smoke for the H04 dialog (no Studio). Bundle like tests/site_panel.jsx; run with examples/hospital100.json.
import React from 'react'
import { renderToString } from 'react-dom/server'
import { readFileSync } from 'node:fs'
import { Work } from '../panel/Work.jsx'
const plan = JSON.parse(readFileSync(process.argv[2]))
const api = async () => ({})
const staff = [{id: 'S1', surname: 'Brook', givenName: 'Ada', departmentId: 'D1', role: 'nurse'}, {id: 'S2', surname: 'Cole', givenName: 'Bea', departmentId: 'D1', role: 'nurse'}]
const data = {workRevision: 7, nowMs: 300000, role: 'coordinator', config: {},
  tasks: [{id: 'T1', kind: 'care', title: 'Vitals round', status: 'offered', departmentId: 'D1', candidates: ['S1', 'S2']},
          {id: 'T2', kind: 'transfer', title: 'Transfer', status: 'requested', departmentId: 'D1', toDepartment: 'D2', fromBed: 'BED-001', bed: 'BED-021',
           episode: {id: 'E1', surname: 'Marlow', givenName: 'Iris'}},
          {id: 'T3', kind: 'cleaning', title: 'Cleaning', status: 'accepted', departmentId: 'D1', bed: 'BED-001', assignee: 'S2', assigneePerson: staff[1]}],
  notices: [{id: 'N1', kind: 'unaccepted', taskId: 'T1', departmentId: 'D1', atMs: 300000, acknowledged: false},
            {id: 'N2', kind: 'handover', shiftId: 'SH1', from: 'S1', tasks: ['T1'], departmentId: 'D1', atMs: 6300000, acknowledged: false}],
  shifts: [{id: 'SH1', departmentId: 'D1', startMs: 0, endMs: 7200000, staff: ['S1', 'S2'], status: 'open'}]}
const board = {staff: [{id: 'S1', surname: 'Brook', givenName: 'Ada', departmentId: 'D1', onDuty: true, room: 'R001', tasks: [{id: 'T1', kind: 'care', status: 'offered'}]}],
  patients: [{id: 'E1', surname: 'Marlow', givenName: 'Iris', departmentId: 'D1', bed: 'BED-001', room: 'R001'}]}
const page = (tab, viewer) => renderToString(<Work api={api} role="coordinator" plan={plan} close={() => {}} initial={{data, board, people: {staff}, tab, viewer}} />)
let out = page('tasks', {role: 'coordinator'})
for (const t of ['Задачи и смены', '00:05:00', 'Vitals round', 'Предложить', 'Подтвердить приём', 'Отменить', 'Запросить перевод', 'Создать'])
  if (!out.includes(t)) throw Error('tasks lacks ' + t)
out = page('tasks', {role: 'nurse', staffId: 'S1', departmentId: 'D1'})
if (!out.includes('Принять') || out.includes('Подтвердить приём') || out.includes('Создать')) throw Error('nurse actions')
out = page('board', {role: 'coordinator'})
for (const t of ['Brook Ada', 'на смене', 'сейчас в R001', 'Marlow Iris', 'койка BED-001']) if (!out.includes(t)) throw Error('board lacks ' + t)
out = page('notices', {role: 'coordinator'})
if (!out.includes('Не принята 5 мин') || !out.includes('Передача смены') || !out.includes('Принять смену')) throw Error('notices')
out = page('shifts', {role: 'coordinator'})
if (!out.includes('SH1') || !out.includes('Открыть смену') || !out.includes('02:00:00')) throw Error('shifts')
out = page('tasks', {role: 'observer'})
for (const t of ['Предложить', 'Принять', 'Создать', 'Запросить перевод', '+1 мин']) if (out.includes(t)) throw Error('observer shows ' + t)
console.log('Work panel render smoke: tasks (coordinator, nurse, observer), board, notices, shifts')
