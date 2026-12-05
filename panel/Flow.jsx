import React, {useEffect, useState} from 'react'
import {StudioButton as B, StudioSelect as Select, StudioInput as Input} from 'studio-ui'

const uid = () => (globalThis.crypto?.randomUUID?.() || String(Date.now()) + Math.random()).slice(0, 64)
export const flowNames = {patient:'Пациенты', staff:'Персонал', visitor:'Посетители', infectious:'Инфекционный', clean:'Чистый',
  dirty:'Грязный', supply:'Снабжение'}
const statuses = {reserved:'Зарезервировано', issued:'Выдано', returned:'Возвращено', cancelled:'Отменено'}

// Connectors that can be closed or given flow rules: lift/stairs shafts, doors and campus passages of the plan.
export function connectors(plan) {
  const out = new Map()
  for (const o of plan?.items || []) {
    if (o.connectorId) out.set(o.connectorId, (o.connector === 'stairs' ? 'Лестница ' : 'Лифт ') + o.connectorId)
    if (o.kind === 'door') out.set(o.code || o.id, 'Дверь ' + (o.code || o.id))
  }
  for (const c of plan?.site?.connections || []) out.set(c.id, 'Переход ' + c.id)
  return [...out.entries()].sort((a, b) => a[0].localeCompare(b[0], undefined, {numeric: true}))
}
export function movable(plan) {
  return (plan?.items || []).filter(o => ['wheelchair', 'trolley', 'stretcher', 'iv', 'chair'].includes(o.kind))
}

