import React, {useEffect, useState} from 'react'
import {StudioButton as B, StudioSelect as Select, StudioInput as Input} from 'studio-ui'

const uid = () => (globalThis.crypto?.randomUUID?.() || String(Date.now()) + Math.random()).slice(0, 64)
const money = c => (c / 100).toFixed(2) + ' USD'
const min = ms => Math.round(ms / 60000) + ' мин'
export const moduleTabs = {schedule: 'Расписание', equipment: 'Оборудование', kitchen: 'Кухня', laundry: 'Прачечная', finance: 'Финансы',
  relatives: 'Родственники', analysis: 'Сравнение и обучение', reports: 'Отчёты'}

// D01–D09 and W3, W6–W8 in one dialog. Every list comes from the plugin, already filtered by role.
export function Modules({api, role, plan, close, initial}) {
  const [tab, setTab] = useState(initial?.tab ?? 'schedule'), [data, setData] = useState(initial?.data ?? {})
  const [form, setForm] = useState({}), [pending, busy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('')
  const full = role === 'coordinator' || role === 'tester'
  const set = (k, v) => setForm(f => ({...f, [k]: v}))
  const call = args => api({role, ...args})
  async function load(t = tab) {
    const next = {...data}
    try {
      if (t === 'schedule') next.schedule = await call({action: 'schedule_read'})
      if (['equipment', 'kitchen', 'laundry'].includes(t)) next[t] = await call({action: 'services_read', section: t})
      if (t === 'finance') { next.finance = await call({action: 'services_read', section: 'finance'}); next.summary = await call({action: 'finance_summary'}) }
      if (t === 'relatives') next.relatives = await call({action: 'relative_diagnostics'})
      if (t === 'analysis') next.training = await call({action: 'training_read'})
      if (t === 'reports') {
        next.hygiene = await call({action: 'hygiene_read'})
        next.climate = await call({action: 'climate_read'})
        if (full) next.fatigue = await call({action: 'fatigue_read'})
      }
      setData(next)
    } catch (e) { setError(e.message) }
  }
  async function act(args, ok, after) {
    if (pending) return
    busy(true); setError(''); setNotice('')
    try { const r = await call({...args, commandId: uid()}); after?.(r); await load(); setNotice(ok) } catch (e) { setError(e.message) } finally { busy(false) }
  }
  const json = (k, fallback) => { try { return JSON.parse(form[k] || fallback) } catch { throw Error('Неверный JSON в поле') } }
  useEffect(() => { if (!initial) load(tab) }, [tab, role])
  const s = data.schedule, draft = s?.draft
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="Модули больницы" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry hf-modules">
      <div className="hf-row"><h2>Модули больницы</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      <div className="hf-row" role="tablist">{Object.entries(moduleTabs).map(([k, v]) => <B key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{v}</B>)}</div>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}

      {tab === 'schedule' && <>
        <small>Черновик строится по квалификации, отпускам, лимиту смен и отдыху после ночи; при равенстве — по медиане времени задач. Утверждает координатор.</small>
        {full && <div className="hf-row">
          <label>С дня<Input type="number" value={form.fromDay ?? 0} onChange={e => set('fromDay', e.target.value)}/></label>
          <label>Дней<Input type="number" value={form.days ?? 7} onChange={e => set('days', e.target.value)}/></label>
          <B disabled={pending} onClick={() => act({action: 'schedule_generate', fromDay: Number(form.fromDay ?? 0), days: Number(form.days ?? 7)}, 'Черновик построен')}>Построить черновик</B>
          {draft?.revision && <B disabled={pending} onClick={() => act({action: 'schedule_approve', draftRevision: draft.revision}, 'Расписание утверждено')}>Утвердить</B>}
        </div>}
        {full && <details><summary>Потребность (JSON)</summary>
          <textarea aria-label="Потребность" rows={4} value={form.demand ?? JSON.stringify(s?.demand ?? [], null, 0)} onChange={e => set('demand', e.target.value)}/>
          <B disabled={pending} onClick={() => act({action: 'schedule_demand_set', demand: json('demand', '[]')}, 'Потребность сохранена')}>Сохранить потребность</B></details>}
        {draft?.assignments && <div className="hf-revision-delta" data-draft={draft.revision}>
          {draft.deficits.map((d, i) => <div key={'d' + i} role="alert">Дефицит: день {d.day} · {d.slot} · {d.departmentId} · не хватает {d.missing}</div>)}
          {draft.assignments.map((a, i) => <div key={i}>День {a.day} · {a.slot === 'night' ? 'ночь' : 'день'} · {a.departmentId} · {a.staffId}<br/><small>{a.why}</small></div>)}
        </div>}
        {s?.approved?.revision && <p>Утверждён черновик {s.approved.revision}</p>}
      </>}

      {tab === 'equipment' && data.equipment && <>
        <div className="hf-revision-delta">{Object.values(data.equipment.items || {}).map(it => <div key={it.id} className="hf-registry-row">
          <span>{it.name} · метка {it.tag}{it.itemId && ` · ${it.itemId}`}{it.nextCheckMs !== undefined && it.nextCheckMs < 9e15 && ` · проверка до ${min(it.nextCheckMs)}`}</span>
          <B disabled={pending} onClick={() => act({action: 'equipment_repair', equipmentId: it.id, costCents: Number(form['cost:' + it.id] || 0)}, 'Ремонт записан')}>Записать ремонт</B>
          <Input aria-label={'Стоимость ремонта ' + it.id} type="number" placeholder="центы" value={form['cost:' + it.id] || ''} onChange={e => set('cost:' + it.id, e.target.value)}/>
        </div>)}</div>
        <p>Ремонтов: {(data.equipment.repairs || []).length}</p>
        {full && <details><summary>Импорт паспортов (JSON)</summary>
          <textarea aria-label="Импорт оборудования" rows={4} value={form.eq || ''} onChange={e => set('eq', e.target.value)} placeholder='[{"externalId":"EQ-1","name":"Wheelchair","tag":"T-1","itemId":"WC-1","nextCheckMs":3600000}]'/>
          <B disabled={pending} onClick={() => act({action: 'equipment_import', importId: form.eqId || uid(), items: json('eq', '[]')}, 'Импорт выполнен')}>Импортировать</B></details>}
      </>}

      {tab === 'kitchen' && data.kitchen && <>
        <div className="hf-row">
          <label>День<Input type="number" value={form.day ?? 0} onChange={e => set('day', e.target.value)}/></label>
          <Select aria-label="Приём пищи" value={form.slot || 'lunch'} onChange={e => set('slot', e.target.value)}>
            <option value="breakfast">Завтрак</option><option value="lunch">Обед</option><option value="dinner">Ужин</option></Select>
          {full && <B disabled={pending} onClick={() => act({action: 'kitchen_generate', day: Number(form.day ?? 0), slot: form.slot || 'lunch'}, 'Заказы сформированы')}>Сформировать</B>}
          <B disabled={pending} onClick={() => act({action: 'kitchen_reconcile', day: Number(form.day ?? 0), slot: form.slot || 'lunch'}, 'Сверено')}>Сверить</B>
        </div>
        <div className="hf-revision-delta">{data.kitchen.orders.map((o, i) => <div key={i}>{o.bed} · {o.diet} · день {o.day} · {o.slot}</div>)}</div>
        <small>Список кухни: только койка и диета.</small>
      </>}

      {tab === 'laundry' && data.laundry && <>
        <p>Чистое {data.laundry.clean} · в работе {data.laundry.inUse} · в прачечной {data.laundry.atLaundry} · на сверке {data.laundry.reconcile}</p>
        <div className="hf-row">
          <Input aria-label="Количество" type="number" placeholder="кол-во" value={form.qty || ''} onChange={e => set('qty', e.target.value)}/>
          <Input aria-label="Пересчитано" type="number" placeholder="пересчитано" value={form.counted || ''} onChange={e => set('counted', e.target.value)}/>
          <Input aria-label="Партия" placeholder="партия" value={form.batch || ''} onChange={e => set('batch', e.target.value)}/>
        </div>
        <div className="hf-row">
          <B disabled={pending} onClick={() => act({action: 'laundry_receive', expected: Number(form.qty), counted: Number(form.counted)}, 'Поставка принята')}>Принять поставку</B>
          <B disabled={pending} onClick={() => act({action: 'laundry_send', batchId: form.batch, qty: Number(form.qty)}, 'Отправлено в стирку')}>В стирку</B>
          <B disabled={pending} onClick={() => act({action: 'laundry_return', batchId: form.batch, counted: Number(form.counted)}, 'Партия вернулась')}>Возврат партии</B>
          <B disabled={pending} onClick={() => act({action: 'laundry_issue', qty: Number(form.qty)}, 'Выдано')}>Выдать</B>
        </div>
      </>}

      {tab === 'finance' && data.finance && <>
        <div className="hf-revision-delta">{Object.entries(data.finance.rates || {}).map(([k, r]) => <div key={k}>{k}: {money(r.perTaskCents)} за задачу (эталон {money(r.totalCents)} / {r.tasks})</div>)}</div>
        <div className="hf-row">
          <Input aria-label="Тип задачи" placeholder="тип (care)" value={form.kind || ''} onChange={e => set('kind', e.target.value)}/>
          <Input aria-label="Эталон, центы" type="number" placeholder="эталон, центы" value={form.total || ''} onChange={e => set('total', e.target.value)}/>
          <Input aria-label="Задач в эталоне" type="number" placeholder="задач" value={form.tasks || ''} onChange={e => set('tasks', e.target.value)}/>
          <B disabled={pending} onClick={() => act({action: 'finance_rate_set', kind: form.kind, totalCents: Number(form.total), tasks: Number(form.tasks)}, 'Ставка сохранена')}>Сохранить ставку</B>
        </div>
        {data.summary && <p data-finance>Известная часть {money(data.summary.knownCents)} (задачи {money(data.summary.tasksCents)}, ремонты {money(data.summary.repairsCents)})
          {Object.keys(data.summary.tasksWithoutRate || {}).length > 0 && <> · без ставки: {Object.entries(data.summary.tasksWithoutRate).map(([k, c]) => `${k} ${c}`).join(', ')}</>}</p>}
      </>}

      {tab === 'relatives' && <>
        {data.relatives && <p>Активных приглашений {data.relatives.activeGrants} · отозвано {data.relatives.revokedGrants}</p>}
        {full && <div className="hf-row">
          <Input aria-label="Эпизод" placeholder="ID эпизода" value={form.ep || ''} onChange={e => set('ep', e.target.value)}/>
          <B disabled={pending} onClick={() => act({action: 'relative_grant', episodeId: form.ep, fields: ['status', 'department', 'room']}, 'Приглашение создано',
            r => set('lastGrant', `${r.grantId} · код ${r.accessCode}`))}>Пригласить</B>
          <Input aria-label="Приглашение" placeholder="ID приглашения" value={form.grant || ''} onChange={e => set('grant', e.target.value)}/>
          <B disabled={pending} onClick={() => act({action: 'relative_revoke', grantId: form.grant}, 'Доступ отозван')}>Отозвать</B>
        </div>}
        {form.lastGrant && <p>Передайте родственнику: {form.lastGrant}</p>}
      </>}

      {tab === 'analysis' && <>
        <h3>Сравнение с перепланировкой</h3>
        <textarea aria-label="Поездки" rows={2} placeholder='[{"from":"R204","to":"C1","count":10}]' value={form.trips || ''} onChange={e => set('trips', e.target.value)}/>
        <textarea aria-label="План варианта" rows={2} placeholder="JSON плана варианта" value={form.variant || ''} onChange={e => set('variant', e.target.value)}/>
        <B disabled={pending} onClick={async () => { busy(true); setError(''); try { set('cmp', await call({action: 'compare_routes', variantPlan: json('variant', 'null'), trips: json('trips', '[]')})) } catch (e) { setError(e.message) } finally { busy(false) } }}>Сравнить</B>
        {form.cmp && <p data-compare>База {form.cmp.baseTotalCm / 100} м · вариант {form.cmp.variantTotalCm / 100} м · разница {form.cmp.deltaCm / 100} м
          {form.cmp.deltaPercentTenths != null && ` (${form.cmp.deltaPercentTenths / 10} %)`} · недостижимо: база {form.cmp.unreachableBase}, вариант {form.cmp.unreachableVariant}</p>}
        <h3>Обучение</h3>
        {data.training && <div className="hf-revision-delta">{Object.entries(data.training.scenarios || {}).map(([k, v]) => <div key={k}>{k} · версий {v.versions.length}</div>)}
          {(data.training.attempts || []).slice(-10).map(a => <div key={a.attempt}>Попытка {a.attempt} · {a.name} v{a.version} · {a.status === 'gateway-failed' ? 'сбой учебного шлюза' : `пропущено ${a.missedAcceptances}`}</div>)}</div>}
      </>}

      {tab === 'reports' && <>
        <h3>Гигиена рук</h3>
        {data.hygiene && <div className="hf-revision-delta">{data.hygiene.departments.map(d => <div key={d.departmentId}>{d.departmentId || '—'}: {d.compliant}/{d.entries} ({d.percentTenths / 10} %)</div>)}</div>}
        <h3>Климат</h3>
        {data.climate && <div className="hf-revision-delta">
          {(data.climate.requests || []).filter(r => r.status === 'open').map(r => <div key={r.id}>{r.id} · {r.room} · {r.kind} {r.value / 100}</div>)}
          {(data.climate.gaps || []).map(g => <div key={g.room}>Нет данных: {g.room}</div>)}
          {data.climate.invalid > 0 && <div>Отклонено недостоверных измерений: {data.climate.invalid}</div>}</div>}
        {full && <><h3>Утомление</h3>
          {data.fatigue && <div className="hf-revision-delta">{data.fatigue.staff.map(f => <div key={f.staffId}>{f.staffId} · на смене {min(f.onShiftMs)} · открытых задач {f.openTasks}
            {f.heartRate != null && ` · пульс ${f.heartRate}`} · {f.hints.join(', ')}</div>)}{!data.fatigue.staff.length && <p>Подсказок нет</p>}</div>}</>}
      </>}
    </section>
  </div>
}
