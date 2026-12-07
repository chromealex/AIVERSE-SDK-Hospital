import React,{useState} from 'react'
import {StudioButton as B,StudioInput as Input,StudioSelect as Select} from 'studio-ui'
import {makeProcessComparison,makeSurgicalComparison} from './processScenario.js'
import {choicePools,defaultOptimizer,makeOptimizationRequest,makeSpatialOptimizationRequest,primaryPoolIds,scheduledSlotMs} from './processOptimizer.js'

const fields=[
  ['budget','Бюджет, усл. ед.'],['fixedCost','Постоянные затраты, усл. ед.'],
  ['minCompletedPercent','Минимум завершено, % в каждом прогоне'],
  ['maxMeanWaitMinutes','Макс. среднее ожидание, мин'],
  ['maxGroupWaitMinutes','Макс. среднее ожидание группы, мин'],['maxMeanElapsedMinutes','Макс. среднее полное время, мин']
]
const mins=x=>(x/60000).toFixed(1)
const holdoutFields=[['holdoutRepeats','Новые прогоны на режим'],['holdoutJitterMinutes','Случайный сдвиг поступления ± мин'],['holdoutPeakPercent','Плотность пика, %']]
export function ProcessOptimizerPanel({form,preset,labels,api,role,linked,context,roomMap,mode,pending,setPending,onCompleted}) {
  const [params,setParams]=useState({...defaultOptimizer}),[rates,setRates]=useState({})
  const [result,setResult]=useState(null),[error,setError]=useState('')
  const [alternateMap,setAlternateMap]=useState({}),[relocationCost,setRelocationCost]=useState(0)
  let comparison,dimensions=[],primary=[],request,validation=''
  try {
    comparison=preset==='surgery'?makeSurgicalComparison(form):makeProcessComparison(form)
    dimensions=choicePools(comparison)
    primary=primaryPoolIds(comparison)
    request=linked?makeSpatialOptimizationRequest(comparison,params,rates,context,roomMap,mode,alternateMap,relocationCost):makeOptimizationRequest(comparison,params,rates)
  } catch(e) {validation=e.message}
  const name=id=>labels.find(x=>x.id===id)?.name || String(id)
  const roomName=id=>context?.rooms.find(r=>r.id===id)?.code||id
  async function run() {
    if(!request || pending) return
    setPending(true);setError('');setResult(null)
    try {const input={...request,role};const response=await api(input);setResult(response);onCompleted?.(input,response)}
    catch(e){setError(e.message)}
    finally{setPending(false)}
  }
  return <section aria-label="Оптимизатор ресурсов" data-process-optimizer>
    <h4>Оптимизатор ресурсов</h4>
    <small>Перебор мощностей между базой и вариантом и двух заданных графиков. Затраты условные, за плановый ресурс·час; постоянные затраты вводятся отдельно. Рекомендации применимы только к синтетической модели.</small>
    {linked && <div>
      <h5>Размещения на опубликованной планировке</h5>
      <small>Текущее назначение помещений берётся из настроек выше. Можно задать одно альтернативное размещение. Маршрутные задержки учитываются; движение персонала, заторы, вместимость комнат и клиническая пригодность помещения не моделируются.</small>
      {context && <div className="hf-row" style={{flexWrap:'wrap'}}>
        {primary.map(pool=><label key={pool}>{name(pool)}: альтернативное помещение<Select disabled={pending} value={alternateMap[pool]||''}
          onChange={e=>{setAlternateMap(m=>({...m,[pool]:e.target.value}));setResult(null)}}>
          <option value="">Не менять ({roomName(roomMap[pool])||'не выбрано'})</option>
          {context.rooms.map(r=><option key={r.id} value={r.id}>{r.code} · {r.name} · {r.building}/{r.level}</option>)}
        </Select></label>)}
        <label>Условная стоимость переноса<Input type="number" disabled={pending} value={relocationCost}
          onChange={e=>{setRelocationCost(e.target.value);setResult(null)}}/></label>
      </div>}
    </div>}
    <div className="hf-row" style={{flexWrap:'wrap'}}>
      <label>Цель<Select value={params.objective} disabled={pending} onChange={e=>{setParams(p=>({...p,objective:e.target.value}));setResult(null)}}>
        <option value="lowestCost">Минимальные затраты</option><option value="lowestWait">Минимальное ожидание</option><option value="lowestElapsed">Минимальное полное время</option>
      </Select></label>
      {fields.map(([key,title])=><label key={key}>{title}<Input type="number" disabled={pending} value={params[key]}
        onChange={e=>{setParams(p=>({...p,[key]:e.target.value}));setResult(null)}}/></label>)}
      {dimensions.map(p=><label key={p.id}>{name(p.id)}: ставка за ресурс·час<Input type="number" disabled={pending} value={rates[p.id]??1}
        onChange={e=>{setRates(r=>({...r,[p.id]:e.target.value}));setResult(null)}}/></label>)}
      <label>Независимая проверка<Select disabled={pending} value={String(params.holdoutEnabled)}
        onChange={e=>{setParams(p=>({...p,holdoutEnabled:Number(e.target.value)}));setResult(null)}}>
        <option value="1">Обычный поток и пик</option><option value="0">Отключена</option>
      </Select></label>
      {Number(params.holdoutEnabled)===1 && holdoutFields.map(([key,title])=><label key={key}>{title}<Input type="number" disabled={pending} value={params[key]}
        onChange={e=>{setParams(p=>({...p,[key]:e.target.value}));setResult(null)}}/></label>)}
      <B disabled={pending || !request} onClick={run}>Найти варианты</B>
    </div>
    {validation && <small>{validation}</small>}
    {request && <small>Комбинаций: {request.choices.reduce((n,x)=>n*x.options.length,1)*(request.placements?.length||1)} · {request.limits.repeats} повторов · минимум {request.limits.minCompleted} завершений в каждом повторе.</small>}
    {request?.limits.holdout && <small>После поиска каждый из возвращённых вариантов проверяется на новых случайных реализациях, по {request.limits.holdout.repeats} на обычный и пиковый поток. Пик уплотняет поступления без увеличения их числа. Рейтинг поиска не меняется.</small>}
    {error && <p role="alert">{error}</p>}
    {result && <div className="hf-revision-delta" data-optimizer-result>
      <p>Комбинаций {result.combinations}; рассчитано {result.evaluated}; вне бюджета {result.overBudget}; не прошли ограничения {result.infeasible}; недоступные маршруты {result.routeRejected||0}; допустимо {result.feasible}.</p>
      {result.placements && <div><h5>Проверенные размещения · план {result.publishedRevision} / маршруты {result.flowRevision}</h5>
        {result.placements.map(p=><div key={p.id}><strong>Размещение {p.id} · {p.cost} усл. ед.</strong>
          <p>{p.poolRooms.map(m=>name(m.pool)+': '+roomName(m.roomId)).join('; ')}</p>
          {p.reachable?<><p>Среднее плановое время всех переходов: {mins(p.meanPlannedTravelMs)} мин.</p>
            {p.travelLegs.map(l=><small key={l.from+':'+l.to}>{l.from} → {l.to}: {l.durationMs/1000} с. </small>)}</>:<p role="status">{p.reason}</p>}
        </div>)}</div>}
      {!result.ranked.length && <p>В заданной области нет допустимого решения.</p>}
      {result.ranked.map((r,i)=><div key={i}>
        <strong>#{i+1} · {r.placementId!=null?'размещение '+r.placementId+' · ':''}{r.cost} усл. ед. · ожидание {mins(r.meanWaitMs)} мин</strong>
        <p>Худший прогон: завершено {r.worstCompleted}/{result.population}; среднее ожидание {mins(r.worstMeanWaitMs)} мин; худшая группа {mins(r.worstGroupMeanWaitMs)} мин.</p>
        <p>Среднее завершений: {(r.completedAcrossRuns/result.limits.repeats).toFixed(1)}. Полное наблюдаемое время: {mins(r.meanElapsedMs)} мин; худший средний прогон {mins(r.worstMeanElapsedMs)} мин.</p>
        <table><thead><tr><th>Ресурс</th><th>Мощность</th><th>Ресурс·ч</th><th>Затраты</th></tr></thead>
          <tbody>{r.selection.map(s=><tr key={s.pool}><td>{name(s.pool)} (вариант {s.optionId})</td><td>{s.capacity}</td>
            <td>{(scheduledSlotMs(s,result.horizonMs)/3600000).toFixed(1)}</td><td>{s.cost}</td></tr>)}</tbody></table>
        {r.holdout && <div><h5>Независимые синтетические прогоны</h5>
          <table><thead><tr><th>Режим</th><th>Все ограничения выполнены</th><th>Худшее завершение</th><th>Среднее / p95 среднего ожидания, мин</th><th>Среднее полное время, мин</th></tr></thead>
            <tbody>{[['Обычный',r.holdout.nominal],['Пик',r.holdout.peak]].map(([label,s])=><tr key={label}>
              <td>{label}</td><td>{s.passed}/{s.repeats} ({(100*s.passed/s.repeats).toFixed(0)}%)</td><td>{s.worstCompleted}/{result.population}</td>
              <td>{mins(s.meanWaitMs)} / {mins(s.p95MeanWaitMs)}</td><td>{mins(s.meanElapsedMs)}</td>
            </tr>)}</tbody></table>
          {[["Обычный",r.holdout.nominal],["Пик",r.holdout.peak]].map(([label,s])=><p key={label}>{label}: нарушения — завершение {s.completionFailures}, ожидание {s.waitFailures}, группы {s.groupFailures}, полное время {s.elapsedFailures}. Причины могут пересекаться.</p>)}
          {(r.holdout.nominal.passed<r.holdout.nominal.repeats || r.holdout.peak.passed<r.holdout.peak.repeats) && <p role="status">Конфигурация нарушила ограничения на независимых прогонах. Требуется пересмотр модели или ресурсов.</p>}
          <small>Эмпирическая доля успешных симуляций, не вероятность успеха в реальной больнице. Повторный подбор по этим же данным лишает проверку независимости.</small>
        </div>}
        {r.selection.filter(s=>s.calendar.length).map(s=><small key={s.pool}>{name(s.pool)}: {s.calendar.map(c=>Math.round(c.atMs/60000)+' мин → '+c.capacity).join('; ')}. </small>)}
      </div>)}
      <small>Результаты не применяются к рабочему расписанию автоматически. Ожидание и полное время незавершённых учитываются только до горизонта. Для корректного сравнения задайте минимум завершений.</small>
    </div>}
  </section>
}
