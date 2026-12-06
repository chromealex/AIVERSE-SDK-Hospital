const HOUR = 3600000
const MIN = 60000
export const defaultOptimizer = {budget:10000,fixedCost:0,minCompletedPercent:90,maxMeanWaitMinutes:480,maxGroupWaitMinutes:720,objective:'lowestCost'}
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
export function makeOptimizationRequest(comparison, params, rates={}) {
  const b=comparison.baselineScenario, v=comparison.variantScenario
  const budget=integer(params.budget,0,1000000000000,'budget')
  const fixedCost=integer(params.fixedCost,0,1000000000000,'fixedCost')
  const minPercent=integer(params.minCompletedPercent,0,100,'minCompletedPercent')
  const maxMean=integer(params.maxMeanWaitMinutes,0,527040,'maxMeanWaitMinutes')
  const maxGroup=integer(params.maxGroupWaitMinutes,0,527040,'maxGroupWaitMinutes')
  if (!['lowestCost','lowestWait'].includes(params.objective)) throw new Error('Недопустимая цель')
  const dimensions=choicePools(comparison)
  if (!dimensions.length) throw new Error('Измените мощность или график хотя бы одного ресурса в варианте')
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
  return {action:'process_optimize',scenario:b,choices,limits:{budget,fixedCost,
    minCompleted:Math.ceil(b.jobs.length*minPercent/100),maxMeanWaitMs:maxMean*MIN,maxGroupMeanWaitMs:maxGroup*MIN,
    repeats:comparison.repeats,seed:comparison.seed,top:5,objective:params.objective}}
}
