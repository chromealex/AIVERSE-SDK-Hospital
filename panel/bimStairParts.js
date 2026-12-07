// Preview only: imported part evidence is not a complete stair assembly.
const kinds=new Set(['landing','handrail','guardrail','balustrade'])
const validId=id=>typeof id==='string'&&id.length===22&&/^[0-3][0-9A-Za-z_$]{21}$/.test(id)
export function inspectStairParts(records,items,occupied){
  if(!Array.isArray(records)||records.length>2048)throw new Error('Некорректный список деталей лестниц IFC')
  const stairs=new Set(items.filter(o=>o.connector==='stairs'&&o.ifcConnectorId).map(o=>o.ifcConnectorId))
  const ids=new Set(),evidence=[],diagnostics=[]
  for(const r of records){
    if(!validId(r?.id)||ids.has(r.id)||occupied.has(r.id))throw new Error('Некорректный или повторный ID детали лестницы')
    ids.add(r.id)
    const b=r.bounds
    const dims=Array.isArray(b)&&b.length===6&&b.every(Number.isFinite)?[b[2]-b[0],b[3]-b[1],b[5]-b[4]]:[]
    if(!validId(r.connectorId)||!stairs.has(r.connectorId)||!kinds.has(r.kind)||r.source!=='ifc-aggregate-rectangular-solid'||dims.length!==3||!dims.every(x=>Number.isFinite(x)&&x>1e-6)){
      diagnostics.push({id:r.id,reason:'Не подтверждена прямоугольная деталь или принадлежность лестнице IFC'});continue
    }
    evidence.push({id:r.id,connectorId:r.connectorId,kind:r.kind,widthM:dims[0],depthM:dims[1],heightM:dims[2]})
  }
  const order=(a,b)=>a.id<b.id?-1:a.id>b.id?1:0
  return {evidence:evidence.sort(order),diagnostics:diagnostics.sort(order)}
}
