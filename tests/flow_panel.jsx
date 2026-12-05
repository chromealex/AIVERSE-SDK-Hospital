// Render smoke for the H05 dialog (no Studio). Bundle like tests/site_panel.jsx; run with examples/hospital100.json.
import React from 'react'
import { renderToString } from 'react-dom/server'
import { readFileSync } from 'node:fs'
import { Flow, connectors, movable } from '../panel/Flow.jsx'
const plan = JSON.parse(readFileSync(process.argv[2]))
if (!movable(plan).some(o => o.kind === 'wheelchair')) throw Error('wheelchairs')
const tower = {items: [{id: 'C1', kind: 'room', code: 'C1', connector: 'lift', connectorId: 'A'}, {id: 'S', kind: 'room', code: 'S', connector: 'stairs', connectorId: 'ST'},
  {id: 'D', kind: 'door', code: 'DOOR-1'}], site: {connections: [{id: 'SKY'}]}}
const names = connectors(tower).map(([, n]) => n)
if (names.join('|') !== 'Лифт A|Дверь DOOR-1|Переход SKY|Лестница ST') throw Error('connectors ' + names)
const data = {flowRevision: 3, closures: {A: {reason: 'maintenance'}}, rules: {ST: ['staff']},
  reservations: [{id: 'RS1', item: 'WC-1', status: 'reserved', holderId: 'E1', fromMs: 600000, toMs: 1800000}, {id: 'RS2', item: 'WC-2', status: 'issued', holderId: 'E2', fromMs: 0, toMs: 60000}]}
const route = {reachable: true, seconds: 150, steps: [{kind: 'door', via: 'DOOR-1', seconds: 30}, {kind: 'lift', via: 'A', seconds: 45}]}
let out = renderToString(<Flow api={async () => ({})} role="coordinator" plan={tower} close={() => {}} initial={{data, route}} />)
if (!/150(<!-- -->)? с/.test(out)) throw Error('route seconds')
for (const t of ['Маршруты и резервы', 'лифт A (45 с)', 'закрыто', 'только: Персонал', 'Открыть', 'Выдать', 'Вернуть', 'Зарезервировать'])
  if (!out.includes(t)) throw Error('coordinator lacks ' + t)
out = renderToString(<Flow api={async () => ({})} role="observer" plan={tower} close={() => {}} initial={{data: {...data, reservations: data.reservations.map(({holderId, ...r}) => r)}, route: {reachable: false}}} />)
for (const t of ['Открыть', 'Выдать', 'Зарезервировать', 'E1']) if (out.includes(t)) throw Error('observer shows ' + t)
if (!out.includes('Маршрута нет')) throw Error('unreachable text')
console.log('Flow panel render smoke: connectors, route, closures, rules, reservations, observer')
