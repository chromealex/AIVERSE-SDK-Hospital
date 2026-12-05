// Campus site model: building placement, duplicate/delete of whole buildings
// and the site lists (connections, helipads, roads, gates, drop-offs, parking).
// Native validation (src/Site.h) is authoritative; these functions only edit the
// plan immutably and compute geometry for drawing. Site units are centimetres,
// x east, y south. Road networks use the engine format in metre cells.
import { buildings, buildingOf, mainBuilding, addBuilding } from './plan.js'

export const connectionKinds = { path: 'Наружный путь', corridor: 'Галерея', skybridge: 'Надземный переход', tunnel: 'Тоннель' }
export const parkingKinds = { staff: 'Персонал', visitor: 'Посетители', ambulance: 'Скорая' }
export const roadTypes = ['street_2', 'one_way_1', 'alley', 'avenue_4', 'street_2_parking', 'footpath']
export const siteLists = ['connections', 'helipads', 'gates', 'dropoffs', 'parking']

const siteOf = (plan) => plan.site || {}
const withSite = (plan, patch) => ({ ...plan, site: { ...siteOf(plan), ...patch } })
const entry = (plan, id) => (plan.buildings || []).find((b) => b.id === id)
function setEntry(plan, id, patch) {
  const known = buildings(plan).find((b) => b.id === id)
  if (!known) return null
  const current = entry(plan, id) || { id, name: known.name }
  return { ...plan, buildings: [...(plan.buildings || []).filter((b) => b.id !== id), { ...current, ...patch }] }
}

// Clockwise about the local origin (quarter turns, or free whole degrees in `deg`), then translate.
export const degreesOf = (placement) => (placement?.deg != null ? placement.deg : 90 * (placement?.angle || 0))
export function toSite(placement, x, y) {
  let [a, b] = [x, y]
  const deg = degreesOf(placement)
  if (deg % 90) {
    const t = (deg * Math.PI) / 180, c = Math.cos(t), s = Math.sin(t)
    ;[a, b] = [Math.round(x * c - y * s), Math.round(x * s + y * c)]
  } else for (let i = 0; i < deg / 90; i++) [a, b] = [-b, a]
  return [a + placement.x, b + placement.y]
}
// Site corners of a local rectangle, in drawing order.
export const corners = (placement, x, y, w, d) =>
  [[x, y], [x + w, y], [x + w, y + d], [x, y + d]].map(([px, py]) => toSite(placement, px, py))
export function localBounds(plan, id) {
  const rooms = plan.items.filter((o) => o.kind === 'room' && buildingOf(o) === id)
  if (!rooms.length) return null
  return {
    x0: Math.min(...rooms.map((r) => r.x)),
    y0: Math.min(...rooms.map((r) => r.y)),
    x1: Math.max(...rooms.map((r) => r.x + r.w)),
    y1: Math.max(...rooms.map((r) => r.y + r.d)),
    top: Math.max(...rooms.map((r) => r.level ?? 1)),
  }
}
export const placementOf = (plan, id) => entry(plan, id)?.site || null
export function footprint(plan, id) {
  const at = placementOf(plan, id),
    b = localBounds(plan, id)
  if (!at || !b) return null
  const pts = corners(at, b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0)
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1])
  const x = Math.min(...xs), y = Math.min(...ys)
  return { x, y, w: Math.max(...xs) - x, d: Math.max(...ys) - y, top: b.top }
}
// The real outline: one site rectangle per room on the building's ground level (lowest level), so an
// L-shaped or diagonal building is drawn as it is, not as its bounding box.
export function outline(plan, id) {
  const at = placementOf(plan, id)
  if (!at) return []
  const rooms = plan.items.filter((o) => o.kind === 'room' && buildingOf(o) === id)
  if (!rooms.length) return []
  const ground = Math.min(...rooms.map((r) => r.level ?? 1))
  return rooms.filter((r) => (r.level ?? 1) === ground).map((r) => {
    const pts = corners(at, r.x, r.y, r.w, r.d)
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1])
    const x = Math.min(...xs), y = Math.min(...ys)
    return { x, y, w: Math.max(...xs) - x, d: Math.max(...ys) - y, points: pts }
  })
}
export const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.d && b.y < a.y + a.d

