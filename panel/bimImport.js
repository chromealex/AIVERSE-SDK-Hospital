// H15: convert a neutral BIM preview, never write working or published data.
const EPS=1e-6, GUID=/^[0-3][0-9A-Za-z_$]{21}$/
const fail=message=>{throw new Error(message)}
const name=(value,fallback)=>{
  const clean=String(value||fallback).replace(/[\r\n\t\0]/g,' ').trim()
  let out=''
  for(const c of clean) {
    if(new TextEncoder().encode(out+c).length>96) break
    out+=c
  }
  return out||fallback
}
const rect=b=>Array.isArray(b)&&b.length===6&&b.every(Number.isFinite)&&b[2]>b[0]&&b[3]>b[1]&&b[5]>b[4]
const near=(a,b)=>Math.abs(a-b)<=EPS
const within=(a,b,x,y)=>a>=x-EPS&&b<=y+EPS
const overlap=(a,b)=>a[0]<b[2]-EPS&&b[0]<a[2]-EPS&&a[1]<b[3]-EPS&&b[1]<a[3]-EPS
const overlapCm=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.d&&b.y<a.y+a.d
const boundsCm=(b,origin)=>[Math.round((b[0]-origin[0])*100),Math.round((b[1]-origin[1])*100),Math.round((b[2]-origin[0])*100),Math.round((b[3]-origin[1])*100)]
function item(record,kind,level,box) {
  const [x,y,x2,y2]=box
  return {id:'ifc-'+record.id,code:'IFC-'+record.id,kind,name:name(record.name,record.id),level,x,y,w:x2-x,d:y2-y,angle:0,ifcGlobalId:record.id}
}
function validBox(o) {return Math.abs(o.x)<=50000&&Math.abs(o.y)<=50000&&o.w>=0&&o.d>=0&&o.w<=5000&&o.d<=5000}
function edges(door,rooms) {
  const [x,y,x2,y2]=door
  const candidates=[]
  for(const axis of [0,1]) {
    const along=1-axis
    const vertical=r=>Math.abs(door[4]-r.bounds[4])<=0.05&&door[5]<=r.bounds[5]+EPS
    const lower=rooms.filter(r=>vertical(r)&&within(door[along],door[along+2],r.bounds[along],r.bounds[along+2])&&r.bounds[axis+2]>=door[axis]-EPS&&r.bounds[axis+2]<=door[axis+2]+EPS)
    const upper=rooms.filter(r=>vertical(r)&&within(door[along],door[along+2],r.bounds[along],r.bounds[along+2])&&r.bounds[axis]>=door[axis]-EPS&&r.bounds[axis]<=door[axis+2]+EPS)
    for(const a of lower)for(const b of upper)if(a!==b&&near(a.bounds[axis+2],b.bounds[axis])) {
      const at=a.bounds[axis+2], line=axis===0?[at,y,at,y2]:[x,at,x2,at]
      candidates.push({line,rooms:[a,b]})
    }
  }
  return candidates
}
function touches(r,d) {
  return d.x>=r.x&&d.y>=r.y&&d.x+d.w<=r.x+r.w&&d.y+d.d<=r.y+r.d&&
    ((!d.w&&(d.x===r.x||d.x===r.x+r.w))||(!d.d&&(d.y===r.y||d.y===r.y+r.d)))
}
export function importBimPreview(data) {
  if(!data||data.schema!==1||data.format!=='aiverse-bim'||data.synthetic!==true||data.units!=='m'||!['IFC4','IFC2X3'].includes(data.ifcSchema))fail('Ожидается синтетический AIVERSE BIM JSON в метрах')
  for(const k of ['buildings','storeys','spaces','doors','diagnostics'])if(!Array.isArray(data[k]))fail('Некорректный BIM: '+k)
  if(data.buildings.length!==1||!data.storeys.length||data.storeys.length>31||data.spaces.length>2048||data.doors.length>4096||data.diagnostics.length>8192)fail('Поддерживается один корпус, до 31 этажа, 2048 комнат и 4096 дверей')
  const ids=new Set()
  for(const r of [...data.buildings,...data.storeys,...data.spaces,...data.doors]) {
    if(!r||typeof r.id!=='string'||r.id.length!==22||!GUID.test(r.id)||ids.has(r.id))fail('Некорректный или повторный IFC GlobalID')
    ids.add(r.id)
  }
  const building=data.buildings[0]
  const storeys=[...data.storeys].sort((a,b)=>a.elevation-b.elevation||(a.id<b.id?-1:1))
  if(storeys.some((s,i)=>s.building!==building.id||!Number.isFinite(s.elevation)||(i>0&&near(s.elevation,storeys[i-1].elevation))))fail('Неоднозначные этажи или корпус')
  const levels=new Map(storeys.map((s,i)=>[s.id,i+1]))
  const valid=data.spaces.filter(s=>rect(s.bounds)&&levels.has(s.storey))
  if(!valid.length)fail('Нет поддерживаемых помещений')
  const origin=[Math.min(...valid.map(s=>s.bounds[0])),Math.min(...valid.map(s=>s.bounds[1]))]
  const diagnostics=data.diagnostics.map(d=>({id:name(d?.id,'IFC'),reason:name(d?.reason,'Неподдерживаемый элемент')}))
  const skip=(r,reason)=>diagnostics.push({id:r.id,reason})
  const items=[],roomsByLevel=new Map(),doorsByLevel=new Map()
  const ordered=list=>[...list].sort((a,b)=>a.id<b.id?-1:1)
  for(const r of ordered(data.spaces)) {
    if(!rect(r.bounds)||!levels.has(r.storey)){skip(r,'Некорректные границы или этаж');continue}
    const level=levels.get(r.storey), o=item(r,'room',level,boundsCm(r.bounds,origin))
    const peers=roomsByLevel.get(level)||[]
    if(!validBox(o)||Math.min(o.w,o.d)<80){skip(r,'Размер вне диапазона Hospital');continue}
    if(peers.some(p=>overlap(p.bounds,r.bounds)||overlapCm(p.item,o))){skip(r,'Пересечение помещений');continue}
    o.use='other';items.push(o);peers.push({bounds:r.bounds,item:o});roomsByLevel.set(level,peers)
  }
  if(!items.length)fail('Нет помещений, представимых в Hospital')
  for(const r of ordered(data.doors)) {
    if(!rect(r.bounds)||!levels.has(r.storey)||typeof r.openingId!=='string'||r.openingId.length!==22||!GUID.test(r.openingId)){skip(r,'Нет корректного проёма или этажа');continue}
    const level=levels.get(r.storey),peers=roomsByLevel.get(level)||[]
    const possible=edges(r.bounds,peers)
    if(possible.length!==1){skip(r,'Проём не на единственной общей границе двух комнат');continue}
    const o=item(r,'door',level,boundsCm(possible[0].line,origin))
    if(!validBox(o)||(o.w===0)===(o.d===0)||peers.filter(p=>touches(p.item,o)).length!==2){skip(r,'Проём не представим после округления');continue}
    const doors=doorsByLevel.get(level)||[]
    if(doors.some(d=>(o.w&&d.w&&o.y===d.y&&o.x<d.x+d.w&&d.x<o.x+o.w)||(o.d&&d.d&&o.x===d.x&&o.y<d.y+d.d&&d.y<o.y+o.d))){skip(r,'Пересечение проёмов');continue}
    o.ifcOpeningId=r.openingId;items.push(o);doors.push(o);doorsByLevel.set(level,doors)
  }
  const plan={schema:1,seed:204,buildings:[{id:'main',name:name(building.name,'IFC'),ifcGlobalId:building.id}],
    levels:storeys.map((s,i)=>({level:i+1,ifcGlobalId:s.id,ifcElevationM:s.elevation,ifcName:name(s.name,s.id)})),items,
    bimSource:{schema:1,ifcSchema:data.ifcSchema,originM:origin}}
  return {plan,diagnostics,roomCount:items.filter(x=>x.kind==='room').length,doorCount:items.filter(x=>x.kind==='door').length,levelCount:storeys.length}
}
