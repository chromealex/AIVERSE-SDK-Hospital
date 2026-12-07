import {hasPortal,validPortal,openingConflict} from './portalGeometry.js'

export const names = {
  wall: 'Стена',
  room: 'Комната',
  door: 'Дверь',
  window: 'Окно',
  bed: 'Кровать',
  table: 'Тумба',
  chair: 'Кресло',
  desk: 'Пост',
  hub: 'Шлюз',
  wheelchair: 'Коляска',
  iv: 'Капельница',
  cabinet: 'Шкаф',
  plant: 'Растение',
  stand: 'Столик',
  sanitary: 'Санузел',
  entrance: 'Вход',
  scanner: 'КТ',
  mri: 'МРТ',
  xray: 'Рентген',
  couch: 'Кушетка',
  labbench: 'Лаб. стол',
  dispensary: 'Стеллаж',
  treadmill: 'Дорожка',
  galley: 'Мойка',
  utility: 'Техшкаф',
  sofa: 'Диван',
  visitor: 'Кресло крем',
  berry: 'Кресло слива',
  dining: 'Круглый стол',
  coffee: 'Журнальный',
  stool: 'Стул',
  swivel: 'Офисное',
  workdesk: 'Рабочий стол',
  meeting: 'Переговорный',
  cafe: 'Стойка кафе',
  car: 'Автомобиль',

  therapy: 'Брусья',
  reception: 'Регистрация',
}
export const categories = {
  Строительство: ['wall', 'room', 'door', 'window', 'entrance'],
  Мебель: [
    'sofa',
    'visitor',
    'berry',
    'dining',
    'coffee',
    'stool',
    'swivel',
    'workdesk',
    'meeting',
    'cafe',
    'car',
    'bed',
    'table',
    'chair',
    'desk',
    'cabinet',
    'plant',
    'stand',
    'reception',
  ],
  Оборудование: [
    'scanner',
    'mri',
    'xray',
    'couch',
    'labbench',
    'dispensary',
    'treadmill',
    'galley',
    'utility',
    'wheelchair',
    'iv',
    'sanitary',
    'therapy',
  ],
  Устройства: ['hub'],
}
export const sizes = {
  room: [400, 350],
  door: [110, 0],
  window: [180, 0],
  wall: [200, 0],
  bed: [115, 220],
  table: [58, 54],
  chair: [84, 82],
  desk: [508, 182],
  wheelchair: [75, 104],
  hub: [25, 25],
  iv: [48, 48],
  plant: [54, 54],
  stand: [46, 46],
  sanitary: [140, 72],
  entrance: [220, 0],
  scanner: [220, 300],
  mri: [236, 360],
  xray: [290, 150],
  couch: [204, 80],
  labbench: [280, 96],
  dispensary: [232, 52],
  treadmill: [100, 210],
  galley: [280, 96],
  utility: [180, 94],
  sofa: [200, 86],
  visitor: [70, 74],
  berry: [70, 74],
  dining: [108, 108],
  coffee: [114, 62],
  stool: [54, 62],
  swivel: [70, 70],
  workdesk: [154, 78],
  meeting: [312, 126],
  cafe: [352, 98],
  car: [190, 460],

  therapy: [110, 210],
  reception: [508, 224],
  cabinet: [74, 56],
}
export const line = (o) => ['door', 'window', 'wall', 'entrance'].includes(o.kind)
export const solid = (o) => o.kind !== 'room' && !line(o)
export const inside = (r, x, y) => x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.d
export const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.d && b.y < a.y + a.d
// Keep the saved model pivot. The rear cabinets and front trim are asymmetric.
// Outward-rounded local GLB bounds in cm: X [-256,256], Y [-129,101].
export function placementBox(o) {
  if (!o || (o.kind !== 'desk' && o.kind !== 'reception')) return o
  const [dx, dy] = [[0, -14], [14, 0], [0, 14], [-14, 0]][o.angle]
  const [w, d] = o.angle % 2 ? [230, 512] : [512, 230]
  return {
    ...o,
    x: o.x + Math.floor(o.w / 2) - w / 2 + dx,
    y: o.y + Math.floor(o.d / 2) - d / 2 + dy,
    w: w + o.w % 2,
    d: d + o.d % 2,
  }
}
export function boundary(r, p) {
  return (
    sameFloor(r, p) &&
    inside(r, p.x, p.y) &&
    inside(r, p.x + p.w, p.y + p.d) &&
    ((!p.w && (r.x === p.x || r.x + r.w === p.x)) || (!p.d && (r.y === p.y || r.y + r.d === p.y)))
  )
}
// One bounce through a shared doorway. Never propagate through a second room.
export function doorwayLight(items) {
  const rooms = items.filter((o) => o.kind === 'room')
  const windows = items.filter((o) => o.kind === 'window')
  const lit = new Set(rooms.filter((r) => windows.some((o) => boundary(r, o))))
  const result = new Map()
  if (!lit.size) return result
  for (const door of items) {
    if (door.kind !== 'door') continue
    const sides = rooms.filter((r) => boundary(r, door))
    if (sides.length !== 2) continue
    for (const [i, receiver] of sides.entries()) {
      if (!lit.has(sides[1 - i])) continue
      if (!result.has(receiver)) result.set(receiver, [])
      result.get(receiver).push(door)
    }
  }
  return result
}
export const metres = (v) =>
  (v / 100).toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 2 }) + ' м'
