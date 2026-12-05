import React, {useEffect, useRef, useState} from 'react'
import {StudioButton as B, StudioSelect as Select, StudioInput as Input} from 'studio-ui'
import {deviceKinds, alertKinds, assignTypes, assignTypeNames, guessKind, ago, batteryText, environmentText,
  assigneeText, mergeProfiles, openAlerts} from './devices.js'

const tabs = {devices:'Устройства', discovered:'Обнаруженные', alerts:'Тревоги', profiles:'Профили'}

// Devices of any vendor through DeviceLink profiles. Lists arrive already filtered for the role; management is for
// coordinator and tester. `initial` feeds render tests; Studio starts empty and polls the service.
export function Devices({api, role, plan, close, initial}) {
  const [data, setData] = useState(initial?.data ?? null), [people, setPeople] = useState(initial?.people ?? null)
  const [tab, setTab] = useState(initial?.tab ?? 'devices'), [pending, busy] = useState(false)
  const [error, setError] = useState(''), [notice, setNotice] = useState(''), [now, setNow] = useState(initial?.now ?? Date.now())
  const [form, setForm] = useState({})
  const files = useRef(null), cache = useRef(null)
  const manage = role === 'coordinator' || role === 'tester'
  const rooms = (plan?.items || []).filter(o => o.kind === 'room')
  const roomName = id => { const r = rooms.find(o => o.id === id); return r ? `${r.code || r.id}${r.name ? ' · ' + r.name : ''}` : id }

  async function refresh(force = false) {
    const prev = !force && cache.current
    const next = await api({action: 'device_list', role, ...(prev ? {sinceDevicesRevision: prev.devicesRevision} : {})})
    if (!next.unchanged) { cache.current = next; setData(next) }
    setNow(Date.now())
  }
  async function act(fn, ok) {
    if (pending) return
    busy(true); setError(''); setNotice('')
    try { await fn(); await refresh(true); if (ok) setNotice(ok) } catch (e) { setError(e.message) } finally { busy(false) }
  }
  const change = (action, args) => api({action, role, devicesRevision: data.devicesRevision, ...args})
  useEffect(() => {
    if (initial) return
    act(() => refresh(true))
    const timer = setInterval(() => refresh().catch(() => {}), 2000)
    return () => clearInterval(timer)
  }, [role])
  useEffect(() => {
    if (initial || !manage) return
    api({action: 'registry_read', role}).then(setPeople).catch(() => setPeople(null))
  }, [role])

  function targets(type) {
    if (type === 'staff') return (people?.staff || []).filter(s => !s.revoked).map(s => [s.id, `${s.surname} ${s.givenName} · ${s.departmentId}`])
    if (type === 'episode') return (people?.episodes || []).filter(e => e.status === 'active').map(e => [e.id, `${e.surname} ${e.givenName} · ${e.departmentId}`])
    if (type === 'room') return rooms.map(r => [r.id, roomName(r.id)])
    return []
  }
  const alerts = openAlerts(data?.alerts)
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="Устройства" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry hf-devices">
      <div className="hf-row"><h2>Устройства</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      <small>Любые производители через профили DeviceLink. Шлюзы передают данные через tools/device_bridge.py.</small>
      <div className="hf-row" role="tablist">
        {Object.entries(tabs).filter(([k]) => manage || (k !== 'discovered' && k !== 'profiles')).map(([k, v]) =>
          <B key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{v}{k === 'alerts' && alerts.length ? ` · ${alerts.length}` : ''}</B>)}
      </div>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {!data && <p>Загрузка…</p>}
      {data && tab === 'devices' && <div className="hf-revision-delta" data-devices-revision={data.devicesRevision}>
        {!data.devices.length && <p>Нет устройств. Подключите шлюз и добавьте устройства из «Обнаруженные».</p>}
        {data.devices.map(d => <div key={d.id} className="hf-registry-row" data-device={d.id}>
          <span><strong>{d.label}</strong> · {deviceKinds[d.kind] || d.kind}{d.status === 'retired' && ' · списано'}
            <br/><small>{assigneeText(d, roomName)}
              {d.presence && <> · сейчас: {roomName(d.presence.zone)}</>}
              {d.battery && <> · заряд {batteryText(d.battery)}</>}
              {d.environment && <> · {environmentText(d.environment)}</>}
              {d.vitals?.heartRate != null && <> · пульс {d.vitals.heartRate}</>}
              {' · '}{ago(d.last?.timeMs, now)}</small></span>
          {manage && d.status === 'active' && <>
            {d.kind === 'receiver' ? <Select disabled={pending} aria-label={'Помещение шлюза ' + d.label} value={d.room || ''}
                onChange={e => act(() => change('device_update', {id: d.id, room: e.target.value}), 'Шлюз размещён')}>
                <option value="">Не размещён</option>{rooms.map(r => <option key={r.id} value={r.id}>{roomName(r.id)}</option>)}
              </Select>
              : <Assign device={d} pending={pending} targets={targets} form={form} setForm={setForm}
                  assign={(type, target) => act(() => change('device_assign', {id: d.id, type, target}), 'Назначено')}/>}
            {d.assignedTo && <B disabled={pending} onClick={() => act(() => change('device_unassign', {id: d.id}), 'Снято')}>Снять</B>}
            <B disabled={pending} onClick={() => act(() => change('device_retire', {id: d.id}), 'Списано')}>Списать</B>
          </>}
        </div>)}
      </div>}
      {data && tab === 'discovered' && <div className="hf-revision-delta">
        {!data.discovered.length && <p>Новых устройств не слышно</p>}
        {data.discovered.map(d => <div key={d.identity} className="hf-registry-row" data-identity={d.identity}>
          <span>{d.identity}<br/><small>{d.format}{d.profile && ` · ${d.profile}`} · {d.receiver} · {d.rssi} дБм · {ago(d.timeMs, now)}</small></span>
          <Select disabled={pending} aria-label={'Тип ' + d.identity} value={form[d.identity] || guessKind(d.identity)}
            onChange={e => setForm({...form, [d.identity]: e.target.value})}>
            {Object.entries(deviceKinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <B disabled={pending} onClick={() => act(() => change('device_add', {identity: d.identity, kind: form[d.identity] || guessKind(d.identity)}), 'Устройство добавлено')}>Добавить</B>
        </div>)}
        {manage && <div className="hf-row">
          <Input aria-label="ID шлюза" placeholder="ID шлюза (MAC или имя)" value={form.gateway || ''} onChange={e => setForm({...form, gateway: e.target.value})}/>
          <B disabled={pending || !form.gateway} onClick={() => act(() => change('device_add', {identity: form.gateway.trim(), kind: 'receiver'}), 'Шлюз добавлен')}>Добавить шлюз</B>
        </div>}
      </div>}
      {data && tab === 'alerts' && <div className="hf-revision-delta">
        {!alerts.length && <p>Нет открытых тревог</p>}
        {alerts.map(a => {
          const d = data.devices.find(x => x.id === a.deviceId)
          return <div key={a.seq} className="hf-registry-row" data-alert={a.seq}>
            <span><strong>{alertKinds[a.kind] || a.kind}</strong> · {d?.label || a.deviceId}{d && <> · {assigneeText(d, roomName)}</>}
              {d?.presence && <> · {roomName(d.presence.zone)}</>} · {ago(a.timeMs, now)}</span>
            {manage && <B disabled={pending} onClick={() => act(() => change('device_alert_ack', {alertSeq: a.seq}), 'Принято')}>Принять</B>}
          </div>
        })}
      </div>}
      {data && tab === 'profiles' && <div className="hf-revision-delta">
        {data.profiles.map(p => <div key={p.id}><strong>{p.id}</strong> · {p.kind} · {p.vendor} {p.model}{p.notes && <><br/><small>{p.notes}</small></>}</div>)}
        <input ref={files} type="file" accept="application/json,.json" multiple hidden onChange={async e => {
          const list = [...(e.target.files || [])]; e.target.value = ''
          if (!list.length) return
          const texts = await Promise.all(list.map(f => f.text()))
          act(async () => {
            const profiles = mergeProfiles([], texts)
            const current = (await api({action: 'device_list', role})).devicesRevision
            await api({action: 'device_profiles_set', role, devicesRevision: current, profiles, profileMode: 'merge'})
          }, 'Профили установлены')
        }}/>
        <B disabled={pending} onClick={() => files.current?.click()}>Загрузить профили (JSON)</B>
        <small>Новое устройство подключается файлом профиля: где в данных шлюза адрес, сигнал и пакет, и в каких байтах заряд, кнопка или показания.</small>
      </div>}
    </section>
  </div>
}

function Assign({device, pending, targets, form, setForm, assign}) {
  const types = assignTypes[device.kind] || []
  const key = 'assign:' + device.id
  const type = form[key + ':type'] || types[0]
  if (!types.length) return null
  return <>
    {types.length > 1 && <Select disabled={pending} aria-label={'Кому ' + device.label} value={type}
      onChange={e => setForm({...form, [key + ':type']: e.target.value})}>
      {types.map(t => <option key={t} value={t}>{assignTypeNames[t]}</option>)}
    </Select>}
    {type === 'asset'
      ? <Input aria-label={'Оборудование для ' + device.label} placeholder="Название оборудования" value={form[key] || ''}
          onChange={e => setForm({...form, [key]: e.target.value})}/>
      : <Select disabled={pending} aria-label={'Назначить ' + device.label} value={form[key] || ''} onChange={e => setForm({...form, [key]: e.target.value})}>
          <option value="">{assignTypeNames[type]}…</option>
          {targets(type).map(([id, text]) => <option key={id} value={id}>{text}</option>)}
        </Select>}
    <B disabled={pending || !form[key]} onClick={() => assign(type, form[key].trim())}>Назначить</B>
  </>
}
