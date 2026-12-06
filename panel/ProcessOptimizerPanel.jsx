import React,{useState} from 'react'
import {StudioButton as B,StudioInput as Input,StudioSelect as Select} from 'studio-ui'
import {makeProcessComparison,makeSurgicalComparison} from './processScenario.js'
import {choicePools,defaultOptimizer,makeOptimizationRequest,scheduledSlotMs} from './processOptimizer.js'

const fields=[
  ['budget','Бюджет, усл. ед.'],['fixedCost','Постоянные затраты, усл. ед.'],
  ['minCompletedPercent','Минимум завершено, % в каждом прогоне'],
  ['maxMeanWaitMinutes','Макс. среднее ожидание, мин'],
  ['maxGroupWaitMinutes','Макс. среднее ожидание группы, мин']
]
const mins=x=>(x/60000).toFixed(1)
export function ProcessOptimizerPanel({form,preset,labels,api,role,linked,pending,setPending}) {
  const [params,setParams]=useState({...defaultOptimizer}),[rates,setRates]=useState({})
  const [result,setResult]=useState(null),[error,setError]=useState('')
  let comparison,dimensions=[],request,validation=''
  try {
    comparison=preset==='surgery'?makeSurgicalComparison(form):makeProcessComparison(form)
    dimensions=choicePools(comparison)
    request=makeOptimizationRequest(comparison,params,rates)
  } catch(e) {validation=e.message}
  const name=id=>labels.find(x=>x.id===id)?.name || String(id)
  async function run() {
    if(!request || linked || pending) return
    setPending(true);setError('');setResult(null)
    try {setResult(await api({...request,role}))}
    catch(e){setError(e.message)}
    finally{setPending(false)}
  }
  if(linked) return <div><h4>Оптимизатор ресурсов</h4><small>Пока доступен только для абстрактного сценария. Пространственная оптимизация не подменяется расчётом без маршрутов.</small></div>
  return <section aria-label="Оптимизатор ресурсов" data-process-optimizer>
    <h4>Оптимизатор ресурсов</h4>
    <small>Перебор мощностей между базой и вариантом и двух заданных графиков. Затраты условные, за плановый ресурс·час; постоянные затраты вводятся отдельно. Рекомендации применимы только к синтетической модели.</small>
    <div className="hf-row" style={{flexWrap:'wrap'}}>
      <label>Цель<Select value={params.objective} disabled={pending} onChange={e=>{setParams(p=>({...p,objective:e.target.value}));setResult(null)}}>
        <option value="lowestCost">Минимальные затраты</option><option value="lowestWait">Минимальное ожидание</option>
      </Select></label>
      {fields.map(([key,title])=><label key={key}>{title}<Input type="number" disabled={pending} value={params[key]}
        onChange={e=>{setParams(p=>({...p,[key]:e.target.value}));setResult(null)}}/></label>)}
      {dimensions.map(p=><label key={p.id}>{name(p.id)}: ставка за ресурс·час<Input type="number" disabled={pending} value={rates[p.id]??1}
        onChange={e=>{setRates(r=>({...r,[p.id]:e.target.value}));setResult(null)}}/></label>)}
      <B disabled={pending || !request} onClick={run}>Найти варианты</B>
    </div>
    {validation && <small>{validation}</small>}
    {request && <small>Комбинаций: {request.choices.reduce((n,x)=>n*x.options.length,1)} · {request.limits.repeats} повторов · минимум {request.limits.minCompleted} завершений в каждом повторе.</small>}
    {error && <p role="alert">{error}</p>}
    {result && <div className="hf-revision-delta" data-optimizer-result>
      <p>Комбинаций {result.combinations}; рассчитано {result.evaluated}; вне бюджета {result.overBudget}; не прошли ограничения {result.infeasible}; допустимо {result.feasible}.</p>
      {!result.ranked.length && <p>В заданной области нет допустимого решения.</p>}
      {result.ranked.map((r,i)=><div key={i}>
        <strong>#{i+1} · {r.cost} усл. ед. · ожидание {mins(r.meanWaitMs)} мин</strong>
        <p>Худший прогон: завершено {r.worstCompleted}/{result.population}; среднее ожидание {mins(r.worstMeanWaitMs)} мин; худшая группа {mins(r.worstGroupMeanWaitMs)} мин.</p>
        <p>Среднее завершений: {(r.completedAcrossRuns/result.limits.repeats).toFixed(1)}.</p>
        <table><thead><tr><th>Ресурс</th><th>Мощность</th><th>Ресурс·ч</th><th>Затраты</th></tr></thead>
          <tbody>{r.selection.map(s=><tr key={s.pool}><td>{name(s.pool)} (вариант {s.optionId})</td><td>{s.capacity}</td>
            <td>{(scheduledSlotMs(s,result.horizonMs)/3600000).toFixed(1)}</td><td>{s.cost}</td></tr>)}</tbody></table>
        {r.selection.filter(s=>s.calendar.length).map(s=><small key={s.pool}>{name(s.pool)}: {s.calendar.map(c=>Math.round(c.atMs/60000)+' мин → '+c.capacity).join('; ')}. </small>)}
      </div>)}
      <small>Результаты не применяются к рабочему расписанию автоматически. Учитывается наблюдаемое ожидание, включая незавершённых к горизонту.</small>
    </div>}
  </section>
}
