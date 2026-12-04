import {buildingOf,buildings,departments,floorLabel,names,sameFloor,inside} from './plan.js'

export const bedStatuses = {unknown:'Неизвестно',free:'Свободна',occupied:'Занята',closed:'Закрыта'}
export function bedRoom(plan, bed) {
  if (bed.kind !== 'bed') return undefined
  const rooms=plan.items.filter(r=>r.kind==='room' && sameFloor(r,bed) &&
    inside(r,bed.x,bed.y) && inside(r,bed.x+bed.w,bed.y+bed.d))
  return rooms.length===1 && rooms[0].use==='ward' ? rooms[0] : undefined
}
export function searchObjects(plan,query,limit=50) {
  const tokens=query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean)
  if(!tokens.length) return []
  const buildingNames=new Map(buildings(plan).map(b=>[b.id,b.name]))
  const departmentNames=new Map((plan.departments||[]).map(d=>[d.id,d.name]))
  const exact=query.trim().toLocaleLowerCase()
  return plan.items.map(o=>{
    const room=o.kind==='bed'?bedRoom(plan,o):o.kind==='room'?o:undefined
    const location=[buildingNames.get(buildingOf(o)),floorLabel(o.level??1),departmentNames.get(room?.departmentId),room!==o?room?.code:null].filter(Boolean).join(' · ')
    const fields=[o.code,o.id,o.name,names[o.kind],location].filter(Boolean).map(v=>String(v).toLocaleLowerCase())
    return {object:o,location,fields,rank:fields[0]===exact||String(o.id).toLocaleLowerCase()===exact?0:fields[0]?.startsWith(exact)?1:2}
  }).filter(r=>tokens.every(t=>r.fields.some(f=>f.includes(t))))
    .sort((a,b)=>a.rank-b.rank || String(a.object.code).localeCompare(String(b.object.code),undefined,{numeric:true}) || a.object.id.localeCompare(b.object.id))
    .slice(0,limit).map(({object,location})=>({object,location}))
}
export function occupiedConflict(previous,next,beds) {
  for(const [id,entry] of Object.entries(beds||{})) {
    if(entry.status!=='occupied') continue
    const old=previous?.items.find(o=>o.id===id && o.kind==='bed')
    const bed=next.items.find(o=>o.id===id && o.kind==='bed')
    const oldRoom=old&&bedRoom(previous,old), room=bed&&bedRoom(next,bed)
    if(!oldRoom || !room || room.id!==oldRoom.id || !sameFloor(old,bed)) return id
  }
  return null
}
