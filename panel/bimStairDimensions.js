// Preview-only IFC attribute evidence; never authorize travel or mesh export.
export function inspectStairDimensions(records,items,levels) {
  const groups=new Map(), elevations=new Map(levels.map(l=>[JSON.stringify([l.building,l.level]),l.ifcElevationM]))
  for(const item of items)if(item.ifcConnectorId){
    const group=groups.get(item.ifcConnectorId)??[]
    group.push(item);groups.set(item.ifcConnectorId,group)
  }
  const evidence=[],diagnostics=[]
  for(const record of [...records].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0)) {
    if(record.stairDimensions===undefined)continue
    const group=groups.get(record.id)
    if(!group)continue // topology rejection already diagnosed
    const d=record.stairDimensions
    const zs=group.map(o=>elevations.get(JSON.stringify([o.building,o.level])))
    const rise=Math.abs(zs[1]-zs[0])
    if(record.kind!=='stairs'||group.length!==2||!zs.every(Number.isFinite)||!d||d.source!=='ifc-stair-flight-attributes'||
      !Number.isInteger(d.risers)||d.risers<1||d.risers>256||!Number.isInteger(d.treads)||d.treads<1||![d.risers-1,d.risers].includes(d.treads)||
      ![d.riserHeightM,d.treadLengthM].every(v=>Number.isFinite(v)&&v>0&&v<=2)||!(rise>0)||Math.abs(d.risers*d.riserHeightM-rise)>.01){
      diagnostics.push({id:record.id,reason:'Размеры лестничного марша IFC отсутствуют или противоречат отметкам этажей'});continue
    }
    evidence.push({id:record.id,risers:d.risers,treads:d.treads,riserHeightM:d.riserHeightM,treadLengthM:d.treadLengthM})
  }
  return {evidence,diagnostics}
}