// Place a building east of everything already on the site, 10 m apart.
export function placeBuilding(plan, id) {
  if (placementOf(plan, id)) return null
  const placed = buildings(plan).map((b) => footprint(plan, b.id)).filter(Boolean)
  const b = localBounds(plan, id) || { x0: 0, y0: 0 }
  const east = placed.length ? Math.max(...placed.map((f) => f.x + f.w)) + 1000 : 0
  return setEntry(plan, id, { site: { x: east - b.x0, y: -b.y0, angle: 0 } })
}
export function moveBuilding(plan, id, dx, dy) {
  const at = placementOf(plan, id)
  if (!at) return null
  const x = at.x + dx,
    y = at.y + dy
  if (Math.abs(x) > 500000 || Math.abs(y) > 500000) return null
  return setEntry(plan, id, { site: { ...at, x, y } })
}
// Rotate about the footprint centre so the building stays in place.
export function rotateBuilding(plan, id) {
  const at = placementOf(plan, id),
    f = footprint(plan, id)
  if (!at) return null
  const angle = ((at.angle || 0) + 1) % 4
  const { deg, ...rest } = at
  if (!f) return setEntry(plan, id, { site: { ...rest, angle } })
  const b = localBounds(plan, id)
  const turned = { x: 0, y: 0, angle }
  const [ax, ay] = toSite(turned, b.x0, b.y0),
    [bx, by] = toSite(turned, b.x1, b.y1)
  const cx = f.x + f.w / 2,
    cy = f.y + f.d / 2
  return setEntry(plan, id, {
    site: { x: Math.round(cx - (ax + bx) / 2), y: Math.round(cy - (ay + by) / 2), angle },
  })
}
export function unplaceBuilding(plan, id) {
  const e = entry(plan, id)
  if (!e?.site) return null
  const { site, ...rest } = e
  return { ...plan, buildings: [...plan.buildings.filter((b) => b.id !== id), rest] }
}
export function setRoofLoad(plan, id, tonnes) {
  if (!Number.isInteger(tonnes) || tonnes < 0 || tonnes > 100) return null
  return setEntry(plan, id, { roofLoadT: tonnes })
}

// Copy a building with its floors, departments, underlays and layout. Every
// copied object receives a new ID and code; inter-building passages are not
// copied, so the copy starts unconnected and validation says so.
export function duplicateBuilding(plan, id) {
  const source = buildings(plan).find((b) => b.id === id)
  if (!source) return null
  const added = addBuilding(plan)
  if (!added) return null
  const target = added.id
  const suffix = '-' + target
  const taken = new Set(plan.items.flatMap((o) => [o.id, o.code]))
  const fresh = (value) => {
    let v = value + suffix,
      i = 2
    while (taken.has(v)) v = value + suffix + '-' + i++
    taken.add(v)
    return v
  }
  if (plan.items.some((o) => buildingOf(o) === id && (o.code + suffix).length > 48)) return null
  const departmentIds = new Map()
  const departments = [...(plan.departments || [])]
  for (const d of plan.departments || []) {
    if (d.building !== id) continue
    let i = 1
    while (departments.some((x) => x.id === 'D' + i)) i++
    departmentIds.set(d.id, 'D' + i)
    departments.push({ ...d, id: 'D' + i, building: target })
  }
  if (departments.length > 128) return null
  const items = plan.items
    .filter((o) => buildingOf(o) === id)
    .map((o) => {
      const { passageId, ...copy } = o
      const next = { ...copy, id: fresh(o.id), code: fresh(o.code), building: target }
      if (o.departmentId) next.departmentId = departmentIds.get(o.departmentId)
      return next
    })
  if (plan.items.length + items.length > 8192) return null
  const levels = (plan.levels || []).filter((l) => buildingOf(l) === id).map((l) => ({ ...l, building: target }))
  const underlays = (plan.underlays || []).filter((u) => buildingOf(u) === id).map((u) => ({ ...u, building: target }))
  const sourceEntry = entry(plan, id)
  const name = (source.name + ' (копия)').slice(0, 90)
  let next = {
    ...added.plan,
    buildings: [
      ...added.plan.buildings.filter((b) => b.id !== target),
      { id: target, name, ...(sourceEntry?.roofLoadT != null ? { roofLoadT: sourceEntry.roofLoadT } : {}) },
    ],
    departments,
    items: [...plan.items, ...items],
    levels: [...(plan.levels || []), ...levels],
    ...(underlays.length ? { underlays: [...(plan.underlays || []), ...underlays] } : {}),
  }
  if (!next.departments.length) delete next.departments
  if (sourceEntry?.site) next = placeBuilding(next, target) || next
  return { plan: next, id: target }
}

