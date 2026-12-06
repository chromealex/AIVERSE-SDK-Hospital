import React, {useState} from 'react'
import {StudioButton as B, StudioInput as Input, StudioSelect as Select} from 'studio-ui'
import {defaultProcessForm, makeProcessComparison, makeLayoutComparison, resources} from './processScenario.js'

const MIN = 60000
const fields = [
  ['patients', 'Поступления'], ['interval', 'Интервал, мин'], ['horizon', 'Горизонт, мин'],
  ['triageBase', 'Сортировка: база'], ['triageVariant', 'Сортировка: вариант'],
  ['examBase', 'Осмотр: база'], ['examVariant', 'Осмотр: вариант'],
  ['diagnostics', 'Диагностические места'], ['repeats', 'Повторы']
]
const mins = ms => (ms / MIN).toFixed(1)
export function ProcessScenario({api, role}) {
  const [form, setForm] = useState({...defaultProcessForm})
  const [result, setResult] = useState(null), [error, setError] = useState(''), [pending, setPending] = useState(false)
  const [context, setContext] = useState(null), [roomMap, setRoomMap] = useState({}), [mode, setMode] = useState('walk')
  const [linked, setLinked] = useState(false)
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
    try { setResult(await api({...(linked ? makeLayoutComparison(form, context, roomMap, mode) : makeProcessComparison(form)), role})) }
    catch (e) { setError(e.message) } finally { setPending(false) }
  }
  return <section aria-label="What-If" data-process-scenario>
    <h3>What-If · синтетическое приёмное отделение</h3>
    <small>Регистрация → сортировка → осмотр → диагностика (каждый третий) → выход. Времена условны. Не клинический прогноз.</small>
    <div className="hf-row" style={{flexWrap:'wrap'}}>
      {fields.map(([key, title]) => <label key={key}>{title}<Input type="number" disabled={pending}
        value={form[key]} onChange={e => {setForm(prev => ({...prev, [key]: e.target.value})); setResult(null)}}/></label>)}
      <B disabled={pending || (linked && !context)} onClick={run}>{pending ? 'Расчёт…' : 'Сравнить сценарии'}</B>
    </div>
    <div className="hf-row">
      <B disabled={pending} onClick={loadLayout}>{context ? 'Обновить планировку и маршруты' : 'Связать с опубликованной планировкой'}</B>
      {linked && <B disabled={pending} onClick={() => {setLinked(false); setContext(null); setResult(null); setError('')}}>Абстрактный сценарий</B>}
    </div>
    {context && <div>
      <small>Планировка {context.publishedRevision} · правила маршрутов {context.flowRevision}. Помещения назначаются явно. Переходы учитывают закрытия и правила потока пациентов; заторы не моделируются.</small>
      <div className="hf-row" style={{flexWrap:'wrap'}}>
        {resources.map(r => <label key={r.id}>{r.name}<Select aria-label={r.name} disabled={pending} value={roomMap[r.id] || ''}
          onChange={e => {setRoomMap(prev => ({...prev,[r.id]:e.target.value}));setResult(null)}}>
          <option value="">Выберите помещение</option>
          {context.rooms.map(room => <option key={room.id} value={room.id}>{room.code} · {room.name} · {room.building}/{room.level}</option>)}
        </Select></label>)}
        <label>Движение<Select disabled={pending} value={mode} onChange={e => {setMode(e.target.value);setResult(null)}}>
          <option value="walk">Пешком</option><option value="trolley">На каталке</option>
        </Select></label>
      </div>
    </div>}
    {error && <p role="alert">{error}</p>}
    {result && <div className="hf-revision-delta" data-process-result>
      <p>Средняя разница наблюдаемого ожидания: {mins(result.meanWaitDeltaMs)} мин.
        Эмпирические p05–p95: {mins(result.p05WaitDeltaMs)}…{mins(result.p95WaitDeltaMs)} мин.
        Изменение числа завершённых: {result.meanCompletedDelta}.</p>
      <small>Ниже — первый парный прогон из {result.repeats}, а не средние значения. Ожидание незавершённых учтено только до горизонта.</small>
      <p>Завершено {result.sampleBaseline.completed} → {result.sampleVariant.completed};
        в очереди {result.sampleBaseline.queued} → {result.sampleVariant.queued};
        в работе {result.sampleBaseline.inService} → {result.sampleVariant.inService}.</p>
      <table><thead><tr><th>Ресурс</th><th>Загрузка, %</th><th>Пик очереди</th></tr></thead>
        <tbody>{result.sampleBaseline.pools.filter(b => b.id !== result.travelPoolId).map(b => {
          const v = result.sampleVariant.pools.find(x => x.id === b.id)
          return <tr key={b.id}><td>{resources.find(x => x.id === b.id)?.name || b.id}</td>
            <td>{(b.utilizationPermille/10).toFixed(1)} → {(v.utilizationPermille/10).toFixed(1)}</td>
            <td>{b.maxQueue} → {v.maxQueue}</td></tr>
        })}</tbody></table>
      {result.travelLegs && <div><h4>Переходы по планировке {result.publishedRevision}</h4>{result.travelLegs.length ? result.travelLegs.map(l => <p key={l.from + ':' + l.to}>{l.from} → {l.to}: {(l.durationMs/1000).toFixed(0)} с</p>) : <p>Все этапы в одном помещении.</p>}</div>}
      <small>Рабочий журнал не меняется. Результаты требуют калибровки и независимой проверки.</small>
    </div>}
  </section>
}
