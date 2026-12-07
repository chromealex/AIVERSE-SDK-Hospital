// Pure plan geometry; mirror PortalGeometry.h integer-cm contract.
const same=(a,b)=>(a.building??'main')===(b.building??'main')&&(a.level??1)===(b.level??1)
const overlap=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.d&&b.y<a.y+a.d
export const hasPortal=p=>p.portalDepthCm!==undefined||p.portalRooms!==undefined||p.portalHeightCm!==undefined||p.portalWallHeightCm!==undefined
export function portalStrip(p){return {...p,w:p.w||p.portalDepthCm,d:p.d||p.portalDepthCm}}
export function portalFar(p){return {...p,x:p.x+(p.d?p.portalDepthCm:0),y:p.y+(p.w?p.portalDepthCm:0)}}
export function validPortal(p,rooms){
  const depth=p.portalDepthCm
  if(p.kind!=='door'||!Number.isInteger(depth)||depth<1||depth>100||!Array.isArray(p.portalRooms)||p.portalRooms.length!==2||
    p.portalRooms[0]===p.portalRooms[1]||![p.x,p.y,p.w,p.d].every(Number.isInteger)||p.w<0||p.d<0||(p.w===0)===(p.d===0))return false
  if(p.portalHeightCm!==undefined||p.portalWallHeightCm!==undefined){
    if(!Number.isInteger(p.portalHeightCm)||!Number.isInteger(p.portalWallHeightCm)||p.portalHeightCm<1||p.portalHeightCm>=p.portalWallHeightCm||p.portalWallHeightCm>1000)return false
  }
  const [a,b]=p.portalRooms.map(id=>rooms.find(r=>r.kind==='room'&&r.id===id))
  if(!a||!b||!same(a,p)||!same(b,p))return false
  const fit=p.w?a.y+a.d===p.y&&b.y===p.y+depth&&p.x>=a.x&&p.x+p.w<=a.x+a.w&&p.x>=b.x&&p.x+p.w<=b.x+b.w:
    a.x+a.w===p.x&&b.x===p.x+depth&&p.y>=a.y&&p.y+p.d<=a.y+a.d&&p.y>=b.y&&p.y+p.d<=b.y+b.d
  return fit&&!rooms.some(r=>r!==a&&r!==b&&same(r,p)&&overlap(r,portalStrip(p)))
}
const lineOverlap=(a,b)=>(a.w&&b.w&&a.y===b.y&&a.x<b.x+b.w&&b.x<a.x+a.w)||(a.d&&b.d&&a.x===b.x&&a.y<b.y+b.d&&b.y<a.y+a.d)
export function openingConflict(a,b){
  if(!same(a,b))return false
  const af=hasPortal(a)?[a,portalFar(a)]:[a],bf=hasPortal(b)?[b,portalFar(b)]:[b]
  return Boolean((hasPortal(a)&&hasPortal(b)&&overlap(portalStrip(a),portalStrip(b)))||af.some(x=>bf.some(y=>lineOverlap(x,y))))
}
export function portalFaceCuts(items){
  const rooms=items.filter(o=>o.kind==='room')
  return items.flatMap(p=>!hasPortal(p)?[p]:validPortal(p,rooms)?[p,{...portalFar(p),portalFarCut:true}]:[])
}

export function allPortalsValid(items){
  const rooms=items.filter(o=>o.kind==='room'), openings=items.filter(o=>['door','window','entrance'].includes(o.kind))
  return items.filter(hasPortal).every(p=>validPortal(p,rooms)&&!openings.some(q=>q!==p&&openingConflict(p,q)))
}
