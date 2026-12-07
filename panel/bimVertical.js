// H15c: explicit association only. Never infer a vertical edge from geometry.
const GUID=/^[0-3][0-9A-Za-z_$]{21}$/
const validId=id=>typeof id==='string'&&id.length===22&&GUID.test(id)
export function attachVerticalConnectors(items,records) {
  if(!Array.isArray(records)||records.length>512)throw new Error('Некорректный список вертикальных связей')
  const rooms=new Map(items.filter(o=>o.kind==='room'&&o.ifcGlobalId).map(o=>[o.ifcGlobalId,o]))
  const ids=new Set(), candidates=[], claims=new Map(),diagnostics=[]
  const reject=(r,reason)=>diagnostics.push({id:String(r?.id??'IFC').slice(0,96),reason})
  for(const r of records) {
    if(!validId(r?.id)||ids.has(r.id))throw new Error('Некорректный или повторный ID вертикальной связи')
    ids.add(r.id)
  }
  for(const r of [...records].sort((a,b)=>a.id<b.id?-1:1)) {
    if(!['stairs','lift'].includes(r.kind)||!Array.isArray(r.spaceIds)||r.spaceIds.length<2||r.spaceIds.length>31||
       !r.spaceIds.every(validId)||new Set(r.spaceIds).size!==r.spaceIds.length) {
      reject(r,'Неоднозначная вертикальная связь IFC');continue
    }
    const landings=r.spaceIds.map(id=>rooms.get(id))
    if(landings.some(o=>!o||o.connector||o.connectorId)) {
      reject(r,'Отсутствует площадка или уже назначена связь');continue
    }
    landings.sort((a,b)=>a.level-b.level)
    if(new Set(landings.map(o=>o.building??'main')).size!==1||
       new Set(landings.map(o=>o.level)).size!==landings.length||
       landings.some((o,i)=>i>0&&r.kind==='stairs'&&o.level!==landings[i-1].level+1)) {
      reject(r,'Площадки должны быть в одном корпусе на разных этажах; лестница — без пропусков');continue
    }
    candidates.push({r,landings})
    for(const o of landings)claims.set(o.id,(claims.get(o.id)||0)+1)
  }
  const metadata=new Map()
  let verticalConnectorCount=0
  for(const {r,landings} of candidates) {
    if(landings.some(o=>claims.get(o.id)!==1)) {
      reject(r,'Одна площадка относится к нескольким вертикальным связям');continue
    }
    ++verticalConnectorCount
    for(const o of landings)metadata.set(o.id,{connector:r.kind,connectorId:'ifc-vertical-'+r.id,
      ifcConnectorId:r.id,ifcLandingCount:landings.length})
  }
  return {items:items.map(o=>metadata.has(o.id)?{...o,...metadata.get(o.id)}:o),diagnostics,verticalConnectorCount}
}
