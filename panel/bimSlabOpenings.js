// Preview-only neutral slab void evidence. Never author plan holes.
const TOL=1e-6
const validId=s=>typeof s==='string'&&/^[0-3][0-9A-Za-z_$]{21}$/.test(s)
const box=b=>Array.isArray(b)&&b.length===6&&b.every(Number.isFinite)&&b[2]-b[0]>TOL&&b[3]-b[1]>TOL&&b[5]-b[4]>TOL
const through=(s,o)=>box(s)&&box(o)&&s[0]+TOL<o[0]&&o[2]<s[2]-TOL&&s[1]+TOL<o[1]&&o[3]<s[3]-TOL&&o[4]<=s[4]+TOL&&o[5]>=s[5]-TOL
const overlap=(a,b)=>Math.min(a[2],b[2])-Math.max(a[0],b[0])>TOL&&Math.min(a[3],b[3])-Math.max(a[1],b[1])>TOL
export function inspectSlabOpenings(records,storeys,occupied){
  if(!Array.isArray(records)||records.length>2048)throw new Error('Некорректный список отверстий перекрытий')
  const groups=new Map(),ids=new Set(),slabIds=new Set(),bad=new Set(),diagnostics=[],evidence=[]
  for(const r of records){
    if(!validId(r?.id)||!validId(r?.slabId)||ids.has(r.id)||occupied.has(r.id)||occupied.has(r.slabId))throw new Error('Некорректный или повторный ID отверстия перекрытия')
    ids.add(r.id);slabIds.add(r.slabId)
    const group=groups.get(r.slabId)??[];group.push(r);groups.set(r.slabId,group)
    if(!storeys.has(r.storey)||!through(r.slabBounds,r.bounds))bad.add(r.slabId)
  }
  for(const id of ids)if(slabIds.has(id))throw new Error('ID плиты совпадает с ID отверстия')
  for(const [slabId,group] of [...groups].sort(([a],[b])=>a<b?-1:a>b?1:0)){
    const first=group[0]
    if(!bad.has(slabId)){
      if(group.some(r=>r.storey!==first.storey||r.slabBounds.some((v,i)=>Math.abs(v-first.slabBounds[i])>TOL)))bad.add(slabId)
      for(let i=0;i<group.length&&!bad.has(slabId);i++)for(let j=i+1;j<group.length;j++)if(overlap(group[i].bounds,group[j].bounds)){bad.add(slabId);break}
    }
    if(bad.has(slabId)){
      diagnostics.push({id:slabId,reason:'Некорректные или пересекающиеся отверстия плиты IFC'});continue
    }
    for(const r of [...group].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0))evidence.push({id:r.id,slabId,storey:r.storey,widthM:r.bounds[2]-r.bounds[0],depthM:r.bounds[3]-r.bounds[1],thicknessM:r.slabBounds[5]-r.slabBounds[4]})
  }
  return {evidence,diagnostics}
}