export const area = (o) => ((o.w * o.d) / 10000).toLocaleString('ru-RU', { maximumFractionDigits: 4 }) + ' м²'
export const empty = () => ({ schema: 1, seed: 204, items: [] })
// Schema 1 plans without explicit empty levels retain the original implicit floor 1.
export const maxLevel = 31
export const mainBuilding = 'main'
export const buildingOf = o => o.building ?? mainBuilding
export const sameFloor = (a,b) => buildingOf(a) === buildingOf(b) && (a.level ?? 1) === (b.level ?? 1)
export function buildings(plan) {
  return [{id:mainBuilding,name:'Основной корпус'}, ...(plan.buildings || []).filter(b => b.id !== mainBuilding)]
    .map(b => (plan.buildings || []).find(o => o.id === b.id) || b)
}
export const departments = (plan, building) => (plan.departments || []).filter(d => d.building === building)
export function addBuilding(plan) {
  const list = buildings(plan)
  if (list.length >= 16) return null
  let i = 2
  while (list.some(b => b.id === 'B'+i)) i++
  const id = 'B'+i
  return {plan:{...plan,buildings:[...(plan.buildings || []),{id,name:'Корпус '+i}]},id}
}
const validName = name => typeof name === 'string' && !!name.trim() && Array.from(name).reduce((n,c)=>n+(c.codePointAt(0)<128?1:c.codePointAt(0)<2048?2:c.codePointAt(0)<65536?3:4),0)<=96 && !/[\r\n\t\0]/.test(name)
export function renameBuilding(plan,id,name) {
  if (!validName(name) || !buildings(plan).some(b=>b.id===id)) return null
  // Keep site placement and other building fields; only the name changes.
  const current=(plan.buildings || []).find(b=>b.id===id)
  return {...plan,buildings:[...(plan.buildings || []).filter(b=>b.id!==id),{...current,id,name:name.trim()}]}
}
export function removeBuilding(plan,id) {
  if (id === mainBuilding || !buildings(plan).some(b=>b.id===id) || plan.items.some(o=>buildingOf(o)===id) || departments(plan,id).length || (plan.underlays||[]).some(o=>buildingOf(o)===id)) return null
  return {...plan,buildings:(plan.buildings || []).filter(b=>b.id!==id),levels:(plan.levels || []).filter(o=>buildingOf(o)!==id)}
}
export function addDepartment(plan,building) {
  if (!buildings(plan).some(b=>b.id===building) || (plan.departments || []).length >= 128) return null
  let i=1
  while ((plan.departments || []).some(d=>d.id==='D'+i)) i++
  return {...plan,departments:[...(plan.departments || []),{id:'D'+i,building,name:'Отделение '+i}]}
}
export function renameDepartment(plan,id,name) {
  if (!validName(name) || !(plan.departments || []).some(d=>d.id===id)) return null
  return {...plan,departments:plan.departments.map(d=>d.id===id?{...d,name:name.trim()}:d)}
}
export function removeDepartment(plan,id) {
  if (!(plan.departments || []).some(d=>d.id===id) || plan.items.some(o=>o.departmentId===id)) return null
  return {...plan,departments:plan.departments.filter(d=>d.id!==id)}
}
export function floorLevels(plan, building = mainBuilding) {
  return [...new Set([1, ...(plan.levels || []).filter(o=>buildingOf(o)===building).map(o => o.level), ...plan.items.filter(o=>buildingOf(o)===building).map(o => o.level ?? 1), ...(plan.underlays||[]).filter(o=>buildingOf(o)===building).map(o=>o.level)])].sort((a,b) => a-b)
}
export function addFloor(plan, level, building = mainBuilding) {
  if (!buildings(plan).some(b=>b.id===building) || !Number.isInteger(level) || level < 0 || level > maxLevel || floorLevels(plan,building).includes(level)) return null
  return { ...plan, levels: [...(plan.levels || []), {level,...(building===mainBuilding?{}:{building})}] }
}
export function removeFloor(plan, level, building = mainBuilding) {
  if (level === 1 || !floorLevels(plan,building).includes(level) || plan.items.some(o => buildingOf(o)===building && (o.level ?? 1) === level) || (plan.underlays||[]).some(o=>buildingOf(o)===building && o.level===level)) return null
  return { ...plan, levels: (plan.levels || []).filter(o => buildingOf(o)!==building || o.level !== level) }
}
export const floorLabel = level => level === 0 ? 'Нижний' : level === 1 ? 'Основной' : 'Этаж ' + level
export function item(kind, x, y, items, overrides = {}) {
  let i = kind === 'room' ? 204 : 1
  const prefix = kind === 'room' ? 'R' : kind.toUpperCase() + '-'
  while (items.some((o) => o.code === prefix + i || o.id === prefix + i)) i++
  const [w, d] = sizes[kind]
  return {
    id: prefix + i,
    code: prefix + i,
    kind,
    x,
    y,
    w,
    d,
    angle: 0,
    name: kind === 'room' ? 'Палата ' + i : names[kind],
    ...(kind === 'room' ? { use: 'ward' } : {}),
    ...overrides,
  }
}
export function preset(mini) {
  const p = empty()
  const add = (k, x, y, changes) => p.items.push(item(k, x, y, p.items, changes))
  for (let i = 0; i < (mini ? 2 : 1); i++) {
    const x = i * 540
    add('room', x, 0, { w: 540, d: 450 })
    add('window', x + 315, 0)
    add('door', x + 315, 450)
    add('cabinet', x + 15, 16)
    add('iv', x + 90, 135)
    add('bed', x + 150, 26)
    add('table', x + 277, 56)
    add('chair', x + 430, 110, { angle: 1, w: 82, d: 84 })
    if (mini) add('stand', x + 475, 215)
    add('hub', x + 37, 315)
  }
  add('room', 0, 450, {
    code: 'C1',
    id: 'C1',
    name: 'Коридор',
    use: 'hall',
    w: mini ? 1080 : 540,
    d: mini ? 515 : 340,
  })
  add('hub', 45, 495)
  add('wheelchair', mini ? 806 : 355, mini ? 684 : 585)
  if (mini) {
    add('desk', 164, 660)
    add('plant', 90, 754)
    add('plant', 691, 780)
  }
  return p
}
export function position(p, items) {
  const rest = items.filter((o) => o.id !== p.id && sameFloor(o,p)),
    rooms = rest.filter((o) => o.kind === 'room')
  if(hasPortal(p)) {
    if(!validPortal(p,rooms))return 'Проход должен совпадать с двумя исходными гранями'
    if(rest.filter(o=>line(o)&&o.kind!=='wall').some(o=>openingConflict(p,o)))return 'Проёмы пересекаются'
    return ''
  }
  if (p.kind === 'room') {
    if (Math.min(p.w, p.d) < 80) return 'Минимальный размер — 0,8 м'
    if (rooms.some((r) => overlaps(r, p))) return 'Комнаты пересекаются'
  } else if (solid(p)) {
    const box = placementBox(p)
    const containing = rooms.filter((r) => inside(r, box.x, box.y) && inside(r, box.x + box.w, box.y + box.d))
    if (!containing.length) return 'Предмет выходит за стену'
    if (p.kind === 'bed' && (containing.length !== 1 || containing[0].use !== 'ward'))
      return 'Кровать должна стоять в палате'
    if (rest.some((q) => solid(q) && overlaps(placementBox(q), box))) return 'Место занято · переместите предмет'
  } else if (p.kind !== 'wall') {
    if(rest.filter(o=>hasPortal(o)).some(o=>openingConflict(p,o)))return 'Проёмы пересекаются'
    if (rooms.filter((r) => boundary(r, p)).length !== (p.kind === 'door' ? 2 : 1))
      return p.kind === 'door' ? 'Выберите общую стену двух комнат' : 'Нужна внешняя стена'
    if (
      rest.some(
        (o) =>
          line(o) &&
          ((o.y === p.y && o.w && p.w && o.x < p.x + p.w && p.x < o.x + o.w) ||
            (o.x === p.x && o.d && p.d && o.y < p.y + p.d && p.y < o.y + o.d)),
      )
    )
      return 'Проёмы пересекаются'
  }
  return ''
}
export function nearestWall(p, items, x, y) {
  // Imported two-face openings retain the original coordinate relationship.
  if(hasPortal(p))return p
  let distance = 36,
    best
  for (const r of items.filter((o) => o.kind === 'room' && sameFloor(o,p))) {
    for (const vertical of [true, false])
      for (const end of [0, 1]) {
        const edge = vertical ? r.x + r.w * end : r.y + r.d * end
        const gap = Math.abs((vertical ? x : y) - edge)
        const a = vertical ? r.y : r.x,
          b = a + (vertical ? r.d : r.w),
          v = vertical ? y : x,
          L = Math.max(p.w, p.d)
        if (gap < distance && v >= a && v <= b) {
          distance = gap
          const t = Math.max(a, Math.min(b - L, Math.round((v - L / 2) / 5) * 5))
          best = {
            ...p,
            x: vertical ? edge : t,
            y: vertical ? t : edge,
            w: vertical ? 0 : L,
            d: vertical ? L : 0,
            angle: vertical ? 1 : 0,
          }
        }
      }
  }
  return best ?? { ...p, x, y }
}
export function loop(items) {
  const walls = items.filter((o) => o.kind === 'wall' && sameFloor(o,items.at(-1)))
  if (walls.length < 4) return
  const last = walls.at(-1)
  for (const opposite of walls) {
    if (last === opposite || last.w !== opposite.w || last.d !== opposite.d) continue
    if (last.w ? last.x !== opposite.x : last.y !== opposite.y) continue
    const x = Math.min(last.x, opposite.x),
      y = Math.min(last.y, opposite.y)
    const w = last.w || Math.abs(last.x - opposite.x),
      d = last.d || Math.abs(last.y - opposite.y)
    const room = item('room', x, y, items, { w, d, ...(last.level == null ? {} : { level: last.level }), ...(last.building == null ? {} : {building:last.building}) })
    const sides = walls.filter((q) => boundary(room, q) && (q.w === w || q.d === d))
    if (new Set(sides.map((s) => [s.x, s.y, s.w, s.d].join())).size === 4 && !position(room, items))
      return [...items.filter((o) => !sides.includes(o)), room]
  }
}

// The camera sees the south and west faces. Draw the far room's furniture
// before the neighbour that owns their shared wall, even on staggered rows.
export function roomLayers(rooms) {
  const ordered = [...rooms].sort((a, b) => a.y - b.y || b.x - a.x || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
  const seen = new Set()
  const result = []
  function visit(r) {
    // An invalid draft can contain overlapping rooms or cycles.
    if (seen.has(r)) return
    seen.add(r)
    for (const q of ordered) {
      if (!sameFloor(r,q)) continue
      const north = q.y + q.d === r.y && q.x < r.x + r.w && q.x + q.w > r.x
      const east = q.x === r.x + r.w && q.y < r.y + r.d && q.y + q.d > r.y
      if (north || east) visit(q)
    }
    result.push(r)
  }
  ordered.forEach(visit)
  return result
}
