// Render smoke for the H06 dialog (no Studio). Bundle like tests/site_panel.jsx.
import React from 'react'
import { renderToString } from 'react-dom/server'
import { History, bedCounts } from '../panel/History.jsx'
const c = bedCounts({a: 'occupied', b: 'free', c: 'closed', d: 'weird'})
if (c.occupied !== 1 || c.free !== 1 || c.closed !== 1 || c.unknown !== 1) throw Error('counts')
const initial = {list: {nowMs: 3600000, snapshots: [{atMs: 300000, reason: 'interval'}, {atMs: 480000, reason: 'before-window'}]},
  snap: {atMs: 300000, beds: {B1: 'occupied', B2: 'free'}, tasks: {'care:offered': 2}, rooms: {R001: 1}},
  metrics: {offers: 4, answered: 3, unanswered: 1, medianMs: 180000, unansweredPercentTenths: 250},
  forecast: {baselineCleaningMs: 1800000, variantCleaningMs: 900000, runs: [{seed: 1, baseline: {meanWaitMs: 1500000}, variant: {meanWaitMs: 600000}, deltaMeanWaitMs: -900000}]}}
const out = renderToString(<History api={async () => ({})} role="coordinator" close={() => {}} initial={initial} />)
for (const t of ['История и прогноз', '00:05:00', 'before-window', 'занято', 'care:offered 2', 'R001 1', 'медиана', '3.0', '25.0', 'Снимок перед окном', '-15.0', 'рабочий журнал не меняется', 'What-If · синтетическое приёмное отделение', 'Сравнить сценарии'])
  if (!out.includes(t)) throw Error('history lacks ' + t)
const obs = renderToString(<History api={async () => ({})} role="observer" close={() => {}} initial={initial} />)
if (obs.includes('Снимок перед окном') || obs.includes('Сравнить сценарии')) throw Error('observer can mark or run process comparisons')
console.log('History panel render smoke: points, snapshot, metrics, forecast, observer')
