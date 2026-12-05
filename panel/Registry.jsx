import React, {useEffect, useRef, useState} from 'react'
import {StudioButton as B, StudioSelect as Select} from 'studio-ui'
import {roles, kinds, displayName, parseImport, placementRequest, identity, byDepartment, freeBeds} from './registry.js'

const uid = () => (globalThis.crypto?.randomUUID?.() || String(Date.now()) + Math.random()).slice(0, 64)

// H03 directories and placement. The viewer picks a role (and, for a nurse, which staff member); every list comes
// from the service already filtered for that role, so the dialog never filters names itself.
export function Registry({api, role, plan, close, changed, initial}) {
  const [viewer, setViewer] = useState(initial?.viewer ?? {role: role === 'observer' ? 'observer' : role, staffId: ''})
  // initial: {data, occupancy, journal, staff} for render tests; Studio starts empty and reads the service.
  const [data, setData] = useState(initial?.data ?? null), [occupancy, setOccupancy] = useState(initial?.occupancy ?? null),
    [journal, setJournal] = useState(initial?.journal ?? [])
  const [staffAll, setStaffAll] = useState(initial?.staff ?? [])
  const [pending, busy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('')
  const [target, setTarget] = useState({})
  const file = useRef(null), cache = useRef(null)
  const call = args => api({...args, ...identity(viewer)})

  async function refresh(force = false) {
    const previous = !force && cache.current
    const next = await call({action: 'registry_read', ...(previous ? {sinceRegistryRevision: previous.registryRevision} : {})})
    const occ = await call({action: 'occupancy_read'})
    setOccupancy(occ)
    if (!next.unchanged) {
      cache.current = next
      setData(next)
      setJournal((await call({action: 'registry_history', limit: 50})).entries)
    }
  }
  async function act(fn, ok) {
    if (pending) return
    busy(true); setError(''); setNotice('')
    try { await fn(); if (ok) setNotice(ok) } catch (e) { setError(e.message) } finally { busy(false) }
  }
  useEffect(() => { cache.current = null; setData(null); act(() => refresh(true)) }, [viewer.role, viewer.staffId])
  // The nurse list comes from the coordinator view of the registry (the demo has no sign-in).
  useEffect(() => {
    if (role === 'observer') return
    api({action: 'registry_read', role: 'coordinator'}).then(r => setStaffAll(r.staff.filter(s => s.role === 'nurse' && !s.revoked)))
      .catch(() => setStaffAll([]))
  }, [data?.registryRevision])

  async function importFile(f) {
    const parsed = parseImport(await f.text(), f.name)
    await call({action: 'registry_import', ...parsed})
    await refresh(true)
  }
  async function place(kind, episode) {
    const bed = target[episode.id]
    const r = placementRequest(viewer, kind, {episodeId: episode.id, bed: kind === 'release' ? episode.bed : bed,
      fromBed: episode.bed}, {draft: occupancy.draftRevision, registry: data.registryRevision}, uid())
    await call(r)
    await refresh(true)
    changed?.()
  }
  const writable = viewer.role !== 'observer' && data && occupancy?.draftRevision > 0
  const groups = data ? byDepartment(plan, data.episodes) : []
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="Персонал и пациенты" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry">
      <div className="hf-row"><h2>Персонал и пациенты</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      <small>Синтетические записи. Роль определяет, что видно: медсестра — только своё отделение, наблюдатель — без имён.</small>
      <div className="hf-row">
        <label>Смотреть как
          <Select disabled={pending} value={viewer.role} onChange={e => setViewer({role: e.target.value, staffId: e.target.value === 'nurse' ? staffAll[0]?.id || '' : ''})}>
            {Object.entries(roles).filter(([k]) => role !== 'observer' || k === 'observer')
              .map(([k, v]) => <option key={k} value={k} disabled={k === 'nurse' && !staffAll.length}>{v}</option>)}
          </Select>
        </label>
        {viewer.role === 'nurse' && <label>Сотрудник
          <Select disabled={pending} value={viewer.staffId} onChange={e => setViewer({role: 'nurse', staffId: e.target.value})}>
            {staffAll.map(s => <option key={s.id} value={s.id}>{displayName(s)} · {s.departmentId}</option>)}
          </Select>
        </label>}
        <B disabled={pending} onClick={() => act(() => refresh(true))}>Обновить</B>
      </div>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {(viewer.role === 'coordinator' || viewer.role === 'tester') && <div className="hf-row">
        <input ref={file} type="file" accept="application/json,.json" hidden onChange={e => {
          const f = e.target.files?.[0]; e.target.value = ''
          if (f) act(() => importFile(f), 'Импорт выполнен')
        }}/>
        <B disabled={pending} onClick={() => file.current?.click()}>Импорт справочника (JSON)</B>
      </div>}
      {data && <>
        <p data-registry-revision={data.registryRevision}>Ревизия справочника: {data.registryRevision}
          {data.departmentId && <> · Отделение {data.departmentId}</>}</p>
        <h3>Пациенты</h3>
        {!groups.length && <p>Нет видимых эпизодов</p>}
        {groups.map(g => <section key={g.id} className="hf-extra">
          <strong>{g.name}</strong>
          {g.episodes.map(e => <div key={e.id} className="hf-registry-row" data-episode={e.id}>
            <span>{e.id} · {displayName(e)} · {e.status === 'active' ? (e.bed ? 'койка ' + e.bed : 'без койки') : 'выписан'}</span>
            {writable && e.status === 'active' && <>
              <Select disabled={pending} value={target[e.id] || ''} aria-label={'Койка для ' + e.id}
                onChange={ev => setTarget({...target, [e.id]: ev.target.value})}>
                <option value="">Койка…</option>
                {freeBeds(occupancy, e.bed ? undefined : e.departmentId).map(b => <option key={b} value={b}>{b}</option>)}
              </Select>
              {!e.bed && <B disabled={pending || !target[e.id]} onClick={() => act(() => place('admit', e), 'Пациент размещён')}>Разместить</B>}
              {e.bed && <B disabled={pending || !target[e.id]} onClick={() => act(() => place('transfer', e), 'Перевод выполнен')}>Перевести</B>}
              {e.bed && <B disabled={pending} onClick={() => act(() => place('release', e), 'Койка освобождена')}>Выписать</B>}
            </>}
          </div>)}
        </section>)}
        <h3>Персонал</h3>
        <div className="hf-revision-delta">{data.staff.map(s => <div key={s.id}>{s.id} · {displayName(s)} · {roles[s.role] || s.role} · {s.departmentId}{s.revoked && ' · доступ отозван'}</div>)}</div>
        <h3>Журнал</h3>
        <div className="hf-revision-delta">{journal.map(j => <div key={j.seq}>#{j.seq} · {kinds[j.kind] || j.kind}
          {j.episodeId && <> · {j.episodeId}</>}{j.fromBed && <> · {j.fromBed} →</>}{j.bed && <> {j.bed}</>}
          {j.kind === 'import' && <> · +{j.added} / изм. {j.updated}</>}{j.targetStaffId && <> · {j.targetStaffId}</>}</div>)}
          {!journal.length && <p>Нет записей</p>}</div>
      </>}
    </section>
  </div>
}