// Delete a building and everything bound to it: rooms, objects, floors,
// departments, underlays, roof helipads and connections that used its rooms.
// The caller must refuse when an occupied bed would disappear.
export function removeBuildingAll(plan, id) {
  if (id === mainBuilding || !buildings(plan).some((b) => b.id === id)) return null
  const gone = plan.items.filter((o) => buildingOf(o) === id)
  const passages = new Set(gone.filter((o) => o.passageId).map((o) => o.passageId))
  const s = siteOf(plan)
  let next = {
    ...plan,
    buildings: (plan.buildings || []).filter((b) => b.id !== id),
    items: plan.items
      .filter((o) => buildingOf(o) !== id)
      .map((o) => {
        if (!o.passageId || !passages.has(o.passageId)) return o
        const { passageId, ...rest } = o
        return rest
      }),
    levels: (plan.levels || []).filter((l) => buildingOf(l) !== id),
    departments: (plan.departments || []).filter((d) => d.building !== id),
  }
  if (plan.underlays) next.underlays = plan.underlays.filter((u) => buildingOf(u) !== id)
  if (plan.site)
    next = withSite(next, {
      ...(s.helipads ? { helipads: s.helipads.filter((h) => !(h.placement === 'roof' && h.building === id)) } : {}),
      ...(s.connections ? { connections: s.connections.filter((c) => !passages.has(c.id)) } : {}),
    })
  if (!next.departments.length) delete next.departments
  return next
}

// Site lists: helipads, parking, gates, drop-offs and typed connections.
export function nextId(plan, prefix) {
  const used = new Set([
    ...siteLists.flatMap((k) => (siteOf(plan)[k] || []).map((o) => o.id)),
    ...plan.items.map((o) => o.code),
  ])
  let i = 1
  while (used.has(prefix + i)) i++
  return prefix + i
}
export function addHelipad(plan, placement, building) {
  if ((siteOf(plan).helipads || []).length >= 8) return null
  const id = nextId(plan, 'HP-')
  let pad = { id, code: id, name: 'Вертолётная площадка', placement, x: 0, y: 0, sizeCm: 1500, loadT: 6, approachDeg: 0, room: '' }
  if (placement === 'roof') {
    const b = localBounds(plan, building)
    if (!b) return null
    pad = { ...pad, building, x: Math.round((b.x0 + b.x1) / 2), y: Math.round((b.y0 + b.y1) / 2) }
    const lift = plan.items.find((o) => o.kind === 'room' && buildingOf(o) === building && (o.level ?? 1) === b.top && o.connector === 'lift')
    if (lift) pad.room = lift.code
  } else {
    const placed = buildings(plan).map((x) => footprint(plan, x.id)).filter(Boolean)
    pad.y = placed.length ? Math.max(...placed.map((f) => f.y + f.d)) + 3000 : 3000
    const entrance = plan.items.find((o) => o.kind === 'entrance' && (o.level ?? 1) === 1)
    const room = entrance && plan.items.find((r) => r.kind === 'room' && buildingOf(r) === buildingOf(entrance) && (r.level ?? 1) === 1 &&
      entrance.x >= r.x && entrance.x + entrance.w <= r.x + r.w && entrance.y >= r.y && entrance.y + entrance.d <= r.y + r.d)
    if (room) pad.room = room.code
  }
  return { plan: withSite(plan, { helipads: [...(siteOf(plan).helipads || []), pad] }), id }
}
export function addParking(plan, kind = 'staff') {
  if ((siteOf(plan).parking || []).length >= 64) return null
  const id = nextId(plan, 'P-')
  const node = (siteOf(plan).roads?.network?.nodes || [])[0]
  const lot = { id, code: id, name: parkingKinds[kind], kind, x: node ? node.x * 100 + 800 : 0, y: node ? node.y * 100 + 800 : 0,
    w: 1800, d: 1600, angle: 0, spaces: kind === 'ambulance' ? 1 : 10, accessible: kind === 'ambulance' ? 0 : 1, access: node?.id || 1 }
  if (kind === 'ambulance') Object.assign(lot, { w: 700, d: 1500 })
  return { plan: withSite(plan, { parking: [...(siteOf(plan).parking || []), lot] }), id }
}
export function updateSiteItem(plan, list, id, patch) {
  const items = siteOf(plan)[list] || []
  if (!items.some((o) => o.id === id)) return null
  return withSite(plan, { [list]: items.map((o) => (o.id === id ? { ...o, ...patch } : o)) })
}
export function removeSiteItem(plan, list, id) {
  const items = siteOf(plan)[list] || []
  if (!items.some((o) => o.id === id)) return null
  return withSite(plan, { [list]: items.filter((o) => o.id !== id) })
}
// Mark a passage between two buildings with a physical kind.
export function setConnection(plan, passageId, kind) {
  if (!connectionKinds[kind]) return null
  const ends = plan.items.filter((o) => o.passageId === passageId)
  if (ends.length !== 2) return null
  const list = siteOf(plan).connections || []
  const found = list.find((c) => c.id === passageId)
  return withSite(plan, {
    connections: found ? list.map((c) => (c.id === passageId ? { ...c, kind } : c)) : [...list, { id: passageId, kind, widthCm: 300 }],
  })
}
export function passages(plan) {
  const map = new Map()
  for (const o of plan.items) if (o.passageId) map.set(o.passageId, [...(map.get(o.passageId) || []), o])
  return [...map].map(([id, ends]) => ({ id, ends, connection: (siteOf(plan).connections || []).find((c) => c.id === id) }))
}

