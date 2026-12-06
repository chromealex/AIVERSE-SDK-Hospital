import React, {useEffect, useState} from 'react'
import {StudioButton as B, StudioSelect as Select, StudioInput as Input} from 'studio-ui'
import {clock} from './work.js'
import {ProcessScenario} from './ProcessScenario.jsx'

const MIN = 60000
export function bedCounts(beds) {
  const out = {free: 0, occupied: 0, closed: 0, unknown: 0}
  for (const v of Object.values(beds || {})) out[v in out ? v : 'unknown']++
  return out
}
// H06: anonymized history points, response metrics and forecasts (baseline against a variant, never written back).
export function History({api, role, close, initial}) {
  const [list, setList] = useState(initial?.list ?? null), [snap, setSnap] = useState(initial?.snap ?? null)
  const [metrics, setMetrics] = useState(initial?.metrics ?? null), [forecast, setForecast] = useState(initial?.forecast ?? null)
  const [form, setForm] = useState({cleaning: 15, repeats: 10, window: 60}), [pending, busy] = useState(false), [error, setError] = useState('')
  const call = args => api({...args, role})
  async function run(fn) { busy(true); setError(''); try { await fn() } catch (e) { setError(e.message) } finally { busy(false) } }
  useEffect(() => {
    if (initial) return
    run(async () => {
      const l = await call({action: 'history_list'}); setList(l)
      setMetrics(await call({action: 'metrics_read', fromMs: Math.max(0, l.nowMs - form.window * MIN), toMs: l.nowMs + 1}))
    })
  }, [role])
  const counts = snap ? bedCounts(snap.beds) : null
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="История и прогноз" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry hf-history">
      <div className="hf-row"><h2>История и прогноз</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      <small>История обезличена: только статусы коек, счётчики задач и число людей по помещениям.</small>
      {error && <p role="alert">{error}</p>}
      <h3>История смены</h3>
      {list && <div className="hf-row">
        <Select aria-label="Момент истории" value={snap?.atMs ?? ''} onChange={e => run(async () => setSnap(await call({action: 'history_at', atMs: Number(e.target.value)})))}>
          <option value="">Момент…</option>
          {list.snapshots.map(s => <option key={s.atMs + s.reason} value={s.atMs}>{clock(s.atMs)}{s.reason !== 'interval' ? ' · ' + s.reason : ''}</option>)}
        </Select>
        {(role === 'coordinator' || role === 'tester') && <B disabled={pending} onClick={() => run(async () => {
          await call({action: 'history_mark', reason: 'before-window'}); setList(await call({action: 'history_list'}))
        })}>Снимок перед окном</B>}
      </div>}
      {snap && <p data-snapshot={snap.atMs}>{clock(snap.atMs)} · занято {counts.occupied} · свободно {counts.free} · закрыто {counts.closed}
        {' · задачи: '}{Object.entries(snap.tasks).map(([k, v]) => `${k} ${v}`).join(', ') || 'нет'}
        {' · люди по помещениям: '}{Object.entries(snap.rooms).map(([k, v]) => `${k} ${v}`).join(', ') || 'нет данных'}</p>}
      <h3>Отклик на задачи</h3>
      {metrics && <p data-metrics>Предложено {metrics.offers} · принято {metrics.answered}
        {metrics.medianMs != null && <> · медиана {(metrics.medianMs / MIN).toFixed(1)} мин</>}
        {metrics.unansweredPercentTenths != null && <> · без ответа {(metrics.unansweredPercentTenths / 10).toFixed(1)} %</>}</p>}
      <h3>Прогноз</h3>
      <div className="hf-row">
        <label>Уборка, мин<Input type="number" value={form.cleaning} onChange={e => setForm({...form, cleaning: e.target.value})}/></label>
        <label>Повторы<Input type="number" value={form.repeats} onChange={e => setForm({...form, repeats: e.target.value})}/></label>
        <B disabled={pending || !list} onClick={() => run(async () => {
          // Demo scenario: the next five discharges every 20 minutes, one arrival per discharge with up to 10 min jitter.
          const t0 = (list?.nowMs || 0) + 60 * MIN
          const discharges = [0, 1, 2, 3, 4].map(i => ({bed: 'any', atMs: t0 + i * 20 * MIN}))
          setForecast(await call({action: 'forecast_run', cleaningMs: Number(form.cleaning) * MIN, repeats: Number(form.repeats), seed: 1,
            jitterMs: 10 * MIN, discharges, arrivals: discharges.map(d => ({atMs: d.atMs}))}))
        })}>Рассчитать</B>
      </div>
      {forecast && <div className="hf-revision-delta" data-forecast>
        <p>База: уборка {forecast.baselineCleaningMs / MIN} мин · вариант: {forecast.variantCleaningMs / MIN} мин · рабочий журнал не меняется</p>
        {forecast.runs.map(r => <div key={r.seed}>Повтор {r.seed}: ожидание {(r.baseline.meanWaitMs / MIN).toFixed(1)} → {(r.variant.meanWaitMs / MIN).toFixed(1)} мин
          ({r.deltaMeanWaitMs <= 0 ? '' : '+'}{(r.deltaMeanWaitMs / MIN).toFixed(1)})</div>)}
      </div>}
      <ProcessScenario api={api} role={role} key={role}/>
    </section>
  </div>
}
