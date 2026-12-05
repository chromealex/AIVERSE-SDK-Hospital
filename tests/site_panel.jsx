// Render smoke for the site view and inspector (no Studio). Bundle with Studio Web esbuild:
// esbuild tests/site_panel.jsx --bundle --platform=node --format=cjs --jsx=automatic --alias:studio-ui=tests/stub-studio-ui.jsx \
//   --alias:react=$WEB/node_modules/react --alias:react-dom=$WEB/node_modules/react-dom --outfile=$OUT/site_panel.cjs
// node $OUT/site_panel.cjs examples/campus.json
import React from 'react'
import { renderToString } from 'react-dom/server'
import { readFileSync } from 'node:fs'
import { SiteView, SiteInspector } from '../panel/Site.jsx'
const plan = JSON.parse(readFileSync(process.argv[2]))
const summary = { buildings: [], connections: [{id:'SKY',kind:'skybridge',lengthCm:3577,from:'C2',to:'H2-B'}],
  helipads: [{id:'HP-G',x:1500,y:6000,elevationCm:0,safetyHalfCm:1050,approachLengthCm:4000,approachSlopePct:12},{id:'HP-R',x:3800,y:1200,elevationCm:1080,safetyHalfCm:1050,approachLengthCm:4000,approachSlopePct:12}],
  parking: [{id:'P-STAFF',capacity:13,rows:2,perRow:7,accessibleMax:6},{id:'P-AMB',capacity:2,rows:1,perRow:2,accessibleMax:0}],
  roads: [{id:1,type:'street_2',halfWidthCm:600,lengthCm:3000,forward:true,backward:true,drivable:true,line:[{x:-4000,y:400},{x:-1000,y:400}]}],
  dropoffs: [{id:'AMB-1',x:-400,y:760,walkCm:670,driveInS:7,driveOutS:7}] }
const issues = [{id:'HP-R',message:'Пример',site:true}]
let out = renderToString(<SiteView plan={plan} summary={summary} selected="B2" issues={issues} />)
if (!out.includes('Диагностический корпус') || !out.includes('<polygon')) throw Error('view')
for (const selected of ['', 'B2', 'main', 'SKY', 'PATH', 'HP-G', 'HP-R', 'road:1', 'road:2', 'GATE-W', 'AMB-1', 'P-STAFF', 'P-AMB']) {
  out = renderToString(<SiteInspector plan={plan} summary={summary} issues={issues} selected={selected} select={()=>{}} change={()=>true}
    openBuilding={()=>{}} api={async()=>({lots:[]})} role="tester" pending={false} flash={()=>{}} />)
  if (!out.includes('Территория')) throw Error('inspector ' + selected)
}
const empty = { schema: 1, seed: 1, items: [] }
renderToString(<SiteView plan={empty} summary={null} selected="" issues={[]} />)
renderToString(<SiteInspector plan={empty} summary={null} issues={[]} selected="" select={()=>{}} change={()=>true} openBuilding={()=>{}} api={async()=>({lots:[]})} role="observer" pending flash={()=>{}} />)
console.log('Site panel render smoke: view + 13 inspector selections + empty plan')
