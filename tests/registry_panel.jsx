// Render smoke for the H03 dialog (no Studio). Bundle like tests/site_panel.jsx:
// esbuild tests/registry_panel.jsx --bundle --platform=node --format=cjs --jsx=automatic --alias:studio-ui=./tests/stub-studio-ui.jsx \
//   --alias:react=$WEB/node_modules/react --alias:react-dom=$WEB/node_modules/react-dom --outfile=$OUT/registry_panel.cjs
// node $OUT/registry_panel.cjs examples/hospital100.json
import React from 'react'
import { renderToString } from 'react-dom/server'
import { readFileSync } from 'node:fs'
import { Registry } from '../panel/Registry.jsx'
const plan = JSON.parse(readFileSync(process.argv[2]))
const api = async () => ({})
const occupancy = {revision: 4, draftRevision: 1, beds: {
  'BED-001': {eligible: true, status: 'occupied', departmentId: 'D1', episode: {id: 'E1', departmentId: 'D1', surname: 'Marlow', givenName: 'Iris', status: 'active', bed: 'BED-001'}},
  'BED-002': {eligible: true, status: 'free', departmentId: 'D1'}}}
const full = {registryRevision: 5, role: 'coordinator',
  staff: [{id: 'S1', externalId: 'HR-1001', surname: 'Brook', givenName: 'Ada', departmentId: 'D1', role: 'nurse'},
          {id: 'S2', externalId: 'HR-1002', surname: 'Brook', givenName: 'Ada', departmentId: 'D2', role: 'nurse', revoked: true}],
  episodes: [{id: 'E1', externalId: 'EP-501', surname: 'Marlow', givenName: 'Iris', departmentId: 'D1', status: 'active', bed: 'BED-001'},
             {id: 'E2', externalId: 'EP-502', surname: 'Marlow', givenName: 'Ivy', departmentId: 'D1', status: 'active'},
             {id: 'E3', externalId: 'EP-601', surname: 'Thorne', givenName: 'Owen', departmentId: 'D2', status: 'discharged'}]}
const journal = [{seq: 3, kind: 'transfer', episodeId: 'E1', fromBed: 'BED-003', bed: 'BED-001', departments: ['D1']},
                 {seq: 1, kind: 'import', added: 5, updated: 0, departments: ['D1', 'D2']}]
let out = renderToString(<Registry api={api} role="coordinator" plan={plan} close={() => {}}
  initial={{data: full, occupancy, journal, staff: full.staff.slice(0, 1)}} />)
for (const text of ['Персонал и пациенты', 'Marlow Iris', 'Marlow Ivy', 'Разместить', 'Перевести', 'Выписать', 'BED-002',
                    'Импорт справочника', 'доступ отозван', 'Перевод', 'Отделение 1', 'Отделение 2', 'выписан'])
  if (!out.includes(text)) throw Error('coordinator view lacks ' + text)
const masked = {registryRevision: 5, role: 'observer', staff: [{id: 'S1', name: 'B.', masked: true, departmentId: 'D1', role: 'nurse'}],
  episodes: [{id: 'E1', name: 'M.', masked: true, departmentId: 'D1', status: 'active', bed: 'BED-001'}]}
out = renderToString(<Registry api={api} role="observer" plan={plan} close={() => {}}
  initial={{data: masked, occupancy, journal: [], viewer: {role: 'observer', staffId: ''}}} />)
for (const text of ['Marlow', 'Brook', 'Разместить', 'Импорт справочника']) if (out.includes(text)) throw Error('observer view shows ' + text)
if (!out.includes('data-episode="E1"') || !/M\./.test(out.split('data-episode="E1"')[1].slice(0, 200))) throw Error('observer masked name')
const nurse = {...full, role: 'nurse', departmentId: 'D1', episodes: full.episodes.slice(0, 2), staff: full.staff.slice(0, 1)}
out = renderToString(<Registry api={api} role="coordinator" plan={plan} close={() => {}}
  initial={{data: nurse, occupancy, journal, staff: full.staff.slice(0, 1), viewer: {role: 'nurse', staffId: 'S1'}}} />)
if (out.includes('Thorne') || out.includes('Импорт справочника') || !/Отделение (<!-- -->)?D1/.test(out)) throw Error('nurse view')
renderToString(<Registry api={api} role="tester" plan={{schema: 1, seed: 1, items: []}} close={() => {}} />)
console.log('Registry panel render smoke: coordinator, masked observer, department nurse, empty')
