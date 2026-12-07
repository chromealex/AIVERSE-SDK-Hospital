import React, {useState} from 'react'
import {ProcessOptimizerPanel} from './ProcessOptimizerPanel.jsx'
import {StudioButton as B, StudioInput as Input, StudioSelect as Select} from 'studio-ui'
import {defaultProcessForm, makeProcessComparison, makeLayoutComparison, resources, defaultSurgicalForm, makeSurgicalComparison, surgicalResources, layoutResources} from './processScenario.js'

const MIN = 60000
const fields = [
  ['patients', 'Поступления'], ['interval', 'Интервал, мин'], ['horizon', 'Горизонт, мин'],
  ['triageBase', 'Сортировка: база'], ['triageVariant', 'Сортировка: вариант'],
  ['examBase', 'Осмотр: база'], ['examVariant', 'Осмотр: вариант'],
  ['diagnostics', 'Диагностические места'], ['repeats', 'Повторы']
]
const surgicalFields = [
  ['patients','Поступления'], ['interval','Интервал, мин'], ['horizon','Горизонт, мин'], ['repeats','Повторы'],
  ['bedsBase','Койки: база'], ['bedsVariant','Койки: вариант'], ['roomsBase','Операционные: база'], ['roomsVariant','Операционные: вариант'],
  ['surgeonsBase','Хирурги: база'], ['surgeonsVariant','Хирурги: вариант'], ['anesthesiaBase','Анестезиологи: база'], ['anesthesiaVariant','Анестезиологи: вариант'],
  ['equipmentBase','Оборудование: база'], ['equipmentVariant','Оборудование: вариант'],
  ['nurses','Медсёстры'], ['recovery','Места восстановления'], ['cleaners','Уборка']
]
const calendarFields = [
  ['shiftStart','Начало смены, мин'], ['shiftEndBase','Конец смены: база, мин'],
  ['shiftEndVariant','Конец смены: вариант, мин'], ['breakStart','Начало перерыва, мин'],
  ['breakMinutes','Перерыв, мин'], ['downtimeStart','Начало простоя оборудования, мин'],
  ['downtimeMinutes','Простой оборудования, мин']
]
const mins = ms => (ms / MIN).toFixed(1)
const percent = value => value == null ? '—' : (value/10).toFixed(1)
export function ProcessScenario({api, role, onCompleted}) {
  const [preset, setPreset] = useState('ed')
  const [form, setForm] = useState({...defaultProcessForm})
  const [result, setResult] = useState(null), [error, setError] = useState(''), [pending, setPending] = useState(false)
  const [context, setContext] = useState(null), [roomMap, setRoomMap] = useState({}), [mode, setMode] = useState('walk')
  const [linked, setLinked] = useState(false)
  const surgical = preset === 'surgery'
  const labels = surgical ? surgicalResources : resources
  if (role !== 'coordinator' && role !== 'tester') return null
  async function loadLayout() {
    setLinked(true); setPending(true); setError(''); setResult(null); setContext(null)
    try {
      const c = await api({action:'process_layout_context', role})
      setContext(c)
      setRoomMap(prev => Object.fromEntries(Object.entries(prev).filter(([,id]) => c.rooms.some(r => r.id === id))))
    } catch (e) { setError(e.message) } finally { setPending(false) }
  }
  async function run() {
    setPending(true); setError(''); setResult(null)
    try {
      const request={...(linked ? makeLayoutComparison(form,context,roomMap,mode,preset) : (surgical ? makeSurgicalComparison(form) : makeProcessComparison(form))),role}
      const response=await api(request)
      setResult(response); onCompleted?.(request,response)
    }
    catch (e) { setError(e.message) } finally { setPending(false) }
  }
  return <section aria-label="What-If" data-process-scenario>
    <h3>{surgical ? 'What-If · синтетическое хирургическое отделение' : 'What-If · синтетическое приёмное отделение'}</h3>
    <label>Сценарий<Select aria-label="Сценарий" disabled={pending} value={preset} onChange={e => {
      const next = e.target.value
      setPreset(next); setForm({...(next === 'surgery' ? defaultSurgicalForm : defaultProcessForm)})
      setRoomMap({}); setResult(null); setError('')
    }}>
      <option value="ed">Приёмное отделение</option><option value="surgery">Хирургическое отделение</option>
    </Select></label>
    <small>{surgical ? 'Приём с резервом койки → операция (операционная, хирург, анестезиолог и оборудование одновременно) → восстановление → уборка → освобождение койки. Вместимость и длительности условны; не клинический протокол.' : 'Регистрация → сортировка → осмотр → диагностика (каждый третий) → выход. Времена условны. Не клинический прогноз.'}</small>
    <div className="hf-row" style={{flexWrap:'wrap'}}>
      {(surgical ? surgicalFields : fields).map(([key, title]) => <label key={key}>{title}<Input type="number" disabled={pending}
        value={form[key]} onChange={e => {setForm(prev => ({...prev, [key]: e.target.value})); setResult(null)}}/></label>)}
      <B disabled={pending || (linked && !context)} onClick={run}>{pending ? 'Расчёт…' : 'Сравнить сценарии'}</B>
    </div>
    <h4>Календари и приоритеты</h4>
    <div className="hf-row" style={{flexWrap:'wrap'}}>
      <label>Доступность<Select disabled={pending} value={String(form.calendarEnabled)} onChange={e => {
        setForm(prev=>({...prev,calendarEnabled:Number(e.target.value)}));setResult(null)
      }}><option value="0">Постоянная</option><option value="1">Ежедневные смены</option></Select></label>
      <label>Срочный каждый N-й (0 — нет)<Input type="number" disabled={pending} value={form.urgentEvery}
        onChange={e=>{setForm(prev=>({...prev,urgentEvery:e.target.value}));setResult(null)}}/></label>
      {Number(form.calendarEnabled)===1 && calendarFields.map(([key,title])=><label key={key}>{title}
        <Input type="number" disabled={pending} value={form[key]} onChange={e=>{
          setForm(prev=>({...prev,[key]:e.target.value}));setResult(null)
        }}/></label>)}
    </div>
    <small>Время от начала условных суток (0–1440 мин). Смена задаёт доступную мощность групп персонала, перерыв закрывает её, простой закрывает диагностику или комплекты оборудования. Начатый этап не прерывается. Приоритеты вымышлены, не медицинская сортировка.</small>
    <div className="hf-row">
      <B disabled={pending} onClick={loadLayout}>{context ? 'Обновить планировку и маршруты' : 'Связать с опубликованной планировкой'}</B>
      {linked && <B disabled={pending} onClick={() => {setLinked(false); setContext(null); setResult(null); setError('')}}>Абстрактный сценарий</B>}
    </div>
    {context && <div>
      <small>Планировка {context.publishedRevision} · правила маршрутов {context.flowRevision}. Помещения основных этапов назначаются явно; мощности ресурсов задаются вручную. Переходы учитывают закрытия и правила потока пациентов; заторы не моделируются.</small>
      <div className="hf-row" style={{flexWrap:'wrap'}}>
        {layoutResources(preset).map(r => <label key={r.id}>{r.name}<Select aria-label={r.name} disabled={pending} value={roomMap[r.id] || ''}
          onChange={e => {setRoomMap(prev => ({...prev,[r.id]:e.target.value}));setResult(null)}}>
          <option value="">Выберите помещение</option>
          {context.rooms.map(room => <option key={room.id} value={room.id}>{room.code} · {room.name} · {room.building}/{room.level}</option>)}
        </Select></label>)}
        <label>Движение<Select disabled={pending} value={mode} onChange={e => {setMode(e.target.value);setResult(null)}}>
          <option value="walk">Пешком</option><option value="trolley">На каталке</option>
        </Select></label>
      </div>
    </div>}
    <ProcessOptimizerPanel key={preset+JSON.stringify(form)+String(linked)+JSON.stringify(roomMap)+mode+String(context?.publishedRevision)+String(context?.flowRevision)} {...{form,preset,labels,api,role,linked,context,roomMap,mode,pending,setPending,onCompleted}}/>
    {error && <p role="alert">{error}</p>}
    {result && <div className="hf-revision-delta" data-process-result>
      <p>Средняя разница наблюдаемого ожидания: {mins(result.meanWaitDeltaMs)} мин.
        Эмпирические p05–p95: {mins(result.p05WaitDeltaMs)}…{mins(result.p95WaitDeltaMs)} мин.
        Изменение числа завершённых: {result.meanCompletedDelta}.</p>
      <small>Ниже — первый парный прогон из {result.repeats}, а не средние значения. Ожидание незавершённых учтено только до горизонта.</small>
      <p>Завершено {result.sampleBaseline.completed} → {result.sampleVariant.completed};
        в очереди {result.sampleBaseline.queued} → {result.sampleVariant.queued};
        в работе {result.sampleBaseline.inService} → {result.sampleVariant.inService}.</p>
      <table><thead><tr><th>Ресурс</th><th>Загрузка по графику, %</th><th>Сверх мощности, ресурс·мин</th><th>Пик очереди</th><th>Занято / доступно к концу</th></tr></thead>
        <tbody>{result.sampleBaseline.pools.filter(b => b.id !== result.travelPoolId).map(b => {
          const v = result.sampleVariant.pools.find(x => x.id === b.id)
          return <tr key={b.id}><td>{labels.find(x => x.id === b.id)?.name || b.id}</td>
            <td>{percent(b.scheduledUtilizationPermille)} → {percent(v.scheduledUtilizationPermille)}</td>
            <td>{mins(b.overCapacitySlotMs)} → {mins(v.overCapacitySlotMs)}</td>
            <td>{b.maxQueue} → {v.maxQueue}</td><td>{b.occupiedAtEnd}/{b.availableAtEnd} → {v.occupiedAtEnd}/{v.availableAtEnd}</td></tr>
        })}</tbody></table>
      {result.sampleBaseline.priorityGroups?.length>0 && <div><h4>Очереди по приоритету (первый прогон)</h4>
        {result.sampleBaseline.priorityGroups.map(g=>{
          const v=result.sampleVariant.priorityGroups.find(x=>x.priority===g.priority)
          return <p key={g.priority}>Приоритет {g.priority}: ожидание {mins(g.meanObservedWaitMs)} → {mins(v.meanObservedWaitMs)} мин;
            завершено {g.completed}/{g.count} → {v.completed}/{v.count}</p>
        })}</div>}
      {result.travelLegs && <div><h4>Переходы по планировке {result.publishedRevision}</h4>{result.travelLegs.length ? result.travelLegs.map(l => <p key={l.from + ':' + l.to}>{l.from} → {l.to}: {(l.durationMs/1000).toFixed(0)} с</p>) : <p>Все этапы в одном помещении.</p>}</div>}
      {surgical && <small>Койка занята также в очереди на операцию и до конца уборки. Запрос комплекта учитывается в очередях каждого требуемого ресурса; суммировать эти очереди нельзя.</small>}
      <small>Рабочий журнал не меняется. Результаты требуют калибровки и независимой проверки.</small>
    </div>}
  </section>
}
