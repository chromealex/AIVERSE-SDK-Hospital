// Bundle with Studio Web esbuild like tests/site_panel.jsx.
import React from 'react'
import {renderToString} from 'react-dom/server'
import {CommandCenter} from '../panel/CommandCenter.jsx'
const beds={total:10,occupied:5,free:2,closed:1,unknown:2,capacity:9}
const initial={schema:1,synthetic:true,requestedWindowMinutes:60,nowMs:3600000,fromMs:0,
  revisions:{draft:2,published:1,occupancy:3,registry:2,work:5,stock:1,flow:1,services:0},
  sourcePresent:{draft:true,occupancy:true,registry:true,work:true,stock:true,flow:true,services:false,history:false},
  beds,departments:[{id:'D1',name:'Отделение 1',beds,staff:4,onDuty:2,activeEpisodes:5,openTasks:3,escalatedOpenTasks:1}],
  staff:4,onDuty:2,activeEpisodes:5,openTasks:3,escalatedOpenTasks:1,waiting:2,queues:[{point:'Lab',waiting:2}],
  lowStockItems:1,openStockRequests:1,closedConnectors:1,reservedItems:0,issuedItems:1,overdueEquipment:0,
  response:{offers:4,answered:2,unanswered:2,medianMs:120000},
  finance:{knownCents:10000,tasksCents:10000,repairsCents:0,tasksWithoutRate:1},
  trend:[{atMs:300000,beds}]}
const props={api:async()=>({}),close:()=>{},openHistory:()=>{},initial}
const html=renderToString(<CommandCenter {...props} role="coordinator"/>)
for(const text of ['Hospital Command Center','Не инициализированы источники','Отделение 1','Требует внимания','Lab',
  'Рабочий план отличается','What-If и оптимизация','История и прогноз коек','data-state="unknown"'])
  if(!html.includes(text)) throw Error('missing '+text)
for(const role of ['observer','nurse','finance','relative'])
  if(renderToString(<CommandCenter {...props} role={role}/>)) throw Error('unexpected role '+role)
console.log('Command Center SSR smoke PASS')
