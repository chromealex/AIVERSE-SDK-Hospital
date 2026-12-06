import React, {useState} from 'react'
import {StudioButton as B, StudioInput as Input} from 'studio-ui'
import {defaultProcessForm, makeProcessComparison, resources} from './processScenario.js'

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
  if (role !== 'coordinator' && role !== 'tester') return null
  async function run() {
    setPending(true); setError(''); setResult(null)
    try { setResult(await api({...makeProcessComparison(form), role})) }
    catch (e) { setError(e.message) } finally { setPending(false) }
  }
  return <section aria-label="What-If" data-process-scenario>
    <h3>What-If · синтетическое приёмное отделение</h3>
    <small>Регистрация → сортировка → осмотр → диагностика (каждый третий) → выход. Времена условны. Не клинический прогноз.</small>
    <div className="hf-row" style={{flexWrap:'wrap'}}>
      {fields.map(([key, title]) => <label key={key}>{title}<Input type="number" disabled={pending}
        value={form[key]} onChange={e => {setForm(prev => ({...prev, [key]: e.target.value})); setResult(null)}}/></label>)}
      <B disabled={pending} onClick={run}>{pending ? 'Расчёт…' : 'Сравнить сценарии'}</B>
    </div>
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
        <tbody>{result.sampleBaseline.pools.map(b => {
          const v = result.sampleVariant.pools.find(x => x.id === b.id)
          return <tr key={b.id}><td>{resources.find(x => x.id === b.id)?.name || b.id}</td>
            <td>{(b.utilizationPermille/10).toFixed(1)} → {(v.utilizationPermille/10).toFixed(1)}</td>
            <td>{b.maxQueue} → {v.maxQueue}</td></tr>
        })}</tbody></table>
      <small>Рабочий журнал не меняется. Результаты требуют калибровки и независимой проверки.</small>
    </div>}
  </section>
}
