const actions=new Set(['process_scenario_compare','process_layout_compare','process_optimize','process_layout_optimize'])
export function canArchive(request,result) {
  return actions.has(request?.action)&&result?.synthetic===true&&result.schema===1&&result.writesToWorkingJournal===0
}
export function archiveRequest(role,completed) {
  if(!['coordinator','tester'].includes(role)||!completed||!canArchive(completed.request,completed.result))
    throw new Error('Нет допустимого завершённого расчёта')
  if(!/^[A-Za-z0-9_-]{1,64}$/.test(completed.id||'')) throw new Error('Недопустимый ID отчёта')
  return {action:'scenario_report_save',role,source:'demo',reportId:completed.id,request:completed.request}
}
export function stableJson(value) {
  if(Array.isArray(value)) return '['+value.map(stableJson).join(',')+']'
  if(value!==null&&typeof value==='object') return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+stableJson(value[k])).join(',')+'}'
  return JSON.stringify(value)
}
export function reportKind(action) {
  return action?.endsWith('optimize')?'optimization':action?.endsWith('compare')?'comparison':'unknown'
}
export function reportComparable(a,b) {
  if(!a||!b||a.reportSchema!==b.reportSchema||a.action!==b.action||!actions.has(a.action)) return false
  if(!a.modelFingerprint||a.modelFingerprint==='unversioned'||a.modelFingerprint!==b.modelFingerprint) return false
  const x=a.request,y=b.request
  if(!x||!y) return false
  if(x.publishedRevision!==y.publishedRevision||x.flowRevision!==y.flowRevision||x.mode!==y.mode) return false
  if(reportKind(a.action)==='optimization')
    return stableJson(x.scenario)===stableJson(y.scenario)&&stableJson(x.limits)===stableJson(y.limits)
  return stableJson(x.baselineScenario)===stableJson(y.baselineScenario)&&x.seed===y.seed&&x.repeats===y.repeats&&
    stableJson(x.poolRooms)===stableJson(y.poolRooms)
}
export function reportMetrics(report) {
  const r=report?.result
  if(!r) return []
  if(reportKind(report.action)==='optimization') {
    const top=r.ranked?.[0]
    const rows=[{key:'feasible',label:'Допустимо конфигураций',value:r.feasible,unit:''}]
    if(top) rows.push({key:'cost',label:'Стоимость первого ранга',value:top.cost,unit:' усл. ед.'},
      {key:'meanWait',label:'Среднее ожидание',value:top.meanWaitMs/60000,unit:' мин'},
      {key:'meanElapsed',label:'Полное наблюдаемое время',value:top.meanElapsedMs/60000,unit:' мин'},
      {key:'worstCompleted',label:'Минимум завершений за прогон',value:top.worstCompleted,unit:''})
    if(top?.holdout) for(const key of ['nominal','peak']) {
      const s=top.holdout[key]
      if(s?.repeats>0) rows.push({key:'holdout-'+key,label:key==='nominal'?'Holdout: обычный':'Holdout: пик',value:100*s.passed/s.repeats,unit:' %'})
    }
    return rows.filter(x=>Number.isFinite(x.value))
  }
  if(reportKind(report.action)==='comparison')
    return [{key:'waitDelta',label:'Разница среднего ожидания',value:r.meanWaitDeltaMs/60000,unit:' мин'},
      {key:'completedDelta',label:'Разница среднего числа завершений',value:r.meanCompletedDelta,unit:''}].filter(x=>Number.isFinite(x.value))
  return []
}
export function reportDiff(a,b) {
  const comparable=reportComparable(a,b),right=new Map(reportMetrics(b).map(x=>[x.key,x]))
  return reportMetrics(a).map(x=>{
    const y=right.get(x.key)
    return {...x,right:y?.value??null,delta:comparable&&y?y.value-x.value:null}
  })
}
// One outstanding request at a time; invalidation prevents stale replies
// from being committed after a component unmount or role change.
export function createRefreshGate() {
  let generation=0,active=false
  return {
    begin(){if(active)return null;active=true;return ++generation},
    current(token){return active&&generation===token},
    finish(token){if(generation===token)active=false},
    invalidate(){++generation;active=false}
  }
}
