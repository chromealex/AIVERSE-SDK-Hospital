import React,{useEffect,useRef,useState} from 'react'
import {StudioButton as B,StudioSelect as Select} from 'studio-ui'
import {ProcessScenario} from './ProcessScenario.jsx'
import {ScenarioReports} from './ScenarioReports.jsx'
import {canArchive,createRefreshGate} from './scenarioReports.js'
import {clock} from './work.js'
import {canOpenCommandCenter,occupancyPercent,bedSegments,attentionItems,commandCenterRequest,snapshotIsCurrent} from './commandCenter.js'

const num=x=>Number.isFinite(x)?x.toLocaleString('ru-RU'):'—'
const money=x=>Number.isFinite(x)?(x/100).toLocaleString('ru-RU',{style:'currency',currency:'USD'}):'—'
const pct=b=>occupancyPercent(b)==null?'—':occupancyPercent(b).toFixed(1)+' %'
const sourceNames={occupancy:'занятость',registry:'реестр',work:'смены и задачи',stock:'запасы и очереди',flow:'маршруты',services:'оборудование и расходы',history:'история'}
function BedBar({beds}) {
  const segments=bedSegments(beds)
  return segments.length?<div className="hf-cc-bedbar" aria-label={segments.map(s=>s.label+' '+s.count).join(', ')}>
    {segments.filter(s=>s.count).map(s=><span key={s.key} data-state={s.key} style={{width:s.percent+'%'}} title={s.label+': '+s.count}/>)}
  </div>:<small>Нет данных о койках</small>
}
function Metric({label,value,detail}) {
  return <div className="hf-cc-metric"><small>{label}</small><strong>{value}</strong>{detail&&<small>{detail}</small>}</div>
}
export function CommandCenterOverview({snapshot:s}) {
  const [selectedDepartment,setDepartment]=useState(null)
  const selected=s.departments.find(d=>d.id===selectedDepartment)
  const attention=attentionItems(s)
  const absent=Object.entries(s.sourcePresent||{}).filter(([k,v])=>k!=='draft'&&!v).map(([k])=>sourceNames[k]||k)
  return <div className="hf-cc-overview">
    {absent.length>0&&<p role="status">Не инициализированы источники: {absent.join(", ")}. Нулевые счётчики для них означают отсутствие записей, а не подтверждённое отсутствие проблем.</p>}
    <div className="hf-cc-grid">
      <Metric label="Занятость коек" value={pct(s.beds)} detail={num(s.beds.occupied)+' занято / '+num(s.beds.capacity)+' не закрыто'}/>
      <Metric label="Свободно коек" value={num(s.beds.free)} detail={num(s.beds.unknown)+' неизвестно · '+num(s.beds.closed)+' закрыто'}/>
      <Metric label="Активные эпизоды" value={num(s.activeEpisodes)}/>
      <Metric label="Персонал в незакрытых сменах" value={num(s.onDuty)} detail={'Из '+num(s.staff)+' активных записей'}/>
      <Metric label="Ожидающие в очередях" value={num(s.waiting)}/>
      <Metric label="Открытые задачи" value={num(s.openTasks)} detail={num(s.escalatedOpenTasks)+' эскалированы'}/>
      <Metric label="Известные затраты за период" value={money(s.finance.knownCents)} detail={num(s.finance.tasksWithoutRate)+' задач без тарифа'}/>
      <Metric label="Медиана отклика за период" value={s.response.medianMs==null?'—':(s.response.medianMs/60000).toFixed(1)+' мин'} detail={num(s.response.unanswered)+' без ответа / '+num(s.response.offers)+' предложено'}/>
    </div>
    <div className="hf-cc-section"><h3>Койки</h3><BedBar beds={s.beds}/><div className="hf-cc-legend">
      {bedSegments(s.beds).map(b=><span key={b.key}><i data-state={b.key}/>{b.label}: {b.count}</span>)}
    </div><small>Процент занятости скрывается, если есть неизвестные статусы или нет доступного фонда. Закрытые койки не входят в знаменатель.</small></div>
    <div className="hf-cc-section"><h3>Требует внимания</h3>
      {attention.length?<div className="hf-cc-attention">{attention.map(a=><div key={a.id}><span>{a.label}</span><strong>{a.count}</strong></div>)}</div>:<small>В полученном снимке нет ненулевых счётчиков внимания. Это не заключение о безопасности.</small>}
    </div>
    <div className="hf-cc-section"><h3>Отделения</h3>
      <div className="hf-cc-table"><table><thead><tr><th>Отделение</th><th>Занятость</th><th>Занято / свободно / неизвестно / закрыто</th><th>Эпизоды</th><th>В сменах / персонал</th><th>Задачи</th></tr></thead>
      <tbody>{s.departments.map(d=><tr key={d.id}><td><B aria-pressed={selectedDepartment===d.id} onClick={()=>setDepartment(d.id)}>{d.id?d.name:'Без отделения'}</B><small>{d.id}</small></td><td>{pct(d.beds)}<BedBar beds={d.beds}/></td>
        <td>{[d.beds.occupied,d.beds.free,d.beds.unknown,d.beds.closed].map(num).join(' / ')}</td><td>{num(d.activeEpisodes)}</td><td>{num(d.onDuty)} / {num(d.staff)}</td><td>{num(d.openTasks)} ({num(d.escalatedOpenTasks)} эск.)</td></tr>)}</tbody></table>
      {!s.departments.length&&<small>Нет отделений или распределённых ресурсов.</small>}</div>
      {selected&&<div className="hf-cc-section"><div className="hf-row"><h4>{selected.name} · детализация</h4><B onClick={()=>setDepartment(null)}>Скрыть</B></div>
        <p>Открытые задачи по типам: {Object.entries(selected.openTasksByKind||{}).map(([k,v])=>k+': '+v).join(' · ')||'нет записей'}</p>
        <p>За период: предложено {num(selected.response?.offers)} · принято {num(selected.response?.answered)} · без ответа {num(selected.response?.unanswered)} · медиана {selected.response?.medianMs==null?'—':(selected.response.medianMs/60000).toFixed(1)+' мин'}</p>
        <small>Агрегаты по текущей принадлежности задачи к отделению, без персональных данных.</small>
      </div>}
    </div>
    <div className="hf-cc-grid hf-cc-subgrid">
      <div className="hf-cc-section"><h3>Потоки</h3>
        <p>Закрытые переходы: {num(s.closedConnectors)} · резервов: {num(s.reservedItems)} · выдано: {num(s.issuedItems)}</p>
        {s.queues.length?<table><thead><tr><th>Точка очереди</th><th>Ожидают</th></tr></thead><tbody>{s.queues.map(q=><tr key={q.point}><td>{q.point}</td><td>{num(q.waiting)}</td></tr>)}</tbody></table>:<small>Очереди не зарегистрированы.</small>}
      </div>
      <div className="hf-cc-section"><h3>Запасы и затраты</h3>
        <p>Ниже минимума: {num(s.lowStockItems)} · открытые заявки: {num(s.openStockRequests)}</p>
        <p>Задачи {money(s.finance.tasksCents)} · ремонт {money(s.finance.repairsCents)}</p>
        <small>Только учтённые в D09 синтетические расходы, не полный бюджет, выручка или прибыль.</small>
      </div>
    </div>
    <div className="hf-cc-section"><h3>История коек — последние записи</h3>
      <small>До 48 записанных снимков H06 за выбранный период. Историческая геометрия может отличаться; это не непрерывный ряд измерений.</small>
      {s.trend.length?<div className="hf-cc-table"><table><thead><tr><th>Время симуляции</th><th>Статусы</th><th>Занято / всего</th></tr></thead><tbody>{s.trend.map(t=><tr key={t.atMs}><td>{clock(t.atMs)}</td><td><BedBar beds={t.beds}/></td><td>{num(t.beds.occupied)} / {num(t.beds.total)}</td></tr>)}</tbody></table></div>:<p>Нет записанных снимков за период.</p>}
    </div>
  </div>
}
export function CommandCenter({api,role,close,openHistory,initial}) {
  const [snapshot,setSnapshot]=useState(initial??null),[windowMinutes,setWindow]=useState(initial?.requestedWindowMinutes??1440)
  const [tab,setTab]=useState('overview'),[pending,setPending]=useState(false),[error,setError]=useState('')
  const [autoRefresh,setAutoRefresh]=useState(10),[receivedAt,setReceivedAt]=useState(null),[completed,setCompleted]=useState(null)
  const gate=useRef(null)
  if(!gate.current)gate.current=createRefreshGate()
  const allowed=canOpenCommandCenter(role)
  async function load(window) {
    const current=gate.current.begin()
    if(current===null)return
    setPending(true);setError('')
    try {
      const r=await api(commandCenterRequest(role,window))
      if(r.schema!==1 || r.synthetic!==true || r.requestedWindowMinutes!==Number(window)) throw new Error('Неизвестная схема снимка')
      if(gate.current.current(current)){setSnapshot(r);setReceivedAt(Date.now())}
    } catch(e) {if(gate.current.current(current)) setError(e.message)}
    finally {if(gate.current.current(current)){gate.current.finish(current);setPending(false)}}
  }
  useEffect(()=>{
    if(allowed&&!initial) load(windowMinutes)
    return ()=>{gate.current.invalidate()}
  },[role])
  useEffect(()=>{
    if(!allowed||initial||tab!=='overview'||pending||!autoRefresh)return
    const timer=setTimeout(()=>{if(!document.hidden)load(windowMinutes);else setReceivedAt(v=>v)},autoRefresh*1000)
    // Visibility changes trigger a fresh snapshot on return rather than accumulating polls.
    const resume=()=>{if(!document.hidden)load(windowMinutes)}
    document.addEventListener('visibilitychange',resume)
    return ()=>{clearTimeout(timer);document.removeEventListener('visibilitychange',resume)}
  },[allowed,tab,pending,autoRefresh,windowMinutes,role,receivedAt])
  function capture(request,result){
    if(!canArchive(request,result))return
    const id=globalThis.crypto?.randomUUID?.()||('r-'+Date.now()+'-'+Math.random().toString(36).slice(2))
    setCompleted({id,request,result})
  }
  if(!allowed) return null
  return <div className="hf-backdrop" onClick={()=>!pending&&close()}>
    <section role="dialog" aria-label="Hospital Command Center" className="hf-revisions hf-command-center" onClick={e=>e.stopPropagation()}>
      <div className="hf-row"><div><h2>Hospital Command Center</h2><small>Синтетический проект · только чтение · не клиническая система</small></div><B disabled={pending} onClick={close}>Закрыть</B></div>
      <div className="hf-row" role="tablist">
        <B role="tab" aria-selected={tab==='overview'} onClick={()=>setTab('overview')}>Оперативный обзор</B>
        <B role="tab" aria-selected={tab==='simulation'} onClick={()=>setTab('simulation')}>What-If и оптимизация</B>
        <B role="tab" aria-selected={tab==='reports'} onClick={()=>setTab('reports')}>Отчёты</B>
        <B disabled={pending} onClick={openHistory}>История и прогноз коек</B>
      </div>
      {tab==='overview'&&<>
        <div className="hf-row"><label>Период истории и затрат<Select disabled={pending} value={String(windowMinutes)} onChange={e=>setWindow(Number(e.target.value))}>
          <option value="60">1 час</option><option value="480">8 часов</option><option value="1440">24 часа</option><option value="10080">7 суток</option>
        </Select></label><label>Автообновление<Select value={String(autoRefresh)} onChange={e=>setAutoRefresh(Number(e.target.value))}><option value="0">Выкл.</option><option value="10">10 секунд</option><option value="30">30 секунд</option><option value="60">60 секунд</option></Select></label><B disabled={pending} onClick={()=>load(windowMinutes)}>{pending?'Обновление…':'Обновить снимок'}</B></div>
        {receivedAt!=null&&<small>Последнее успешное получение: {new Date(receivedAt).toLocaleTimeString('ru-RU')} (локальное время интерфейса). Данные не являются медицинским мониторингом.</small>}
        {error&&<p role="alert">{error}{snapshot?' · показан предыдущий снимок, не актуальное состояние.':''}</p>}
        {snapshot&&<>
          {!snapshotIsCurrent(snapshot,windowMinutes)&&<p role="status">Выбран другой период. Обновите снимок.</p>}
          <p>Время симуляции {clock(snapshot.nowMs)} · сохранённая рабочая ревизия {snapshot.revisions.draft} · опубликованная {snapshot.revisions.published||'нет'}</p>
          {snapshot.revisions.draft!==snapshot.revisions.published&&<small>Рабочий план отличается от опубликованного. Пространственная симуляция использует опубликованный план, оперативный обзор — сохранённый рабочий.</small>}
          <small>Период: {clock(snapshot.fromMs)} – {clock(snapshot.nowMs)}. Ревизии: {Object.entries(snapshot.revisions).filter(([k])=>k!=='draft'&&k!=='published').map(([k,v])=>k+' '+v).join(' · ')}</small>
          <CommandCenterOverview snapshot={snapshot}/>
        </>}
        {!snapshot&&!pending&&!error&&<p>Сохраните рабочую планировку и обновите снимок.</p>}
      </>}
      <div hidden={tab!=='simulation'}>
        <p>Синтетические прогнозы и оптимизация отделены от оперативного снимка; результаты не изменяют рабочие данные. Используется существующая панель сценариев.</p>
        <ProcessScenario api={api} role={role} key={role} onCompleted={capture}/>
      </div>
      <div hidden={tab!=='reports'}><ScenarioReports api={api} role={role} completed={completed} visible={tab==='reports'}/></div>
    </section>
  </div>
}
