// Render smoke for the H07 dialog (no Studio).
import React from 'react'
import { renderToString } from 'react-dom/server'
import { Stock } from '../panel/Stock.jsx'
const initial = {data: {stockRevision: 4, items: [{sku: 'GLV-M', name: 'Gloves M', unit: 'box', qty: 3, min: 4}], requests: [{id: 'RQ1', sku: 'GLV-M', qty: 5, status: 'open'}]},
  board: {points: [{point: 'Lab', calling: 'L101', desk: '2', waiting: 1}]}, proposal: {id: 'V1', sku: 'GLV-M', qty: 2, status: 'proposed'}}
let out = renderToString(<Stock api={async () => ({})} role="coordinator" close={() => {}} initial={initial} />)
for (const t of ['Склад и очередь', 'Gloves M', 'мало', 'RQ1', 'Получить', 'Сохранить позицию', 'Голосовое действие', 'Подтвердить', 'L101', 'окно 2', 'Вызвать'])
  if (!out.includes(t)) throw Error('stock lacks ' + t)
out = renderToString(<Stock api={async () => ({})} role="observer" close={() => {}} initial={{...initial, proposal: null}} />)
for (const t of ['Списать 1', 'Получить', 'Голосовое действие', 'Вызвать', 'Талон']) if (out.includes(t)) throw Error('observer shows ' + t)
if (!out.includes('L101')) throw Error('observer board')
console.log('Stock panel render smoke: stock, requests, voice confirmation, queue board, observer')
