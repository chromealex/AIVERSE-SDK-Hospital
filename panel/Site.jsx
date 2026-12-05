import React, { useEffect, useMemo, useRef, useState } from 'react'
import { StudioButton as B, StudioInput as Input, StudioSelect as Select } from 'studio-ui'
import { buildings, buildingOf, mainBuilding } from './plan'
import {
  footprint, outline, placementOf, placeBuilding, unplaceBuilding, moveBuilding, rotateBuilding, setRoofLoad,
  duplicateBuilding, removeBuildingAll, addHelipad, addParking, updateSiteItem, removeSiteItem, setConnection,
  passages, addRoad, updateRoad, bendRoad, removeRoad, addGate, addDropoff, setProfile, roadLine, heading,
  siteBounds, toSite, connectionKinds, parkingKinds, roadTypes,
} from './site.js'

const uid = () => crypto.randomUUID?.() || Date.now() + '-' + Math.random()
const m = (cm) => (cm / 100).toLocaleString('ru-RU', { maximumFractionDigits: 2 })

// Numeric input in display units, committed on blur or Enter.
function Num({ title, value, scale = 1, min, max, change, step }) {
  const [text, set] = useState('')
  useEffect(() => set(value == null ? '' : String(value / scale).replace('.', ',')), [value, scale])
  function commit() {
    const v = Math.round(Number(text.replace(',', '.')) * scale)
    if (!Number.isFinite(v) || v < min || v > max || (step && v % step)) return set(value == null ? '' : String(value / scale).replace('.', ','))
    if (v !== value) change(v)
  }
  return (
    <label>
      {title}
      <Input value={text} onFocus={(e) => e.target.select()} onChange={(e) => set(e.target.value)} onBlur={commit}
        onKeyDown={(e) => e.key === 'Enter' && e.target.blur()} />
    </label>
  )
}
function Text({ title, value, change }) {
  const [text, set] = useState(value || '')
  useEffect(() => set(value || ''), [value])
  return (
    <label>
      {title}
      <Input value={text} onChange={(e) => set(e.target.value)} onBlur={() => text.trim() && text !== value && change(text.trim())}
        onKeyDown={(e) => e.key === 'Enter' && e.target.blur()} />
    </label>
  )
}
function Pick({ title, value, options, change }) {
  return (
    <label>
      {title}
      <Select value={value ?? ''} onChange={(e) => change(e.target.value)}>
        {options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
      </Select>
    </label>
  )
}

// Display only: the site is drawn from the plan and the native validation
// summary. Selection and editing happen in the inspector, not on the drawing.
// Drag offsets come from the engine's panel InputFlow events; the drawing itself has no handlers.
export function SiteView({ plan, summary, selected, issues, svgRef, view, dragging }) {
  const box = view || siteBounds(plan, summary)
  const shift = (id) => (dragging?.id === id ? `translate(${dragging.dx} ${dragging.dy})` : undefined)
  const bad = new Set(issues.map((e) => e.id))
  const s = plan.site || {}
  const stroke = Math.max(box.w, box.d) / 400
  const tone = (id, base) => (id === selected ? 'var(--accent, #2bb3a8)' : bad.has(id) ? '#d9534f' : base)
  const roomCentre = (o) => {
    const at = placementOf(plan, buildingOf(o))
    return at ? toSite(at, o.x + o.w / 2, o.y + o.d / 2) : null
  }
  const network = s.roads?.network
  const roadsFromSummary = new Map((summary?.roads || []).map((r) => [r.id, r]))
  const grid = []
  for (let x = Math.ceil(box.x / 1000) * 1000; x < box.x + box.w; x += 1000) grid.push(<line key={'x' + x} x1={x} y1={box.y} x2={x} y2={box.y + box.d} />)
  for (let y = Math.ceil(box.y / 1000) * 1000; y < box.y + box.d; y += 1000) grid.push(<line key={'y' + y} x1={box.x} y1={y} x2={box.x + box.w} y2={y} />)
  return (
    <svg className="hf-site" ref={svgRef} viewBox={`${box.x} ${box.y} ${box.w} ${box.d}`} role="img" aria-label="Территория больницы">
      <rect x={box.x} y={box.y} width={box.w} height={box.d} fill="#0c1a22" />
      <g stroke="#173040" strokeWidth={stroke / 2}>{grid}</g>
      {(network?.edges || []).map((e) => {
        const r = roadsFromSummary.get(e.id)
        const pts = r ? r.line.map((p) => [p.x, p.y]) : roadLine(network, e).map(([x, z]) => [x * 100, z * 100])
        const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0] + ' ' + p[1]).join(' ')
        return (
          <g key={'road' + e.id}>
            <path d={d} fill="none" stroke="#3b4650" strokeLinecap="round" strokeWidth={(r?.halfWidthCm || 600) * 2} />
            <path d={d} fill="none" stroke={tone('road:' + e.id, '#cfd8dc')} strokeDasharray={`${stroke * 6} ${stroke * 6}`} strokeWidth={stroke} />
          </g>
        )
      })}
      {(s.parking || []).map((p) => {
        const info = (summary?.parking || []).find((x) => x.id === p.id)
        const lines = []
        const n = info?.perRow || 0
        for (let i = 1; i < n; i++) {
          const t = i / n
          lines.push(p.angle
            ? <line key={i} x1={p.x} y1={p.y + p.d * t} x2={p.x + p.w} y2={p.y + p.d * t} />
            : <line key={i} x1={p.x + p.w * t} y1={p.y} x2={p.x + p.w * t} y2={p.y + p.d} />)
        }
        return (
          <g key={p.id} data-site-id={p.id} transform={shift(p.id)}>
            <rect x={p.x} y={p.y} width={p.w} height={p.d} fill="#26323a" stroke={tone(p.id, '#90a4ae')} strokeWidth={stroke} />
            <g stroke="#90a4ae" strokeWidth={stroke / 2}>{lines}</g>
            <text x={p.x + p.w / 2} y={p.y + p.d / 2} fontSize={stroke * 9} fill="#eceff1" textAnchor="middle">{p.code} · {info ? info.capacity : '…'}</text>
          </g>
        )
      })}
      {buildings(plan).map((b) => {
        const f = footprint(plan, b.id)
        if (!f) return null
        const parts = outline(plan, b.id)
        // Label at the outline's centre of area when it falls inside the building, else on the largest ground
        // room, so it stays inside an L-shaped or diagonal outline.
        const area = parts.reduce((a, r) => a + r.w * r.d, 0) || 1
        const cx = parts.reduce((a, r) => a + (r.x + r.w / 2) * r.w * r.d, 0) / area,
          cy = parts.reduce((a, r) => a + (r.y + r.d / 2) * r.w * r.d, 0) / area
        const hit = parts.find((r) => cx >= r.x && cx <= r.x + r.w && cy >= r.y && cy <= r.y + r.d && r.w * 2.5 >= f.w)
        const big = hit ? { x: cx, y: cy, w: 0, d: 0 } : parts.reduce((m, r) => (r.w * r.d > m.w * m.d ? r : m), parts[0] || f)
        const edge = tone(b.id, '#b0bec5')
        return (
          <g key={b.id} data-site-id={b.id} transform={shift(b.id)}>
            {parts.map((r, i) => <polygon key={'o' + i} points={r.points.map((p) => p.join(',')).join(' ')} fill="none" stroke={edge} strokeWidth={stroke * 4} strokeLinejoin="round" />)}
            {parts.map((r, i) => <polygon key={'f' + i} points={r.points.map((p) => p.join(',')).join(' ')} fill="#e8eef0" stroke="#e8eef0" strokeWidth={stroke / 2} />)}
            <text x={big.x + big.w / 2} y={big.y + big.d / 2} fontSize={stroke * 10} fill="#102027" textAnchor="middle">{b.name}</text>
            <text x={big.x + big.w / 2} y={big.y + big.d / 2 + stroke * 12} fontSize={stroke * 8} fill="#455a64" textAnchor="middle">этажей до {f.top}</text>
          </g>
        )
      })}
      {/* Helipads after buildings: a roof pad sits on top of its building. */}
      {(summary?.helipads || []).map((h) => {
        const pad = (s.helipads || []).find((x) => x.id === h.id)
        if (!pad) return null
        const [ex, ey] = heading(pad.approachDeg)
        const half = h.safetyHalfCm, L = h.approachLengthCm
        const corridor = [[-ey, ex], [ey, -ex]].map(([px, py]) => [h.x + px * half, h.y + py * half])
        const far = corridor.map(([x, y]) => [x + ex * L, y + ey * L])
        const poly = [corridor[0], corridor[1], far[1], far[0]].map((p) => p.join(',')).join(' ')
        const size = pad.sizeCm / 2
        return (
          <g key={h.id} data-site-id={h.id} transform={shift(h.id)}>
            <polygon points={poly} fill="rgba(255,193,7,.08)" stroke="#ffc107" strokeDasharray={`${stroke * 4} ${stroke * 3}`} strokeWidth={stroke} />
            <rect x={h.x - half} y={h.y - half} width={half * 2} height={half * 2} fill="none" stroke="#ffc107" strokeWidth={stroke} />
            <rect x={h.x - size} y={h.y - size} width={size * 2} height={size * 2} fill="#1f2a30" stroke={tone(h.id, '#ffe082')} strokeWidth={stroke * 1.5} />
            <text x={h.x} y={h.y + size * 0.35} fontSize={size} fill="#ffe082" textAnchor="middle">H</text>
          </g>
        )
      })}
      {passages(plan).map(({ id, ends, connection }) => {
        const [a, b] = ends.map(roomCentre)
        if (!a || !b) return null
        const kind = connection?.kind
        return (
          <line key={id} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={tone(id, kind === 'skybridge' ? '#4dd0e1' : kind === 'tunnel' ? '#8d6e63' : '#81c784')}
            strokeWidth={stroke * 3} strokeDasharray={kind ? undefined : `${stroke * 3} ${stroke * 3}`} />
        )
      })}
      {(summary?.dropoffs || []).map((d) => (
        <circle key={d.id} cx={d.x} cy={d.y} r={stroke * 6} fill={tone(d.id, '#ef5350')} />
      ))}
      {(s.gates || []).map((g) => {
        const n = network?.nodes.find((x) => x.id === g.node)
        return n ? <rect key={g.id} x={n.x * 100 - stroke * 6} y={n.z * 100 - stroke * 6} width={stroke * 12} height={stroke * 12} fill={tone(g.id, '#66bb6a')} /> : null
      })}
    </svg>
  )
}

