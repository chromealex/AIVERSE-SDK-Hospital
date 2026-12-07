// Preview only: imported part evidence is not a complete stair assembly.
const kinds=new Set(['landing','handrail','guardrail','balustrade','post'])
const rails=new Set(['handrail','guardrail','balustrade'])
const validId=id=>typeof id==='string'&&id.length===22&&/^[0-3][0-9A-Za-z_$]{21}$/.test(id)
const vec=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0)
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
function oriented(box){
  if(!vec(box?.centerM)||box.centerM.some(x=>Math.abs(x)>1e8)||!vec(box.halfExtentsM)||box.halfExtentsM.some(x=>x<=.5e-6||x>5000)||!Array.isArray(box.axes)||box.axes.length!==3||!box.axes.every(vec))return null
  const a=box.axes
  if(a.some((u,i)=>a.some((v,j)=>Math.abs(dot(u,v)-(i===j?1:0))>1e-8))||Math.abs(dot(cross(a[0],a[1]),a[2])-1)>1e-8)return null
  const dims=box.halfExtentsM.map(x=>2*x),max=Math.max(...dims),axis=dims.indexOf(max)
  const angle=dims.filter(x=>Math.abs(x-max)<=1e-6).length===1?Math.asin(Math.min(1,Math.abs(a[axis][2])))*180/Math.PI:null
  return {dims,angle}
}
export function inspectStairParts(records,items,occupied,connectors=[]){
  if(!Array.isArray(records)||records.length>2048)throw new Error('Некорректный список деталей лестниц IFC')
  const stairs=new Set(items.filter(o=>o.connector==='stairs'&&o.ifcConnectorId).map(o=>o.ifcConnectorId))
  const ids=new Set(occupied),flights=new Map(),evidence=[],diagnostics=[],acceptedRails=new Map()
  for(const c of connectors){
    if(c.stairFlightId===undefined)continue
    if(!validId(c.stairFlightId)||ids.has(c.stairFlightId)||c.kind!=='stairs')throw new Error('Некорректный или повторный ID лестничного марша IFC')
    ids.add(c.stairFlightId)
    if(stairs.has(c.id))flights.set(c.id,c.stairFlightId)
  }
  for(const r of records){
    if(!validId(r?.id)||ids.has(r.id))throw new Error('Некорректный или повторный ID детали лестницы')
    ids.add(r.id)
  }
  // Parents first, independently of JSON record order.
  for(const r of [...records.filter(r=>r.kind!=='post'),...records.filter(r=>r.kind==='post')]){
    const b=r.bounds,box=r.source==='ifc-aggregate-oriented-box'&&r.kind!=='landing'&&b===undefined?oriented(r.orientedBox):null
    const dims=box?box.dims:r.source==='ifc-aggregate-rectangular-solid'&&r.orientedBox===undefined&&Array.isArray(b)&&b.length===6&&b.every(Number.isFinite)?[b[2]-b[0],b[3]-b[1],b[5]-b[4]]:[]
    const parent=acceptedRails.get(r.railId)
    const linkOk=(r.flightId===undefined||(r.kind!=='landing'&&validId(r.flightId)&&flights.get(r.connectorId)===r.flightId))&&
      (r.kind==='post'?parent&&parent.connectorId===r.connectorId&&parent.flightId===r.flightId:r.railId===undefined)
    if(!validId(r.connectorId)||!stairs.has(r.connectorId)||!kinds.has(r.kind)||!linkOk||dims.length!==3||!dims.every(x=>Number.isFinite(x)&&x>1e-6)){
      diagnostics.push({id:r.id,reason:'Не подтверждена геометрия или принадлежность детали лестницы IFC'});continue
    }
    const entry={id:r.id,connectorId:r.connectorId,kind:r.kind,widthM:dims[0],depthM:dims[1],heightM:dims[2]}
    if(box){entry.oriented=true;entry.inclinationDeg=box.angle}
    if(r.flightId!==undefined)entry.flightId=r.flightId
    if(r.railId!==undefined)entry.railId=r.railId
    evidence.push(entry)
    if(rails.has(r.kind))acceptedRails.set(r.id,entry)
  }
  const order=(a,b)=>a.id<b.id?-1:a.id>b.id?1:0
  return {evidence:evidence.sort(order),diagnostics:diagnostics.sort(order)}
}
