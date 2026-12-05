// Render smoke for the Devices dialog (no Studio). Bundle like tests/site_panel.jsx and run with examples/hospital100.json.
import React from 'react'
import { renderToString } from 'react-dom/server'
import { readFileSync } from 'node:fs'
import { Devices } from '../panel/Devices.jsx'
const plan = JSON.parse(readFileSync(process.argv[2]))
const api = async () => ({})
const data = {devicesRevision: 9, role: 'coordinator', config: {}, discovered: [{identity: 'ibeacon:aa:1:2', format: 'ibeacon', profile: '', receiver: 'gw-1', rssi: -60, timeMs: 1000}],
  profiles: [{id: 'generic-json', kind: 'envelope', vendor: 'AIVERSE', model: 'Generic bridge', notes: 'Array of sightings'}],
  alerts: [{seq: 4, deviceId: 'DEV3', kind: 'button', value: 1, timeMs: 5000, acknowledged: false}],
  devices: [
    {id: 'DEV1', label: 'Gateway R001', kind: 'receiver', status: 'active', room: 'R001', last: {timeMs: 9000}},
    {id: 'DEV2', label: 'Badge 1', kind: 'badge', status: 'active', presence: {zone: 'R011', sinceMs: 7000}, battery: {percent: 40},
     assignedTo: {type: 'staff', id: 'S1', person: {surname: 'Brook', givenName: 'Ada'}}, last: {timeMs: 9500}},
    {id: 'DEV3', label: 'Band 1', kind: 'band', status: 'active', assignedTo: {type: 'episode', id: 'E1', person: {surname: 'Marlow', givenName: 'Iris'}}},
    {id: 'DEV4', label: 'Watch 7', kind: 'watch', status: 'active', vitals: {heartRate: 92}, assignedTo: {type: 'staff', id: 'S1', person: {surname: 'Brook', givenName: 'Ada'}}},
    {id: 'DEV5', label: 'Ward climate', kind: 'sensor', status: 'active', environment: {temperatureCenti: 2532, humidityCenti: 5573}, assignedTo: {type: 'room', id: 'R001'}}]}
const page = (role, tab, d = data) => renderToString(<Devices api={api} role={role} plan={plan} close={() => {}} initial={{data: d, people: {staff: [], episodes: []}, tab, now: 10000}} />)
let out = page('coordinator', 'devices')
for (const t of ['Устройства', 'Gateway R001', 'Brook Ada', 'R011', '40 %', 'пульс', '92', '25.3 °C', 'Списать', 'Назначить', 'Тревоги'])
  if (!out.includes(t)) throw Error('devices tab lacks ' + t)
out = page('coordinator', 'discovered')
if (!out.includes('ibeacon:aa:1:2') || !out.includes('Добавить шлюз')) throw Error('discovered tab')
out = page('coordinator', 'alerts')
if (!out.includes('Кнопка SOS') || !out.includes('Принять')) throw Error('alerts tab')
out = page('coordinator', 'profiles')
if (!out.includes('generic-json') || !out.includes('Загрузить профили')) throw Error('profiles tab')
const masked = {...data, discovered: [], devices: data.devices.map(d => d.assignedTo?.person ? {...d, vitals: undefined, assignedTo: {...d.assignedTo, person: {masked: true, name: 'B.'}}} : d)}
out = page('observer', 'devices', masked)
for (const t of ['Brook', 'Marlow', 'Списать', 'Назначить', 'Обнаруженные', 'Профили']) if (out.includes(t)) throw Error('observer shows ' + t)
renderToString(<Devices api={api} role="tester" plan={{schema: 1, seed: 1, items: []}} close={() => {}} />)
console.log('Devices panel render smoke: devices, discovered, alerts, profiles, masked observer, empty')