// Roads: engine roadNetwork in metre cells. A new straight edge reuses any
// node within 3 m of either end, so roads join at one node.
export function addRoad(plan, a, b, type = 'street_2') {
  const roads = siteOf(plan).roads || { network: { nodes: [], edges: [] } }
  const nodes = [...roads.network.nodes],
    edges = [...roads.network.edges]
  if (edges.length >= 512) return null
  const nodeAt = (p) => {
    const near = nodes.find((n) => Math.hypot(n.x - p.x, n.z - p.z) <= 3)
    if (near) return near.id
    const id = Math.max(0, ...nodes.map((n) => n.id)) + 1
    nodes.push({ id, x: p.x, z: p.z })
    return id
  }
  const na = nodeAt(a),
    nb = nodeAt(b)
  if (na === nb) return null
  const id = Math.max(0, ...edges.map((e) => e.id)) + 1
  edges.push({ id, a: na, b: nb, type })
  return { plan: withSite(plan, { roads: { ...roads, network: { ...roads.network, nodes, edges } } }), id }
}
export function updateRoad(plan, id, patch) {
  const roads = siteOf(plan).roads
  if (!roads?.network.edges.some((e) => e.id === id)) return null
  const edges = roads.network.edges.map((e) => {
    if (e.id !== id) return e
    const next = { ...e, ...patch }
    for (const k of Object.keys(patch)) if (patch[k] === undefined) delete next[k]
    return next
  })
  return withSite(plan, { roads: { ...roads, network: { ...roads.network, edges } } })
}
// Bend a straight edge: symmetric control points offset sideways by `bow` metres.
export function bendRoad(plan, id, bow) {
  const roads = siteOf(plan).roads,
    e = roads?.network.edges.find((x) => x.id === id)
  if (!e) return null
  if (!bow) return updateRoad(plan, id, { c1: undefined, c2: undefined })
  const node = (n) => roads.network.nodes.find((x) => x.id === n)
  const A = node(e.a),
    B = node(e.b)
  const dx = B.x - A.x,
    dz = B.z - A.z,
    len = Math.hypot(dx, dz) || 1
  const ox = (-dz / len) * bow,
    oz = (dx / len) * bow
  const r = (v) => Math.round(v * 100) / 100
  return updateRoad(plan, id, {
    c1: [r(A.x + dx / 3 + ox), r(A.z + dz / 3 + oz), 0],
    c2: [r(A.x + (2 * dx) / 3 + ox), r(A.z + (2 * dz) / 3 + oz), 0],
  })
}
// Remove an edge, its orphaned nodes, and gates, drop-offs and parking access on them.
export function removeRoad(plan, id) {
  const roads = siteOf(plan).roads
  if (!roads?.network.edges.some((e) => e.id === id)) return null
  const edges = roads.network.edges.filter((e) => e.id !== id)
  const used = new Set(edges.flatMap((e) => [e.a, e.b]))
  const nodes = roads.network.nodes.filter((n) => used.has(n.id))
  const s = siteOf(plan)
  return withSite(plan, {
    roads: { ...roads, network: { ...roads.network, nodes, edges } },
    gates: (s.gates || []).filter((g) => used.has(g.node)),
    dropoffs: (s.dropoffs || []).filter((d) => d.edge !== id),
  })
}
export function addGate(plan, node) {
  const s = siteOf(plan)
  if (!(s.roads?.network.nodes || []).some((n) => n.id === node) || (s.gates || []).some((g) => g.node === node)) return null
  const id = nextId(plan, 'GATE-')
  return { plan: withSite(plan, { gates: [...(s.gates || []), { id, name: 'Въезд', node }] }), id }
}
export function addDropoff(plan, edge, room, kind = 'ambulance') {
  const s = siteOf(plan)
  if (!(s.roads?.network.edges || []).some((e) => e.id === edge)) return null
  const id = nextId(plan, kind === 'ambulance' ? 'AMB-' : 'DROP-')
  const d = { id, code: id, kind, edge, at: 500, side: 1, canopy: kind === 'ambulance', room }
  return { plan: withSite(plan, { dropoffs: [...(s.dropoffs || []), d] }), id }
}
export function setProfile(plan, path, value) {
  const profiles = structuredClone(siteOf(plan).profiles || {})
  let at = profiles
  for (const k of path.slice(0, -1)) at = at[k] ??= {}
  if (value === undefined) delete at[path.at(-1)]
  else at[path.at(-1)] = value
  return withSite(plan, { profiles })
}

