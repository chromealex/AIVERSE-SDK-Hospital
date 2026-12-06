// Synthetic daily aggregate capacity windows. All input times are minutes
// relative to the beginning of each simulated day, not local clock timestamps.
const MIN = 60000
const DAY = 1440
export const defaultCalendarForm = {
  calendarEnabled:0, shiftStart:0, shiftEndBase:480, shiftEndVariant:720,
  breakStart:240, breakMinutes:30, downtimeStart:360, downtimeMinutes:0, urgentEvery:0
}
function integer(form,key,lo,hi) {
  const raw = form[key] ?? defaultCalendarForm[key]
  if (raw === '' || !Number.isSafeInteger(Number(raw)) || Number(raw)<lo || Number(raw)>hi)
    throw new Error('Недопустимый параметр: '+key)
  return Number(raw)
}
export function dailyCalendar(capacity,horizonMs,windows) {
  // Emit transitions only. Start at zero unless first window covers time zero.
  const changes = []
  let previous = -1
  const push = (at,cap) => {
    if (at>=horizonMs || cap===previous) return
    changes.push({atMs:at,capacity:cap})
    previous=cap
  }
  for (let day=0;day*DAY*MIN<horizonMs;day++) {
    const base=day*DAY
    let pos=0
    for (const [from,to] of windows) {
      if (from>=to) continue
      if (from>pos) push((base+pos)*MIN,0)
      push((base+from)*MIN,capacity)
      pos=to
    }
    if (pos<DAY) push((base+pos)*MIN,0)
  }
  return changes
}
export function applyResourceCalendar(request,form,preset) {
  const enabled=integer(form,'calendarEnabled',0,1)
  const urgent=integer(form,'urgentEvery',0,500)
  if (!enabled && !urgent) return request
  let start,endBase,endVariant,brk,brkLen,down,downLen
  if (enabled) {
    start=integer(form,'shiftStart',0,1439)
    endBase=integer(form,'shiftEndBase',1,1440)
    endVariant=integer(form,'shiftEndVariant',1,1440)
    brk=integer(form,'breakStart',0,1439)
    brkLen=integer(form,'breakMinutes',0,1440)
    down=integer(form,'downtimeStart',0,1439)
    downLen=integer(form,'downtimeMinutes',0,1440)
    if (endBase<=start || endVariant<=start) throw new Error('Конец смены должен быть позже начала')
    if (brkLen && (brk<start || brk+brkLen>Math.min(endBase,endVariant))) throw new Error('Перерыв вне обеих смен')
    if (downLen && down+downLen>DAY) throw new Error('Простой выходит за сутки')
  }
  const staff = new Set(preset==='surgery'?[6,7,9]:[2,3])
  const equipment = preset==='surgery'?8:4
  const make=(scenario,end) => {
    const jobs=urgent ? scenario.jobs.map((j,i)=>({...j,priority:(i+1)%urgent===0?100:0})) : scenario.jobs
    const pools=enabled ? scenario.pools.map(p=>{
      let windows
      if (staff.has(p.id)) windows=brkLen?[[start,brk],[brk+brkLen,end]]:[[start,end]]
      else if (p.id===equipment && downLen) windows=[[0,down],[down+downLen,DAY]]
      else return p
      return {...p,calendar:dailyCalendar(p.capacity,scenario.horizonMs,windows)}
    }) : scenario.pools
    return {...scenario,jobs,pools}
  }
  return {...request,baselineScenario:make(request.baselineScenario,endBase),variantScenario:make(request.variantScenario,endVariant)}
}
