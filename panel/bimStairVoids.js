// Independent preview-only geometric candidate check. Inputs have passed earlier validators.
const TOL=.001
function fits(g,v,level){
  if(v.storey!==level)return false
  const lo=g.lowerEdgeM[0],hi=g.upperEdgeM[0],s=v.slabBounds,o=v.bounds
  if(Math.abs(s[5]-hi[2])>TOL||s[4]<=lo[2]+TOL||s[4]>=hi[2]-TOL)return false
  const axis=Math.abs(hi[0]-lo[0])>TOL?0:1,cross=1-axis,sign=hi[axis]>lo[axis]?1:-1
  const points=g.profileM.filter(p=>p[2]>=s[4]-TOL)
  if(!points.length)return false
  const start=Math.min(...points.map(p=>p[axis]*sign))*sign,end=hi[axis]
  const [cmin,cmax]=g.upperEdgeM.map(p=>p[cross]).sort((a,b)=>a-b)
  const rim=sign>0?o[axis+2]:o[axis]
  return Math.abs(end-rim)<=TOL&&o[axis]-TOL<=Math.min(start,end)&&Math.max(start,end)<=o[axis+2]+TOL&&o[cross]-TOL<=cmin&&cmax<=o[cross+2]+TOL
}
export function inspectStairVoids(links,stairs,voids,geometryEvidence,voidEvidence,items,spaces){
  if(!Array.isArray(links)||links.length>512)throw new Error('Некорректный список кандидатов лестница — отверстие')
  const verifiedStairs=new Set(geometryEvidence.map(g=>g.id)),verifiedVoids=new Set(voidEvidence.map(v=>v.id))
  const sourceSpaces=new Map(spaces.map(s=>[s.id,s.storey])),landings=new Map(),groups=new Map()
  for(const o of items)if(o.ifcConnectorId){const a=landings.get(o.ifcConnectorId)??[];a.push(o);landings.set(o.ifcConnectorId,a)}
  for(const v of voids)if(verifiedVoids.has(v.id)){const a=groups.get(v.slabId)??[];a.push(v);groups.set(v.slabId,a)}
  const valid=[]
  for(const group of groups.values()){
    const first=group[0]
    if(group.some(v=>v.storey!==first.storey||v.slabBounds.some((x,i)=>x!==first.slabBounds[i])))continue
    if(group.some((a,i)=>group.slice(i+1).some(b=>[0,1].every(k=>Math.min(a.bounds[k+2],b.bounds[k+2])-Math.max(a.bounds[k],b.bounds[k])>0))))continue
    valid.push(...group)
  }
  const hitsByStair=new Map(),claims=new Map()
  for(const r of stairs)if(r.kind==='stairs'&&verifiedStairs.has(r.id)){
    const group=[...(landings.get(r.id)??[])].sort((a,b)=>a.level-b.level)
    if(group.length!==2)continue
    const level=sourceSpaces.get(group[1].ifcGlobalId)
    const hits=valid.filter(v=>fits(r.stairGeometry,v,level));hitsByStair.set(r.id,hits)
    for(const v of hits)claims.set(v.id,(claims.get(v.id)??0)+1)
  }
  const evidence=[],diagnostics=[],seen=new Set()
  for(const l of links){
    const id=l?.connectorId,hits=hitsByStair.get(id)??[]
    if(typeof id!=='string'||seen.has(id))throw new Error('Некорректный или повторный кандидат лестница — отверстие')
    seen.add(id)
    if(l.source!=='geometric-candidate'||hits.length!==1||hits[0].id!==l.openingId||claims.get(l.openingId)!==1){
      diagnostics.push({id:id.slice(0,96),reason:'Не подтверждено геометрическое совпадение лестницы и отверстия IFC'});continue
    }
    evidence.push({connectorId:id,openingId:l.openingId,slabId:hits[0].slabId,storey:hits[0].storey})
  }
  return {evidence,diagnostics}
}