// Cubic Bezier sample of an engine edge in metres, for drawing only.
export function roadLine(network, edge, steps = 16) {
  const node = (n) => network.nodes.find((x) => x.id === n)
  const A = node(edge.a),
    B = node(edge.b)
  if (!A || !B) return []
  if (!edge.c1 || !edge.c2) return [[A.x, A.z], [B.x, B.z]]
  const pts = []
  for (let i = 0; i <= steps; i++) {
    const t = i / steps,
      u = 1 - t
    const f = (a, b, c, d) => u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d
    pts.push([f(A.x, edge.c1[0], edge.c2[0], B.x), f(A.z, edge.c1[1], edge.c2[1], B.z)])
  }
  return pts
}
// Unit approach direction (east, south) for a heading clockwise from north.
export const heading = (deg) => [Math.round(Math.sin((deg * Math.PI) / 180) * 1e4) / 1e4, Math.round(-Math.cos((deg * Math.PI) / 180) * 1e4) / 1e4]
export function siteBounds(plan, summary) {
  const pts = []
  for (const b of buildings(plan)) {
    const f = footprint(plan, b.id)
    if (f) pts.push([f.x, f.y], [f.x + f.w, f.y + f.d])
  }
  const s = siteOf(plan)
  for (const n of s.roads?.network.nodes || []) pts.push([n.x * 100, n.z * 100])
  for (const p of s.parking || []) pts.push([p.x, p.y], [p.x + p.w, p.y + p.d])
  for (const h of summary?.helipads || []) pts.push([h.x - h.safetyHalfCm, h.y - h.safetyHalfCm], [h.x + h.safetyHalfCm, h.y + h.safetyHalfCm])
  if (!pts.length) return { x: -2000, y: -2000, w: 4000, d: 4000 }
  const xs = pts.map((p) => p[0]),
    ys = pts.map((p) => p[1])
  const x = Math.min(...xs) - 1500,
    y = Math.min(...ys) - 1500
  return { x, y, w: Math.max(...xs) + 1500 - x, d: Math.max(...ys) + 1500 - y }
}

// Move a dragged site element by a whole-centimetre offset (snapped to 50 cm).
export function dropSiteItem(plan, id, dx, dy) {
  const snap = (v) => Math.round(v / 50) * 50
  dx = snap(dx); dy = snap(dy)
  if (!dx && !dy) return null
  if (buildings(plan).some((b) => b.id === id)) return moveBuilding(plan, id, dx, dy)
  for (const list of ['helipads', 'parking']) {
    const o = (plan.site?.[list] || []).find((x) => x.id === id)
    if (!o) continue
    if (list === 'helipads' && o.placement === 'roof') {
      // Roof pads move in the building's local frame: undo the building's rotation.
      const t = (-degreesOf(placementOf(plan, o.building)) * Math.PI) / 180
      const a = Math.round(dx * Math.cos(t) - dy * Math.sin(t)), b = Math.round(dx * Math.sin(t) + dy * Math.cos(t))
      return updateSiteItem(plan, list, id, { x: o.x + a, y: o.y + b })
    }
    return updateSiteItem(plan, list, id, { x: o.x + dx, y: o.y + dy })
  }
  return null
}
