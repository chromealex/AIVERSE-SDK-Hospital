import React, {useEffect, useRef, useState} from 'react'
import {StudioButton as B, StudioSelect as Select, StudioInput as Input} from 'studio-ui'
import {taskKinds, taskStatuses, noticeKinds, clock, actions, byStatus, personName} from './work.js'

const uid = () => (globalThis.crypto?.randomUUID?.() || String(Date.now()) + Math.random()).slice(0, 64)
const tabs = {tasks:'Задачи', board:'Кто чем занят', notices:'Уведомления', shifts:'Смены'}

// H04 work and W2 board. The viewer is a role (nurse by staff member) like «Персонал и пациенты»; lists come filtered
// from the service. Writes carry a commandId and a clientId, so a lost connection blocks them until reconciliation.
export function Work({api, role, plan, close, initial}) {
  const [viewer, setViewer] = useState(initial?.viewer ?? {role: role === 'observer' ? 'observer' : role, staffId: '', departmentId: ''})
  const [data, setData] = useState(initial?.data ?? null), [board, setBoard] = useState(initial?.board ?? null)
  const [people, setPeople] = useState(initial?.people ?? null), [tab, setTab] = useState(initial?.tab ?? 'tasks')
  const [pending, busy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('')
  const [form, setForm] = useState({}), [offline, setOffline] = useState(false)
  const client = useRef('studio-' + uid().slice(0, 8))
  const who = () => viewer.role === 'nurse' ? {role: 'nurse', staffId: viewer.staffId} : {role: viewer.role}
  const full = viewer.role === 'coordinator' || viewer.role === 'tester'
  const beds = (plan?.items || []).filter(o => o.kind === 'bed')
  const departments = plan?.departments || []

  async function refresh() {
    const [w, b] = await Promise.all([api({action: 'work_read', ...who()}), api({action: 'work_board', ...who()})])
    setData(w); setBoard(b)
  }
  async function act(args, ok) {
    if (pending) return
    busy(true); setError(''); setNotice('')
    try {
      await api({...args, ...who(), commandId: uid(), clientId: client.current})
      await refresh()
      if (ok) setNotice(ok)
    } catch (e) {
      setError(e.message)
      if (/Reconcile/.test(e.message)) setOffline(true)
    } finally { busy(false) }
  }
  async function reconcile() {
    busy(true); setError('')
    try { await api({action: 'work_sync', ...who(), clientId: client.current}); setOffline(false); await refresh(); setNotice('Сверено') }
    catch (e) { setError(e.message) } finally { busy(false) }
  }
  useEffect(() => {
    if (initial) return
    refresh().catch(e => setError(e.message))
    api({action: 'registry_read', role: role === 'observer' ? 'observer' : 'coordinator'}).then(setPeople).catch(() => setPeople(null))
    const t = setInterval(() => refresh().catch(() => {}), 2000)
    return () => clearInterval(t)
  }, [viewer.role, viewer.staffId])

  const staff = people?.staff || []
  const nurses = staff.filter(s => s.role === 'nurse' && !s.revoked)
  const sameDept = d => staff.filter(s => s.departmentId === d && !s.revoked)
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="Задачи и смены" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry hf-work">
      <div className="hf-row"><h2>Задачи и смены</h2><span>Время смены {clock(data?.nowMs)}</span><B disabled={pending} onClick={close}>Закрыть</B></div>
      <div className="hf-row">
        <label>Смотреть как
          <Select disabled={pending} value={viewer.role} onChange={e => {
            const r = e.target.value, n = nurses[0]
            setViewer(r === 'nurse' ? {role: r, staffId: n?.id || '', departmentId: n?.departmentId || ''} : {role: r, staffId: '', departmentId: ''})
          }}>
            {['coordinator', 'tester', 'nurse', 'observer'].filter(k => role !== 'observer' || k === 'observer')
              .map(k => <option key={k} value={k} disabled={k === 'nurse' && !nurses.length}>{{coordinator: 'Координатор', tester: 'Тестировщик', nurse: 'Медсестра', observer: 'Наблюдатель'}[k]}</option>)}
          </Select>
        </label>
        {viewer.role === 'nurse' && <Select disabled={pending} aria-label="Сотрудник" value={viewer.staffId} onChange={e => {
          const s = nurses.find(x => x.id === e.target.value); setViewer({role: 'nurse', staffId: s.id, departmentId: s.departmentId})
        }}>{nurses.map(s => <option key={s.id} value={s.id}>{personName(s)} · {s.departmentId}</option>)}</Select>}
        {full && <><B disabled={pending} onClick={() => act({action: 'work_step', seconds: 60}, '+1 мин')}>+1 мин</B>
          <B disabled={pending} onClick={() => act({action: 'work_step', seconds: 300}, '+5 мин')}>+5 мин</B></>}
      </div>
      {offline && <p role="alert">Связь терялась: запись заблокирована до сверки. <B disabled={pending} onClick={reconcile}>Сверить</B></p>}
      {error && !offline && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      <div className="hf-row" role="tablist">{Object.entries(tabs).map(([k, v]) =>
        <B key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{v}</B>)}</div>
      {!data && <p>Загрузка…</p>}
      {data && tab === 'tasks' && <>
        {full && <div className="hf-row">
          <Select aria-label="Отделение задачи" value={form.dept || ''} onChange={e => setForm({...form, dept: e.target.value})}>
            <option value="">Отделение…</option>{departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
          <Select aria-label="Тип задачи" value={form.kind || 'care'} onChange={e => setForm({...form, kind: e.target.value})}>
            {['care', 'delivery', 'custom'].map(k => <option key={k} value={k}>{taskKinds[k]}</option>)}
          </Select>
          <Input aria-label="Название задачи" placeholder="Что сделать" value={form.title || ''} onChange={e => setForm({...form, title: e.target.value})}/>
          <B disabled={pending || !form.dept || !form.title} onClick={() => act({action: 'work_task_create', kind: form.kind || 'care', title: form.title.trim(), departmentId: form.dept}, 'Задача создана')}>Создать</B>
        </div>}
        <div className="hf-revision-delta" data-work-revision={data.workRevision}>
          {!data.tasks.length && <p>Нет задач</p>}
          {byStatus(data.tasks).map(t => <div key={t.id} className="hf-registry-row" data-task={t.id}>
            <span><strong>{t.id}</strong> · {taskKinds[t.kind] || t.kind} · {t.title} · {taskStatuses[t.status] || t.status}
              <br/><small>{t.departmentId}{t.toDepartment && ` → ${t.toDepartment}`}{t.bed && ` · койка ${t.fromBed ? t.fromBed + ' → ' : ''}${t.bed}`}
                {t.episode && ` · ${personName(t.episode)}`}{t.assigneePerson && ` · исполнитель ${personName(t.assigneePerson)}`}</small></span>
            {actions(t, viewer).map(a => a === 'offer'
              ? <span key={a} className="hf-row">
                  <Select aria-label={'Кандидаты ' + t.id} multiple value={form['c:' + t.id] || []}
                    onChange={e => setForm({...form, ['c:' + t.id]: [...e.target.selectedOptions].map(o => o.value)})}>
                    {sameDept(t.departmentId).map(s => <option key={s.id} value={s.id}>{personName(s)}</option>)}
                  </Select>
                  <B disabled={pending || !(form['c:' + t.id] || []).length} onClick={() => act({action: 'work_offer', taskId: t.id, candidates: form['c:' + t.id]}, 'Предложено')}>Предложить</B>
                </span>
              : <B key={a} disabled={pending} onClick={() => act({action: {accept: 'work_accept', start: 'work_start', done: 'work_done', confirm: 'work_transfer_confirm', cancel: 'work_cancel'}[a], taskId: t.id},
                  {accept: 'Принято', start: 'Начато', done: 'Готово', confirm: 'Перевод подтверждён', cancel: 'Отменено'}[a])}>
                  {{accept: 'Принять', start: 'Начать', done: 'Готово', confirm: 'Подтвердить приём', cancel: 'Отменить'}[a]}</B>)}
          </div>)}
        </div>
        {(full || viewer.role === 'nurse') && <div className="hf-row">
          <Select aria-label="Пациент для перевода" value={form.ep || ''} onChange={e => setForm({...form, ep: e.target.value})}>
            <option value="">Перевести пациента…</option>
            {(board?.patients || []).filter(p => p.bed).map(p => <option key={p.id} value={p.id}>{personName(p)} · {p.bed}</option>)}
          </Select>
          <Select aria-label="Койка назначения" value={form.bed || ''} onChange={e => setForm({...form, bed: e.target.value})}>
            <option value="">Куда…</option>{beds.map(b => <option key={b.id} value={b.id}>{b.code || b.id}</option>)}
          </Select>
          <B disabled={pending || !form.ep || !form.bed} onClick={() => act({action: 'work_transfer_request', episodeId: form.ep, bed: form.bed}, 'Запрошен перевод')}>Запросить перевод</B>
        </div>}
      </>}
      {data && tab === 'board' && board && <div className="hf-revision-delta">
        <h3>Персонал</h3>
        {board.staff.map(s => <div key={s.id} className="hf-registry-row" data-staff={s.id}>
          <span><strong>{personName(s)}</strong> · {s.departmentId} · {s.onDuty ? 'на смене' : 'не на смене'}{s.room && ` · сейчас в ${s.room}`}
            <br/><small>{s.tasks.length ? s.tasks.map(t => `${t.id} ${taskKinds[t.kind] || t.kind}: ${taskStatuses[t.status]}`).join(' · ') : 'нет задач'}</small></span>
        </div>)}
        <h3>Пациенты</h3>
        {board.patients.map(p => <div key={p.id} data-patient={p.id}>{personName(p)} · {p.departmentId} · {p.bed ? 'койка ' + p.bed : 'без койки'}{p.room && ` · сейчас в ${p.room}`}</div>)}
      </div>}
      {data && tab === 'notices' && <div className="hf-revision-delta">
        {!data.notices.length && <p>Нет уведомлений</p>}
        {data.notices.map(n => <div key={n.id} className="hf-registry-row" data-notice={n.id}>
          <span><strong>{noticeKinds[n.kind] || n.kind}</strong> · {clock(n.atMs)}{n.taskId && ` · ${n.taskId}`}
            {n.kind === 'handover' && ` · от ${personName(staff.find(s => s.id === n.from)) || n.from} · задачи ${n.tasks.join(', ')}`}
            {n.acknowledged && ' · принято'}</span>
          {n.kind === 'handover' && !n.acknowledged && viewer.role !== 'observer' && <>
            {full && <Select aria-label={'Кому передать ' + n.id} value={form['h:' + n.id] || ''} onChange={e => setForm({...form, ['h:' + n.id]: e.target.value})}>
              <option value="">Кому…</option>{sameDept(n.departmentId).filter(s => s.id !== n.from).map(s => <option key={s.id} value={s.id}>{personName(s)}</option>)}
            </Select>}
            <B disabled={pending || (full && !form['h:' + n.id])} onClick={() => act({action: 'work_handover_accept', shiftId: n.shiftId, from: n.from,
              ...(full ? {staffId: form['h:' + n.id]} : {})}, 'Передача принята')}>Принять смену</B>
          </>}
        </div>)}
      </div>}
      {data && tab === 'shifts' && <div className="hf-revision-delta">
        {data.shifts.map(s => <div key={s.id} className="hf-registry-row" data-shift={s.id}>
          <span><strong>{s.id}</strong> · {s.departmentId} · {clock(s.startMs)}–{clock(s.endMs)} · {{open: 'идёт', handover: 'передача', closed: 'закрыта'}[s.status]}
            <br/><small>{s.staff.map(id => personName(staff.find(x => x.id === id)) || id).join(', ')}</small></span>
          {full && s.status !== 'closed' && <B disabled={pending} onClick={() => act({action: 'work_shift_close', shiftId: s.id}, 'Смена закрыта')}>Закрыть</B>}
        </div>)}
        {full && <div className="hf-row">
          <Select aria-label="Отделение смены" value={form.sdept || ''} onChange={e => setForm({...form, sdept: e.target.value, sstaff: []})}>
            <option value="">Отделение…</option>{departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
          <Select aria-label="Сотрудники смены" multiple value={form.sstaff || []} onChange={e => setForm({...form, sstaff: [...e.target.selectedOptions].map(o => o.value)})}>
            {sameDept(form.sdept).map(s => <option key={s.id} value={s.id}>{personName(s)}</option>)}
          </Select>
          <Input aria-label="Длительность, мин" type="number" value={form.minutes || 720} onChange={e => setForm({...form, minutes: e.target.value})}/>
          <B disabled={pending || !form.sdept || !(form.sstaff || []).length} onClick={() => act({action: 'work_shift_open', departmentId: form.sdept,
            staff: form.sstaff, minutes: Number(form.minutes || 720)}, 'Смена открыта')}>Открыть смену</B>
        </div>}
      </div>}
    </section>
  </div>
}
