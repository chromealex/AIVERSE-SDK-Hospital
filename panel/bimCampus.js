import {importBimPreview} from './bimImport.js'
import {attachVerticalConnectors} from './bimVertical.js'
import {inspectStairDimensions} from './bimStairDimensions.js'
import {inspectStairGeometry} from './bimStairGeometry.js'
import {inspectSlabOpenings} from './bimSlabOpenings.js'
import {inspectStairVoids} from './bimStairVoids.js'
import {inspectStairParts} from './bimStairParts.js'

const GUID=/^[0-3][0-9A-Za-z_$]{21}$/
const order=(a,b)=>a.id<b.id?-1:a.id>b.id?1:0
const require=(ok,message)=>{if(!ok)throw new Error(message)}
// Keep the single-building geometry owner. Partition by explicit IFC ancestry;
// only placement/vertical datum is added here, never a new room/door solver.
export function importBimCampus(data) {
  require(data?.schema===1&&data.format==='aiverse-bim'&&data.synthetic===true&&data.units==='m'&&['IFC4','IFC2X3'].includes(data.ifcSchema),'Ожидается синтетический AIVERSE BIM JSON в метрах')
  for(const key of ['buildings','storeys','spaces','doors','diagnostics'])require(Array.isArray(data[key]),'Некорректный BIM: '+key)
  require(data.buildings.length>=1&&data.buildings.length<=16&&data.storeys.length<=496&&data.spaces.length<=2048&&data.doors.length<=4096&&data.diagnostics.length<=8192,'Превышены ограничения BIM кампуса')
  const vertical=data.verticalConnectors===undefined?[]:data.verticalConnectors
  require(Array.isArray(vertical)&&vertical.length<=512,'Некорректный список вертикальных связей')
  const ids=new Set()
  for(const r of [...data.buildings,...data.storeys,...data.spaces,...data.doors,...vertical]) {
    require(typeof r?.id==='string'&&r.id.length===22&&GUID.test(r.id)&&!ids.has(r.id),'Некорректный или повторный IFC GlobalID')
    ids.add(r.id)
  }
  const buildings=[...data.buildings].sort(order), buildingIds=new Set(buildings.map(b=>b.id))
  const storeys=new Map(data.storeys.map(s=>[s.id,s]))
  require(data.storeys.every(s=>buildingIds.has(s.building)&&Number.isFinite(s.elevation)),'Неизвестный корпус или отметка этажа')
  require([...data.spaces,...data.doors].every(r=>storeys.has(r.storey)),'Объект не связан с известным этажом')
  const offLevel=[]
  const alignedSpaces=data.spaces.filter(r=>{
    if(!Array.isArray(r.bounds)||r.bounds.length!==6||!r.bounds.every(Number.isFinite))return true
    if(Math.abs(r.bounds[4]-storeys.get(r.storey).elevation)<=.005)return true
    offLevel.push({id:r.id,reason:'Отметка пола помещения отличается от отметки этажа'});return false
  })
  const parts=buildings.map(b=>{
    const levels=data.storeys.filter(s=>s.building===b.id)
    const levelIds=new Set(levels.map(s=>s.id))
    return importBimPreview({...data,buildings:[b],storeys:levels,spaces:alignedSpaces.filter(s=>levelIds.has(s.storey)),doors:data.doors.filter(d=>levelIds.has(d.storey)),diagnostics:[]})
  })
  const datum=[Math.min(...parts.map(p=>p.plan.bimSource.originM[0])),Math.min(...parts.map(p=>p.plan.bimSource.originM[1])),Math.min(...data.storeys.map(s=>s.elevation))]
  const plan={schema:1,seed:204,buildings:[],levels:[],items:[],bimSource:{schema:1,ifcSchema:data.ifcSchema,originM:datum.slice(0,2),verticalDatumM:datum[2]}}
  const diagnostics=data.diagnostics.map(d=>({id:String(d?.id??'IFC').slice(0,96),reason:String(d?.reason??'Неподдерживаемый элемент').slice(0,256)}))
  diagnostics.push(...offLevel.sort(order))
  for(const [index,part] of parts.entries()) {
    const p=part.plan,id=index===0?'main':'ifc-building-'+buildings[index].id
    const [ox,oy]=p.bimSource.originM
    const x=Math.round((ox-datum[0])*100),y=Math.round((oy-datum[1])*100)
    require(Number.isSafeInteger(x)&&Number.isSafeInteger(y)&&x>=0&&y>=0&&x<=500000&&y<=500000,'Корпус вне диапазона координат кампуса')
    plan.buildings.push({...p.buildings[0],id,site:{x,y,angle:0},ifcOriginM:[ox,oy]})
    let previous=null
    for(const level of p.levels) {
      const elevationCm=Math.round((level.ifcElevationM-datum[2])*100)
      require(Number.isSafeInteger(elevationCm)&&elevationCm>=0&&elevationCm<=100000,'Отметка этажа вне диапазона')
      require(previous===null||elevationCm-previous>=200,'Межэтажное расстояние меньше 2 м; геометрия не поддерживается')
      previous=elevationCm
      plan.levels.push({...level,building:id,elevationCm})
    }
    for(const item of p.items)plan.items.push({...item,building:id})
    diagnostics.push(...part.diagnostics)
  }
  const attached=attachVerticalConnectors(plan.items,vertical)
  plan.items=attached.items;diagnostics.push(...attached.diagnostics)
  const dimensions=inspectStairDimensions(vertical,plan.items,plan.levels)
  diagnostics.push(...dimensions.diagnostics)
  const geometry=inspectStairGeometry(vertical,dimensions.evidence,plan.items,alignedSpaces)
  diagnostics.push(...geometry.diagnostics)
  const voids=inspectSlabOpenings(data.slabOpenings===undefined?[]:data.slabOpenings,storeys,new Set([...ids,...data.doors.map(d=>d.openingId)]))
  diagnostics.push(...voids.diagnostics)
  const stairVoids=inspectStairVoids(data.stairVoidCandidates===undefined?[]:data.stairVoidCandidates,vertical,data.slabOpenings??[],geometry.evidence,voids.evidence,plan.items,alignedSpaces)
  diagnostics.push(...stairVoids.diagnostics)
  const stairParts=inspectStairParts(data.stairParts===undefined?[]:data.stairParts,plan.items,new Set([...ids,...data.doors.map(d=>d.openingId),...(data.slabOpenings??[]).flatMap(v=>[v?.id,v?.slabId])]),vertical)
  diagnostics.push(...stairParts.diagnostics)
  return {plan,diagnostics,stairPartEvidence:stairParts.evidence,stairVoidEvidence:stairVoids.evidence,slabOpeningEvidence:voids.evidence,stairGeometryEvidence:geometry.evidence,stairDimensionEvidence:dimensions.evidence,verticalConnectorCount:attached.verticalConnectorCount,buildingCount:plan.buildings.length,levelCount:plan.levels.length,roomCount:parts.reduce((n,p)=>n+p.roomCount,0),doorCount:parts.reduce((n,p)=>n+p.doorCount,0)}
}