export function SiteInspector({ plan, summary, issues, selected, select, change, openBuilding, api, role, pending, flash }) {
  const s = plan.site || {}
  const list = buildings(plan)
  const [confirm, setConfirm] = useState('')
  const [road, setRoad] = useState({ ax: 0, az: 0, bx: 20, bz: 0, type: 'street_2' })
  const [scenario, setScenario] = useState({ source: '', to: '', mode: 'trolley' })
  const [result, setResult] = useState(null)
  const [parking, setParking] = useState(null)
  const rooms = plan.items.filter((o) => o.kind === 'room')
  const roomOptions = [['', '—'], ...rooms.map((r) => [r.code, `${r.code} · ${r.name} · ${list.find((b) => b.id === buildingOf(r))?.name}, эт. ${r.level ?? 1}`])]
  const nodes = s.roads?.network.nodes || []
  const edges = s.roads?.network.edges || []
  const apply = (next, id) => {
    if (!next) return flash('Изменение недоступно')
    const value = next.plan || next
    if (change(value) !== false && (id || next.id)) select(id || next.id)
  }
  const kindOf = (id) => {
    if (list.some((b) => b.id === id)) return 'building'
    if (id?.startsWith('road:')) return 'road'
    for (const k of ['helipads', 'parking', 'gates', 'dropoffs']) if ((s[k] || []).some((o) => o.id === id)) return k
    if (passages(plan).some((p) => p.id === id)) return 'passage'
    return ''
  }
  const kind = kindOf(selected)
  async function loadParking() {
    try { setParking(await api({ action: 'parking_read', role })) } catch (e) { flash(e.message) }
  }
  useEffect(() => { loadParking() }, [role])
  const siteIssues = issues.filter((e) => e.site)
  const sources = [
    ...(s.helipads || []).map((h) => ['helipad:' + h.code, 'Вертолёт · ' + h.name]),
    ...(s.dropoffs || []).filter((d) => d.kind === 'ambulance').map((d) => ['ambulance:' + d.code, 'Скорая · ' + d.code]),
  ]
  async function runScenario() {
    const [source, code] = scenario.source.split(':')
    try {
      setResult(source
        ? await api({ action: 'site_arrival', role, plan, source, code, to: scenario.to, mode: scenario.mode })
        : await api({ action: 'site_route', role, plan, from: scenario.from, to: scenario.to, mode: scenario.mode }))
    } catch (e) { setResult(null); flash(e.message) }
  }
  const step = useRef(100)
  const [stepCm, setStep] = useState(100)
  step.current = stepCm
  return (
    <div className="hf-extra hf-site-inspector">
      <h2>Территория</h2>
      <small>Расстояния, скорости и зоны безопасности — параметры проекта на вымышленных данных, не нормативы.</small>
      {siteIssues.length > 0 && (
        <section className="hf-issues">
          <h3>Проверка территории · {siteIssues.length}</h3>
          {siteIssues.map((e, i) => (
            <B key={i} className="hf-issue" onClick={() => kindOf(e.id) && select(e.id)}>{e.message}</B>
          ))}
        </section>
      )}
      <h3>Корпуса</h3>
      {list.map((b) => (
        <B key={b.id} aria-pressed={selected === b.id} onClick={() => select(b.id)}>
          {b.name}{placementOf(plan, b.id) ? '' : ' · не размещён'}
        </B>
      ))}
      {kind === 'building' && (() => {
        const at = placementOf(plan, selected)
        const entry = (plan.buildings || []).find((b) => b.id === selected)
        return (
          <fieldset className="hf-fields" disabled={pending}>
            {at ? (
              <>
                <Num title="Восток, м" value={at.x} scale={100} min={-500000} max={500000} change={(x) => apply(moveBuilding(plan, selected, x - at.x, 0), selected)} />
                <Num title="Юг, м" value={at.y} scale={100} min={-500000} max={500000} change={(y) => apply(moveBuilding(plan, selected, 0, y - at.y), selected)} />
                <Pick title="Шаг сдвига" value={stepCm} options={[[100, '1 м'], [500, '5 м'], [1000, '10 м']]} change={(v) => setStep(Number(v))} />
                <div className="hf-row">
                  <B aria-label="Сдвинуть на запад" onClick={() => apply(moveBuilding(plan, selected, -step.current, 0), selected)}>←</B>
                  <B aria-label="Сдвинуть на север" onClick={() => apply(moveBuilding(plan, selected, 0, -step.current), selected)}>↑</B>
                  <B aria-label="Сдвинуть на юг" onClick={() => apply(moveBuilding(plan, selected, 0, step.current), selected)}>↓</B>
                  <B aria-label="Сдвинуть на восток" onClick={() => apply(moveBuilding(plan, selected, step.current, 0), selected)}>→</B>
                  <B onClick={() => apply(rotateBuilding(plan, selected), selected)}>Повернуть на 90°</B>
                </div>
                <B onClick={() => apply(unplaceBuilding(plan, selected), selected)}>Убрать с территории</B>
              </>
            ) : (
              <B className="hf-primary" onClick={() => apply(placeBuilding(plan, selected), selected)}>Разместить на территории</B>
            )}
            <Num title="Несущая способность кровли, т" value={entry?.roofLoadT ?? null} min={0} max={100} change={(t) => apply(setRoofLoad(plan, selected, t), selected)} />
            <B onClick={() => openBuilding(selected)}>Открыть этажи корпуса</B>
            <B disabled={list.length >= 16} onClick={() => apply(duplicateBuilding(plan, selected))}>Дублировать корпус</B>
            <B onClick={() => apply(addHelipad(plan, 'roof', selected))}>Площадка на кровле</B>
            {selected !== mainBuilding && (confirm === selected ? (
              <B className="hf-danger" onClick={() => { setConfirm(''); if (change(removeBuildingAll(plan, selected)) !== false) select('') }}>
                Подтвердить удаление корпуса и всех этажей
              </B>
            ) : (
              <B onClick={() => setConfirm(selected)}>Удалить корпус со всем содержимым</B>
            ))}
          </fieldset>
        )
      })()}

      <h3>Переходы между корпусами</h3>
      {passages(plan).map((p) => (
        <B key={p.id} aria-pressed={selected === p.id} onClick={() => select(p.id)}>
          {p.id} · {p.ends.map((o) => o.code).join(' ↔ ')} · {connectionKinds[p.connection?.kind] || 'без типа'}
        </B>
      ))}
      <small>Код перехода задаётся в инспекторе помещения на этаже корпуса.</small>
      {kind === 'passage' && (() => {
        const c = (s.connections || []).find((x) => x.id === selected)
        const length = summary?.connections?.find((x) => x.id === selected)?.lengthCm
        return (
          <fieldset className="hf-fields" disabled={pending}>
            <Pick title="Тип" value={c?.kind || ''} options={[['', 'Логическая связь'], ...Object.entries(connectionKinds)]}
              change={(k) => apply(k ? setConnection(plan, selected, k) : removeSiteItem(plan, 'connections', selected), selected)} />
            {c && <Num title="Ширина, м" value={c.widthCm} scale={100} min={90} max={2000} change={(w) => apply(updateSiteItem(plan, 'connections', selected, { widthCm: w }), selected)} />}
            {length != null && <small>Длина {m(length)} м</small>}
          </fieldset>
        )
      })()}

      <h3>Вертолётные площадки</h3>
      {(s.helipads || []).map((h) => <B key={h.id} aria-pressed={selected === h.id} onClick={() => select(h.id)}>{h.code} · {h.placement === 'roof' ? 'кровля' : 'земля'}</B>)}
      <B disabled={pending} onClick={() => apply(addHelipad(plan, 'ground'))}>Наземная площадка</B>
      {kind === 'helipads' && (() => {
        const h = s.helipads.find((x) => x.id === selected)
        const set = (patch) => apply(updateSiteItem(plan, 'helipads', selected, patch), selected)
        return (
          <fieldset className="hf-fields" disabled={pending}>
            <Text title="Название" value={h.name} change={(name) => set({ name })} />
            <Text title="Код" value={h.code} change={(code) => set({ code })} />
            <Num title={h.placement === 'roof' ? 'X на кровле, м' : 'Восток, м'} value={h.x} scale={100} min={-500000} max={500000} change={(x) => set({ x })} />
            <Num title={h.placement === 'roof' ? 'Y на кровле, м' : 'Юг, м'} value={h.y} scale={100} min={-500000} max={500000} change={(y) => set({ y })} />
            <Num title="Размер площадки, м" value={h.sizeCm} scale={100} min={600} max={5000} change={(sizeCm) => set({ sizeCm })} />
            <Num title="Класс нагрузки, т" value={h.loadT} min={1} max={40} change={(loadT) => set({ loadT })} />
            <Pick title="Курс захода" value={h.approachDeg} options={Array.from({ length: 24 }, (_, i) => [i * 15, i * 15 + '°'])} change={(v) => set({ approachDeg: Number(v) })} />
            <Pick title={h.placement === 'roof' ? 'Лифт на кровле' : 'Помещение приёма'} value={h.room} options={roomOptions} change={(room) => set({ room })} />
            <B onClick={() => { apply(removeSiteItem(plan, 'helipads', selected)); select('') }}>Удалить площадку</B>
          </fieldset>
        )
      })()}

      <h3>Дороги и въезды</h3>
      {edges.map((e) => <B key={e.id} aria-pressed={selected === 'road:' + e.id} onClick={() => select('road:' + e.id)}>Дорога {e.id} · {e.type}</B>)}
      <fieldset className="hf-fields" disabled={pending}>
        <div className="hf-row">
          <Num title="От, восток м" value={road.ax * 100} scale={100} min={-500000} max={500000} change={(v) => setRoad({ ...road, ax: v / 100 })} />
          <Num title="От, юг м" value={road.az * 100} scale={100} min={-500000} max={500000} change={(v) => setRoad({ ...road, az: v / 100 })} />
        </div>
        <div className="hf-row">
          <Num title="До, восток м" value={road.bx * 100} scale={100} min={-500000} max={500000} change={(v) => setRoad({ ...road, bx: v / 100 })} />
          <Num title="До, юг м" value={road.bz * 100} scale={100} min={-500000} max={500000} change={(v) => setRoad({ ...road, bz: v / 100 })} />
        </div>
        <Pick title="Тип дороги движка" value={road.type} options={roadTypes.map((t) => [t, t])} change={(type) => setRoad({ ...road, type })} />
        <B onClick={() => { const r = addRoad(plan, { x: road.ax, z: road.az }, { x: road.bx, z: road.bz }, road.type); apply(r, r && 'road:' + r.id) }}>Добавить дорогу</B>
      </fieldset>
      {kind === 'road' && (() => {
        const id = Number(selected.slice(5))
        const e = edges.find((x) => x.id === id)
        if (!e) return null
        const info = summary?.roads?.find((r) => r.id === id)
        return (
          <fieldset className="hf-fields" disabled={pending}>
            <Pick title="Тип" value={e.type} options={[...new Set([e.type, ...roadTypes])].map((t) => [t, t])} change={(type) => apply(updateRoad(plan, id, { type }), selected)} />
            <Num title="Изгиб, м" value={0} scale={100} min={-5000} max={5000} change={(bow) => apply(bendRoad(plan, id, bow / 100), selected)} />
            <B onClick={() => apply(updateRoad(plan, id, { reversed: e.reversed ? undefined : true }), selected)}>Развернуть одностороннее движение</B>
            {info && <small>Длина {m(info.lengthCm)} м · {info.forward && info.backward ? 'двустороннее' : info.forward || info.backward ? 'одностороннее' : 'без проезда'}</small>}
            <B onClick={() => apply(addGate(plan, e.a))}>Въезд с улицы в узле {e.a}</B>
            <B onClick={() => apply(addGate(plan, e.b))}>Въезд с улицы в узле {e.b}</B>
            <B onClick={() => apply(addDropoff(plan, id, rooms.find((r) => (r.level ?? 1) === 1)?.code || ''))}>Высадка скорой на этой дороге</B>
            <B onClick={() => apply(addDropoff(plan, id, rooms.find((r) => (r.level ?? 1) === 1)?.code || '', 'visitor'))}>Высадка посетителей</B>
            <B onClick={() => { apply(removeRoad(plan, id)); select('') }}>Удалить дорогу</B>
          </fieldset>
        )
      })()}
      {(s.gates || []).map((g) => <B key={g.id} aria-pressed={selected === g.id} onClick={() => select(g.id)}>{g.name} · узел {g.node}</B>)}
      {kind === 'gates' && (() => {
        const g = s.gates.find((x) => x.id === selected)
        return (
          <fieldset className="hf-fields" disabled={pending}>
            <Text title="Название" value={g.name} change={(name) => apply(updateSiteItem(plan, 'gates', selected, { name }), selected)} />
            <B onClick={() => { apply(removeSiteItem(plan, 'gates', selected)); select('') }}>Удалить въезд</B>
          </fieldset>
        )
      })()}
      {(s.dropoffs || []).map((d) => <B key={d.id} aria-pressed={selected === d.id} onClick={() => select(d.id)}>{d.code} · {d.kind === 'ambulance' ? 'скорая' : 'посетители'}</B>)}
      {kind === 'dropoffs' && (() => {
        const d = s.dropoffs.find((x) => x.id === selected)
        const set = (patch) => apply(updateSiteItem(plan, 'dropoffs', selected, patch), selected)
        const info = summary?.dropoffs?.find((x) => x.id === selected)
        return (
          <fieldset className="hf-fields" disabled={pending}>
            <Num title="Положение на дороге, %" value={d.at} scale={10} min={0} max={1000} change={(at) => set({ at })} />
            <Pick title="Сторона" value={d.side} options={[[1, 'Справа по ходу'], [-1, 'Слева по ходу']]} change={(v) => set({ side: Number(v) })} />
            <Pick title="Навес" value={d.canopy ? 1 : 0} options={[[1, 'Есть'], [0, 'Нет']]} change={(v) => set({ canopy: v === '1' })} />
            <Pick title="Помещение приёма" value={d.room} options={roomOptions} change={(room) => set({ room })} />
            {info && <small>До входа {m(info.walkCm)} м · от ворот {info.driveInS} с · к воротам {info.driveOutS} с</small>}
            <B onClick={() => { apply(removeSiteItem(plan, 'dropoffs', selected)); select('') }}>Удалить высадку</B>
          </fieldset>
        )
      })()}

      <h3>Парковки</h3>
      {(s.parking || []).map((p) => <B key={p.id} aria-pressed={selected === p.id} onClick={() => select(p.id)}>{p.code} · {parkingKinds[p.kind]} · {p.spaces} мест</B>)}
      <div className="hf-row">
        {Object.entries(parkingKinds).map(([k, label]) => <B key={k} disabled={pending} onClick={() => apply(addParking(plan, k))}>+ {label}</B>)}
      </div>
      {kind === 'parking' && (() => {
        const p = s.parking.find((x) => x.id === selected)
        const set = (patch) => apply(updateSiteItem(plan, 'parking', selected, patch), selected)
        const info = summary?.parking?.find((x) => x.id === selected)
        return (
          <fieldset className="hf-fields" disabled={pending}>
            <Text title="Название" value={p.name} change={(name) => set({ name })} />
            <Pick title="Назначение" value={p.kind} options={Object.entries(parkingKinds)} change={(kind) => set({ kind })} />
            <Num title="Восток, м" value={p.x} scale={100} min={-500000} max={500000} change={(x) => set({ x })} />
            <Num title="Юг, м" value={p.y} scale={100} min={-500000} max={500000} change={(y) => set({ y })} />
            <Num title="Ширина, м" value={p.w} scale={100} min={200} max={50000} change={(w) => set({ w })} />
            <Num title="Глубина, м" value={p.d} scale={100} min={200} max={50000} change={(d) => set({ d })} />
            <Pick title="Ряды" value={p.angle || 0} options={[[0, 'Вдоль ширины'], [1, 'Вдоль глубины']]} change={(v) => set({ angle: Number(v) })} />
            <Num title="Мест" value={p.spaces} min={0} max={5000} change={(spaces) => set({ spaces })} />
            {p.kind !== 'ambulance' && <Num title="Доступных мест" value={p.accessible || 0} min={0} max={5000} change={(accessible) => set({ accessible })} />}
            <Pick title="Въезд (узел дороги)" value={p.access} options={nodes.map((n) => [n.id, `Узел ${n.id} · ${n.x}, ${n.z} м`])} change={(v) => set({ access: Number(v) })} />
            {info && <small>Вмещает {info.capacity} · рядов {info.rows} по {info.perRow}</small>}
            <B onClick={() => { apply(removeSiteItem(plan, 'parking', selected)); select('') }}>Удалить парковку</B>
          </fieldset>
        )
      })()}

      <h3>Сценарий прибытия и маршрут</h3>
      <fieldset className="hf-fields" disabled={pending}>
        <Pick title="Откуда" value={scenario.source || 'room:' + (scenario.from || '')}
          options={[...sources, ...rooms.map((r) => ['room:' + r.code, 'Помещение ' + r.code])]}
          change={(v) => setScenario(v.startsWith('room:') ? { ...scenario, source: '', from: v.slice(5) } : { ...scenario, source: v })} />
        <Pick title="Куда" value={scenario.to} options={roomOptions} change={(to) => setScenario({ ...scenario, to })} />
        <Pick title="Способ" value={scenario.mode} options={[['trolley', 'Каталка'], ['walk', 'Пешком']]} change={(mode) => setScenario({ ...scenario, mode })} />
        <B disabled={!scenario.to} onClick={runScenario}>Рассчитать</B>
      </fieldset>
      {result && (
        <ol className="hf-timeline">
          {(result.steps || []).map((st, i) => (
            <li key={i}>
              {st.step ? { landing: 'Посадка', drive: 'Подъезд от ворот', handover: 'Передача пациента', transfer: 'Перевозка до входа', route: 'Маршрут в корпусе' }[st.step] : `${st.from} → ${st.to} · ${connectionKinds[st.kind] || st.kind}`} · {st.seconds} с
            </li>
          ))}
          <li><strong>{result.reachable === false ? 'Нет маршрута' : 'Итого ' + result.seconds + ' с'}</strong></li>
        </ol>
      )}

      <h3>Занятость парковок</h3>
      {parking ? (parking.lots.map((l) => (
        <ParkingRow key={l.id} lot={l} disabled={pending || role === 'observer'} set={async (parked) => {
          try { setParking(await api({ action: 'parking_set', role, id: l.id, parked, parkingRevision: parking.parkingRevision, commandId: uid() })) }
          catch (e) { flash(e.message); loadParking() }
        }} />
      ))) : <small>Сохраните план, чтобы вести занятость.</small>}
      <B onClick={loadParking}>Обновить занятость</B>

      <details>
        <summary>Параметры проекта</summary>
        <fieldset className="hf-fields" disabled={pending}>
          {[
            [['walkCmS'], 'Пешком, см/с', 30, 400], [['trolleyCmS'], 'Каталка, см/с', 20, 400], [['liftWaitS'], 'Ожидание лифта, с', 0, 1800],
            [['liftSPerLevel'], 'Лифт на этаж, с', 1, 600], [['levelHeightCm'], 'Высота этажа, см', 200, 1000], [['dropoffMaxCm'], 'Высадка до входа не дальше, см', 100, 20000],
            [['vehicle', 'lengthCm'], 'Машина: длина, см', 200, 2000], [['vehicle', 'widthCm'], 'Машина: ширина, см', 100, 400],
            [['vehicle', 'turnRadiusCm'], 'Машина: радиус поворота, см', 100, 3000], [['vehicle', 'speedCmS'], 'Машина: скорость, см/с', 50, 3000],
            [['vehicle', 'handoverS'], 'Передача из скорой, с', 0, 3600], [['helipad', 'safetyMarginCm'], 'Площадка: зона безопасности, см', 0, 5000],
            [['helipad', 'approachLengthCm'], 'Площадка: длина сектора захода, см', 0, 100000], [['helipad', 'approachSlopePct'], 'Площадка: уклон сектора, %', 1, 100],
            [['helipad', 'handoverS'], 'Передача с вертолёта, с', 0, 3600], [['parking', 'stallWcm'], 'Место: ширина, см', 150, 600],
            [['parking', 'stallDcm'], 'Место: длина, см', 300, 1500], [['parking', 'aisleCm'], 'Проезд, см', 300, 1500],
            [['parking', 'accessibleWcm'], 'Доступное место: ширина, см', 150, 800], [['parking', 'minAccessiblePct'], 'Доступных мест не меньше, %', 0, 100],
          ].map(([path, title, min, max]) => {
            let v = s.profiles
            for (const k of path) v = v?.[k]
            return <Num key={path.join('.')} title={title} value={v ?? null} min={min} max={max} change={(x) => apply(setProfile(plan, path, x))} />
          })}
        </fieldset>
      </details>
      <small>Нативный проект всей территории: python3 tools/site_scene.py с путём проекта, после сохранения.</small>
    </div>
  )
}
function ParkingRow({ lot, disabled, set }) {
  const [value, setValue] = useState(lot.parked)
  useEffect(() => setValue(lot.parked), [lot.parked])
  return (
    <label>
      {lot.code} · {lot.parked}/{lot.capacity}
      <div className="hf-row">
        <Input value={value} disabled={disabled} onChange={(e) => setValue(e.target.value)} />
        <B disabled={disabled} onClick={() => { const n = Number(value); if (Number.isInteger(n) && n >= 0) set(n) }}>Задать</B>
      </div>
    </label>
  )
}

// Validation summary for the drawing, refreshed after each edit.
export function useSiteSummary(api, plan, active) {
  const [data, setData] = useState({ issues: [], site: null })
  useEffect(() => {
    if (!active) return
    let live = true
    const t = setTimeout(() => api({ action: 'validate', plan }).then((d) => live && setData({ issues: d.issues, site: d.site })).catch(() => {}), 250)
    return () => { live = false; clearTimeout(t) }
  }, [api, plan, active])
  return data
}

