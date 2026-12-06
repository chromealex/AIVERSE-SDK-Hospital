const HOUR = 3600000
const MIN = 60000
export const defaultOptimizer = {budget:10000,fixedCost:0,minCompletedPercent:90,maxMeanWaitMinutes:480,maxGroupWaitMinutes:720,maxMeanElapsedMinutes:1440,objective:'lowestCost',holdoutEnabled:1,holdoutRepeats:20,holdoutJitterMinutes:5,holdoutPeakPercent:200}
function integer(value,min,max,key) {
  if (value === '' || value == null || !Number.isSafeInteger(Number(value)) || Number(value)<min || Number(value)>max)
    throw new Error('Недопустимый параметр: '+key)
  return Number(value)
}
const profile = p => (p.calendar || []).map(c=>({atMs:c.atMs,capacity:c.capacity/p.capacity}))
export function choicePools(comparison) {
  const b=comparison.baselineScenario, v=comparison.variantScenario
  return b.pools.filter(p=>{
    const other=v.pools.find(x=>x.id===p.id)
    if (!other) throw new Error('Наборы ресурсов не совпадают')
    return p.capacity!==other.capacity || JSON.stringify(profile(p))!==JSON.stringify(profile(other))
  })
}
export function scheduledSlotMs(pool,horizon) {
  let total=0, at=0, capacity=pool.capacity
  for (const change of pool.calendar || []) {
    total+=(change.atMs-at)*capacity
    at=change.atMs; capacity=change.capacity
  }
  return total+(horizon-at)*capacity
}
export function makeOptimizationRequest(comparison, params, rates={}, allowFixed=false) {
  const b=comparison.baselineScenario, v=comparison.variantScenario
  const budget=integer(params.budget,0,1000000000000,'budget')
  const fixedCost=integer(params.fixedCost,0,1000000000000,'fixedCost')
  const minPercent=integer(params.minCompletedPercent,0,100,'minCompletedPercent')
  const maxMean=integer(params.maxMeanWaitMinutes,0,527040,'maxMeanWaitMinutes')
  const maxGroup=integer(params.maxGroupWaitMinutes,0,527040,'maxGroupWaitMinutes')
  const maxElapsed=integer(params.maxMeanElapsedMinutes??defaultOptimizer.maxMeanElapsedMinutes,0,527040,'maxMeanElapsedMinutes')
  if (!['lowestCost','lowestWait','lowestElapsed'].includes(params.objective)) throw new Error('Недопустимая цель')
  const dimensions=choicePools(comparison)
  if (!dimensions.length && !allowFixed) throw new Error('Измените мощность или график хотя бы одного ресурса в варианте')
  let count=1
  const choices=dimensions.map(p=>{
    const other=v.pools.find(x=>x.id===p.id)
    const rate=integer(rates[p.id]??1,0,10000,'ставка ресурса '+p.id)
    const schedules=[profile(p),profile(other)].filter((s,i,a)=>a.findIndex(x=>JSON.stringify(x)===JSON.stringify(s))===i)
    const options=[]
    for (let capacity=Math.min(p.capacity,other.capacity);capacity<=Math.max(p.capacity,other.capacity);capacity++) {
      for (const s of schedules) {
        const calendar=s.map(c=>({atMs:c.atMs,capacity:Math.floor(c.capacity*capacity)}))
        const cost=Math.ceil(scheduledSlotMs({capacity,calendar},b.horizonMs)*rate/HOUR)
        if (options.some(x=>x.capacity===capacity && JSON.stringify(x.calendar)===JSON.stringify(calendar))) continue
        options.push({id:options.length+1,capacity,calendar,cost})
        if (options.length>32) throw new Error('Сузьте диапазон мощности или графиков (32 варианта на ресурс)')
      }
    }
    count*=options.length
    if (count>512) throw new Error('Сузьте диапазоны: максимум 512 комбинаций')
    return {pool:p.id,options}
  })
  // Placement-only search: one zero-cost identity option. All unchanged resource costs belong in fixedCost.
  if (!choices.length) {
    const p=b.pools[0]
    if (!p) throw new Error('Нет ресурсов')
    choices.push({pool:p.id,options:[{id:1,capacity:p.capacity,calendar:p.calendar||[],cost:0}]})
  }
  const enabled=integer(params.holdoutEnabled??defaultOptimizer.holdoutEnabled,0,1,'holdoutEnabled')
  const holdout=enabled?{repeats:integer(params.holdoutRepeats??defaultOptimizer.holdoutRepeats,1,100,'holdoutRepeats'),
    arrivalJitterMs:integer(params.holdoutJitterMinutes??defaultOptimizer.holdoutJitterMinutes,0,527040,'holdoutJitterMinutes')*MIN,
    peakPermille:integer(params.holdoutPeakPercent??defaultOptimizer.holdoutPeakPercent,100,400,'holdoutPeakPercent')*10}:null
  return {action:'process_optimize',scenario:b,choices,limits:{budget,fixedCost,
    minCompleted:Math.ceil(b.jobs.length*minPercent/100),maxMeanWaitMs:maxMean*MIN,maxGroupMeanWaitMs:maxGroup*MIN,maxMeanElapsedMs:maxElapsed*MIN,
    repeats:comparison.repeats,seed:comparison.seed,top:5,objective:params.objective,...(holdout?{holdout}:{})}}
}

export function primaryPoolIds(comparison) {
  return [...new Set(comparison.baselineScenario.jobs.flatMap(j=>j.steps.map(s=>s.pool)))].sort((a,b)=>a-b)
}
export function makeSpatialOptimizationRequest(comparison,params,rates,context,roomMap,mode='walk',alternateMap={},relocationCost=0) {
  if (!context || !Number.isSafeInteger(context.publishedRevision) || context.publishedRevision<1 ||
      !Number.isSafeInteger(context.flowRevision) || context.flowRevision<0 || !Array.isArray(context.rooms))
    throw new Error('Загрузите опубликованную планировку')
  if (!['walk','trolley'].includes(mode)) throw new Error('Недопустимый режим движения')
  const ids=new Set(context.rooms.map(r=>r.id)), primary=primaryPoolIds(comparison)
  const poolRooms=primary.map(pool=>{
    const roomId=roomMap[pool]
    if (!ids.has(roomId)) throw new Error('Выберите помещение основного этапа: '+pool)
    return {pool,roomId}
  })
  const alternate=poolRooms.map(p=>{
    const roomId=alternateMap[p.pool]||p.roomId
    if (!ids.has(roomId)) throw new Error('Недопустимое альтернативное помещение: '+p.pool)
    return {...p,roomId}
  })
  const changed=alternate.some((p,i)=>p.roomId!==poolRooms[i].roomId)
  const cost=integer(relocationCost,0,1000000000000,'затраты размещения')
  const request=makeOptimizationRequest(comparison,params,rates,changed)
  const placements=[{id:1,cost:0,poolRooms}]
  if (changed) placements.push({id:2,cost,poolRooms:alternate})
  if (request.choices.reduce((n,x)=>n*x.options.length,1)*placements.length>512)
    throw new Error('Сузьте диапазоны: максимум 512 комбинаций с размещениями')
  return {...request,action:'process_layout_optimize',publishedRevision:context.publishedRevision,
    flowRevision:context.flowRevision,mode,placements}
}