// H05: routes with closures and flow rules, reservations with issue and return.
export function Flow({api, role, plan, close, initial}) {
  const [data, setData] = useState(initial?.data ?? null), [route, setRoute] = useState(initial?.route ?? null)
  const [form, setForm] = useState({mode: 'trolley'}), [pending, busy] = useState(false)
  const [error, setError] = useState(''), [notice, setNotice] = useState('')
  const full = role === 'coordinator' || role === 'tester'
  const rooms = (plan?.items || []).filter(o => o.kind === 'room')
  const refresh = async () => setData(await api({action: 'flow_read', role}))
  async function act(args, ok) {
    if (pending) return
    busy(true); setError(''); setNotice('')
    try { const r = await api({...args, role, commandId: uid()}); await refresh(); setNotice(ok + (r.alternativeFor ? ` (вместо ${r.alternativeFor})` : '')) }
    catch (e) { setError(e.message) } finally { busy(false) }
  }
  async function findRoute() {
    busy(true); setError('')
    try { setRoute(await api({action: 'flow_route', role, from: form.from, to: form.to, mode: form.mode, ...(form.flow ? {flow: form.flow} : {})})) }
    catch (e) { setError(e.message) } finally { busy(false) }
  }
  useEffect(() => { if (!initial) refresh().catch(e => setError(e.message)) }, [role])
  const closed = new Set(Object.keys(data?.closures || {}))
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="Маршруты и резервы" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry hf-flow">
      <div className="hf-row"><h2>Маршруты и резервы</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      <h3>Маршрут</h3>
      <div className="hf-row">
        {['from', 'to'].map(k => <Select key={k} aria-label={k === 'from' ? 'Откуда' : 'Куда'} value={form[k] || ''} onChange={e => setForm({...form, [k]: e.target.value})}>
          <option value="">{k === 'from' ? 'Откуда…' : 'Куда…'}</option>{rooms.map(r => <option key={r.id} value={r.code}>{r.code}{r.name ? ' · ' + r.name : ''}</option>)}
        </Select>)}
        <Select aria-label="Способ" value={form.mode} onChange={e => setForm({...form, mode: e.target.value})}>
          <option value="trolley">Каталка</option><option value="walk">Пешком</option>
        </Select>
        <Select aria-label="Поток" value={form.flow || ''} onChange={e => setForm({...form, flow: e.target.value})}>
          <option value="">Любой поток</option>{Object.entries(flowNames).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
        <B disabled={pending || !form.from || !form.to} onClick={findRoute}>Рассчитать</B>
      </div>
      {route && <p data-route-seconds={route.seconds}>{route.reachable
        ? <>{route.seconds} с · {route.steps.map(s => `${s.kind === 'lift' ? 'лифт' : s.kind === 'stairs' ? 'лестница' : s.kind === 'door' ? 'дверь' : 'переход'} ${s.via} (${s.seconds} с)`).join(' → ')}</>
        : 'Маршрута нет при текущих закрытиях и правилах'}</p>}
      {data && <>
        <h3>Закрытия и правила потоков</h3>
        <div className="hf-revision-delta">{connectors(plan).map(([id, name]) => <div key={id} className="hf-registry-row" data-connector={id}>
          <span>{name}{closed.has(id) && ' · закрыто'}{data.rules[id] && ` · только: ${data.rules[id].map(f => flowNames[f] || f).join(', ')}`}</span>
          {full && <B disabled={pending} onClick={() => act({action: closed.has(id) ? 'flow_open' : 'flow_close', connector: id}, closed.has(id) ? 'Открыто' : 'Закрыто')}>
            {closed.has(id) ? 'Открыть' : 'Закрыть'}</B>}
          {full && <Select aria-label={'Поток для ' + id} value="" onChange={e => act({action: 'flow_rule_set', connector: id,
              flows: e.target.value === '*' ? [] : [...(data.rules[id] || []), e.target.value]}, 'Правило сохранено')}>
            <option value="">Разрешить поток…</option><option value="*">Все потоки</option>
            {Object.entries(flowNames).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>}
        </div>)}</div>
        <h3>Резервы</h3>
        <div className="hf-revision-delta">
          {!data.reservations.length && <p>Нет резервов</p>}
          {data.reservations.map(r => <div key={r.id} className="hf-registry-row" data-reservation={r.id}>
            <span><strong>{r.id}</strong> · {r.item} · {statuses[r.status] || r.status}{r.holderId && ` · ${r.holderId}`} · {Math.round(r.fromMs / 60000)}–{Math.round(r.toMs / 60000)} мин</span>
            {role !== 'observer' && r.status === 'reserved' && <><B disabled={pending} onClick={() => act({action: 'flow_issue', reservationId: r.id}, 'Выдано')}>Выдать</B>
              <B disabled={pending} onClick={() => act({action: 'flow_cancel', reservationId: r.id}, 'Отменено')}>Отменить</B></>}
            {role !== 'observer' && r.status === 'issued' && <B disabled={pending} onClick={() => act({action: 'flow_return', reservationId: r.id}, 'Возвращено')}>Вернуть</B>}
          </div>)}
        </div>
        {full && <div className="hf-row">
          <Select aria-label="Что резервировать" value={form.item || ''} onChange={e => setForm({...form, item: e.target.value})}>
            <option value="">Кресло или каталка…</option>{movable(plan).map(o => <option key={o.id} value={o.id}>{o.code || o.id}</option>)}
          </Select>
          <Input aria-label="Эпизод" placeholder="ID эпизода" value={form.episode || ''} onChange={e => setForm({...form, episode: e.target.value})}/>
          <Input aria-label="С минуты" type="number" value={form.fromMin ?? 0} onChange={e => setForm({...form, fromMin: e.target.value})}/>
          <Input aria-label="До минуты" type="number" value={form.toMin ?? 30} onChange={e => setForm({...form, toMin: e.target.value})}/>
          <B disabled={pending || !form.item || !form.episode} onClick={() => act({action: 'flow_reserve', itemId: form.item, holderType: 'episode',
            holderId: form.episode.trim(), fromMs: Number(form.fromMin ?? 0) * 60000, toMs: Number(form.toMin ?? 30) * 60000, acceptAlternative: true}, 'Зарезервировано')}>Зарезервировать</B>
        </div>}
      </>}
    </section>
  </div>
}
