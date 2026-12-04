// Teaching layouts in centimetres. Sources and adaptations are listed in docs/.
import { empty, item, position } from './plan.js'

function layout() {
  const plan = empty(),
    rooms = new Map()
  let level = 1
  function add(kind, x, y, props = {}) {
    const q = item(kind, x, y, plan.items, { level, ...props })
    plan.items.push(q)
    return q
  }
  function room(code, name, x, y, w, d, use = 'other', props = {}) {
    const r = add('room', x, y, { id: code, code, name, w, d, use, ...props })
    rooms.set(code, r)
    return r
  }
  function put(code, kind, x, y, angle = 0) {
    const r = rooms.get(code)
    const q = add(kind, r.x + x, r.y + y, { angle })
    if (angle % 2) [q.w, q.d] = [q.d, q.w]
    return q
  }
  function join(code, other, offset) {
    const a = rooms.get(code),
      b = rooms.get(other)
    const vertical = a.x + a.w === b.x || b.x + b.w === a.x
    const [k, length] = vertical ? ['y', 'd'] : ['x', 'w']
    const start = Math.max(a[k], b[k]),
      end = Math.min(a[k] + a[length], b[k] + b[length])
    const t = start + (offset ?? Math.round((end - start - 110) / 2))
    if (t < start || t + 110 > end || a.level !== b.level) throw Error(code + ' / ' + other)
    add('door', vertical ? Math.max(a.x, b.x) : t, vertical ? t : Math.max(a.y, b.y), {
      w: vertical ? 0 : 110,
      d: vertical ? 110 : 0,
    })
  }
  function finish() {
    for (const r of rooms.values()) {
      level = r.level
      const hub = add('hub', r.x + 18, r.y + 18)
      for (let y = 18; y < r.d - 32; y += 45) {
        hub.y = r.y + y
        if (!position(hub, plan.items)) break
      }
    }
    return plan
  }
  return {
    room,
    put,
    join,
    add,
    finish,
    lower: () => {
      level = 0
    },
  }
}

export function ocean() {
  const { room, put, join, add, finish } = layout()
  room('N', 'Северная галерея', 0, 520, 3240, 250, 'hall')
  room('S', 'Южная галерея', 0, 1590, 3240, 250, 'hall')
  room('POST', 'Пост', 1080, 770, 1080, 820, 'other', { label: 'Пост' })
  join('POST', 'N', 120)
  join('POST', 'S', 850)
  put('POST', 'desk', 286, 55, 2)
  put('POST', 'desk', 286, 580)
  for (let i = 0; i < 4; i++) put('POST', 'cabinet', 385 + i * 78, 375)
  put('POST', 'wheelchair', 925, 290)
  for (let row = 0; row < 2; row++)
    for (let pair = 0; pair < 3; pair++) {
      const x = 1080 * pair,
        y = row ? 1840 : 0
      for (let j = 0; j < 2; j++) {
        const index = row * 6 + pair * 2 + j,
          n = 301 + index,
          code = 'B' + n,
          wx = x + 630 * j
        const right = pair === 2 || (pair === 1 && j === 1)
        room(code, 'Палата ' + n, wx, y, 450, 520, 'ward', { label: String(n), sideBed: true })
        join(code, row ? 'S' : 'N', j ? 285 : 60)
        add('window', wx + 130, row ? y + 520 : y, { angle: row ? 2 : 0 })
        put(code, 'bed', right ? 210 : 20, 204, right ? 1 : 3)
        put(code, 'table', right ? 370 : 20, row ? 345 : 117)
        put(code, 'iv', right ? 290 : 104, row ? 343 : 120)
        put(code, 'chair', right ? 30 : 330, row ? 380 : 40, row ? 2 : 0)
        const bath = 'WC' + n,
          half = pair === 2 ? 1 - j : j
        room(bath, 'Санузел ' + n, x + 450, y + 260 * half, 180, 260)
        join(code, bath, 74)
        put(bath, 'sanitary', 20, half ? 174 : 12, half ? 2 : 0)
      }
    }
  for (const side of [0, 1])
    for (let i = 0; i < (side ? 2 : 3); i++)
      for (let row = 0; row < 2; row++) {
        const code = 'STAFF' + side + i + row,
          w = side ? 540 : 360
        room(code, 'Служебная ' + code.slice(5), side * 2160 + i * w, 770 + row * 410, w, 410)
        join(code, row ? 'S' : 'N')
        put(code, 'cabinet', 40, 145)
        put(code, 'table', 135, 180)
        put(code, 'chair', 220, 170)
      }
  return finish()
}

// Both levels follow the published visitor diagram, with the two oblique wings unfolded.
export function valley() {
  const { room, put, join, add, finish, lower } = layout()
  const hall = (code, x, y, w, d) => room(code, 'Коридор ' + code, x, y, w, d, 'hall')
  const unit = (code, name, x, y, w, d, parent, label, extra = {}) => {
    room(code, name, x, y, w, d, 'other', { ...(label ? { label } : {}), ...extra })
    join(code, parent)
  }
  const office = (code) => {
    put(code, 'cabinet', 50, 42)
    put(code, 'workdesk', 148, 55)
    put(code, 'swivel', 190, 155, 2)
  }
  hall('WEST', 0, 520, 1760, 260)
  hall('EAST', 2440, 520, 1760, 260)
  room('NURSE', 'Пост медсестёр', 1760, 520, 680, 780, 'other', { label: 'Пост' })
  join('WEST', 'NURSE')
  join('EAST', 'NURSE')
  put('NURSE', 'desk', 84, 308)
  put('NURSE', 'wheelchair', 45, 100)
  put('NURSE', 'cabinet', 510, 65)
  let number = 101
  for (const east of [false, true])
    for (const south of [false, true]) {
      const beds = east ? (south ? [2, 2, 2, 1] : [0, 2, 2, 2]) : south ? [2, 1, 1, 1] : [2, 2, 2, 1]
      for (let i = 0; i < 4; i++) {
        const x = (east ? 2440 : 0) + 440 * i,
          y = south ? 780 : 0
        const code = beds[i] ? 'V' + number++ : 'ENDO'
        room(
          code,
          beds[i] ? 'Палата ' + code.slice(1) : 'Эндоскопия',
          x,
          y,
          440,
          520,
          beds[i] ? 'ward' : 'other',
          { label: beds[i] ? code.slice(1) : 'Эндо', sideBed: true },
        )
        join(code, east ? 'EAST' : 'WEST', 166)
        if (!south || x + 440 <= 1120 || x >= 3260)
          add('window', x + 130, y + (south ? 520 : 0), { angle: south ? 2 : 0 })
        for (let j = 0; j < beds[i]; j++) {
          put(code, 'bed', 36 + j * 236, south ? 255 : 35, south ? 2 : 0)
          put(code, 'table', j ? 212 : 152, south ? 407 : 40)
        }
        if (!beds[i]) put(code, 'couch', 50, 55)
        if (beds[i] === 1) put(code, 'visitor', 310, 232)
        put(code, 'sanitary', 12, south ? 18 : 430, south ? 0 : 2)
        put(code, 'iv', 190, 199)
      }
    }
  hall('CROSS', 1760, 1300, 1500, 240)
  join('CROSS', 'NURSE')
  hall('LEFT', 1760, 1540, 260, 3420)
  hall('RIGHT', 3000, 1540, 260, 3420)
  join('CROSS', 'LEFT')
  join('CROSS', 'RIGHT')
  hall('MID', 2020, 2800, 980, 250)
  join('MID', 'LEFT')
  join('MID', 'RIGHT')
  unit('CT', 'Компьютерная томография', 2020, 1540, 980, 780, 'LEFT', 'КТ')
  unit('LIFT', 'Лифт', 2020, 2320, 330, 480, 'LEFT', 'Лифт', { connector: 'lift' })
  unit('ADMIN', 'Кабинет', 2350, 2320, 650, 480, 'RIGHT')
  office('ADMIN')
  unit('LAB', 'Лаборатория', 2020, 3050, 980, 1010, 'RIGHT', 'Лаборатория')
  unit('CLINIC', 'Амбулатория', 2020, 4060, 980, 900, 'RIGHT', 'Клиника')
  for (const id of ['CT', 'CLINIC']) {
    office(id)
    put(id, 'cabinet', 818, 100)
  }
  put('CLINIC', 'couch', 420, 300)
  put('CLINIC', 'visitor', 120, 340, 2)
  for (const [x, y] of [
    [60, 50],
    [420, 50],
    [310, 500],
  ]) {
    put('LAB', 'labbench', x, y)
    put('LAB', 'swivel', x + 110, y + 126, 2)
  }
  put('LAB', 'dispensary', 655, 860, 2)
  put('CT', 'scanner', 405, 218)
  unit('OFFICE', 'Кабинет', 1120, 1300, 640, 420, 'LEFT')
  office('OFFICE')
  hall('ER', 0, 2190, 1760, 280)
  join('ER', 'LEFT')
  add('entrance', 0, 2230, { w: 0, d: 200, name: 'Вход ER', angle: 1 })
  for (let i = 0; i < 4; i++)
    for (let j = 0; j < 2; j++) {
      const c = 'ER' + i + j
      room(c, 'Осмотр ' + (i + 1 + j * 4), 440 * i, j ? 2470 : 1720, 440, 470, 'ward', { sideBed: true })
      join(c, 'ER', 245)
      put(c, 'bed', 37, j ? 196 : 37, j ? 2 : 0)
      put(c, 'iv', 185, 161)
      put(c, 'table', 260, j ? 345 : 42)
      put(c, 'berry', 315, 186)
    }
  hall('IMAGING', 0, 2940, 1760, 220)
  join('IMAGING', 'LEFT')
  hall('MRI-WALK', -780, 2940, 780, 220)
  join('MRI-WALK', 'IMAGING')
  unit('MRI', 'МРТ', -780, 2280, 530, 660, 'MRI-WALK', 'МРТ')
  put('MRI', 'mri', 146, 120)
  unit('RAD', 'Лучевая диагностика', 0, 3160, 920, 590, 'IMAGING', 'Диагностика')
  unit('XR', 'Рентген', 920, 3160, 840, 590, 'IMAGING', 'Рентген')
  hall('REHAB', 0, 3750, 1760, 240)
  join('REHAB', 'LEFT')
  unit('PT', 'Реабилитация', 0, 3990, 1010, 970, 'REHAB', 'Реабилитация')
  unit('OT', 'Эрготерапия', 1010, 3990, 750, 970, 'REHAB', 'Терапия')
  unit('RX', 'Аптека', -740, 3750, 740, 1210, 'REHAB', 'Аптека')
  for (const id of ['RAD', 'XR', 'PT', 'OT', 'RX']) office(id)
  put('XR', 'xray', 390, 220)
  put('RAD', 'couch', 523, 185)
  put('PT', 'treadmill', 770, 165)
  put('PT', 'couch', 380, 715)
  put('OT', 'workdesk', 360, 300)
  put('OT', 'visitor', 395, 404, 2)
  for (const x of [55, 315]) for (const y of [495, 850]) put('RX', 'dispensary', x, y)
  put('RX', 'labbench', 385, 186)
  put('PT', 'therapy', 120, 420)
  put('OT', 'therapy', 530, 490)
  put('PT', 'wheelchair', 525, 516)
  put('OT', 'wheelchair', 358, 532)
  unit('SOC', 'Социальная служба', 3260, 1540, 760, 400, 'RIGHT', 'Соцслужба')
  office('SOC')
  unit('DAY', 'Гостиная', 3260, 1940, 760, 780, 'RIGHT', 'Гостиная')
  put('DAY', 'sofa', 248, 90)
  put('DAY', 'coffee', 291, 236)
  put('DAY', 'berry', 210, 375, 2)
  put('DAY', 'visitor', 412, 375, 2)
  put('DAY', 'dining', 444, 548)
  put('DAY', 'stool', 366, 575, 3)
  put('DAY', 'stool', 568, 575, 1)
  put('DAY', 'plant', 631, 95)
  unit('STAIR', 'Лестница', 3260, 2720, 760, 330, 'RIGHT', 'Лестница', { connector: 'stairs' })
  unit('WC', 'Туалеты', 3260, 3050, 760, 460, 'RIGHT', 'WC')
  for (let i = 0; i < 3; i++) put('WC', 'sanitary', 100 + 191 * i, 40)
  unit('CHECK', 'Регистратуры больницы и клиники', 3260, 3510, 760, 750, 'RIGHT', 'Регистрация')
  put('CHECK', 'reception', 115, 62)
  put('CHECK', 'reception', 115, 386)
  unit('LOBBY', 'Вестибюль и ожидание', 3260, 4260, 900, 700, 'CHECK', 'Вестибюль')
  join('LOBBY', 'RIGHT')
  // Keep both the axial route and the west corridor approach open.
  for (const x of [62, 592]) {
    for (let i = 0; i < 3; i++) put('LOBBY', i === 1 ? 'berry' : 'visitor', x + i * 88, 52)
    put('LOBBY', 'coffee', x + 66, 165)
    for (let i = 0; i < 2; i++) put('LOBBY', i ? 'visitor' : 'berry', x + 26 + i * 123, 268, 2)
  }
  put('LOBBY', 'sofa', 90, 566, 2)
  put('LOBBY', 'coffee', 133, 451)
  put('LOBBY', 'plant', 33, 583)
  put('LOBBY', 'plant', 795, 571)
  put('LOBBY', 'wheelchair', 668, 487)
  unit('ENTRY', 'Главный тамбур', 3490, 4960, 440, 280, 'LOBBY')
  add('entrance', 3600, 5240, { name: 'Главный вход' })
  lower()
  hall('LC', 800, 920, 270, 1920)
  hall('LT', 1070, 920, 1260, 250)
  join('LC', 'LT')
  hall('LB', 1070, 2590, 1530, 250)
  join('LC', 'LB')
  unit('GYM', 'Амбулаторная реабилитация', 0, 0, 800, 1300, 'LC', 'Реабилитация')
  unit('L-OFF', 'Кабинет', 0, 1300, 800, 580, 'LC', 'Кабинет')
  unit('SUP', 'Снабжение', 0, 1880, 800, 1900, 'LC', 'Снабжение')
  unit('L-LIFT', 'Лифт', 800, 520, 330, 400, 'LC', 'Лифт', { connector: 'lift' })
  unit('F0', 'Технический отсек', 800, 0, 330, 520, 'L-LIFT')
  unit('F1', 'Техническая служба', 1130, 0, 690, 920, 'LT', 'Техслужба')
  unit('L-WC', 'Туалеты', 1820, 0, 510, 920, 'LT', 'WC')
  unit('L-STAIR', 'Лестница', 2330, 0, 400, 1170, 'LT', 'Лестница', { connector: 'stairs' })
  unit('KITCHEN', 'Кухня', 1070, 1170, 920, 1420, 'LC', 'Кухня')
  unit('CAFE', 'Кафе', 1990, 1170, 740, 1420, 'LT', 'Кафе')
  join('KITCHEN', 'CAFE')
  join('CAFE', 'LB')
  add('entrance', 2730, 1680, { w: 0, d: 200, name: 'Выход на террасу', angle: 3 })
  unit('CONF', 'Конференц-зал', 800, 2840, 780, 940, 'LB', 'Зал')
  unit('F2', 'Техническая служба', 1580, 2840, 810, 940, 'LB', 'Техслужба')
  unit('STORE', 'Склад', 2390, 2840, 520, 940, 'LB', 'Склад')
  unit('STORE2', 'Второй склад', 2910, 3170, 580, 800, 'STORE', 'Склад')
  for (const id of ['GYM', 'L-OFF', 'F1', 'F2']) office(id)
  for (const id of ['SUP', 'STORE', 'STORE2', 'KITCHEN'])
    for (let i = 0; i < 4; i++) put(id, 'cabinet', 85 + i * 92, 590)
  for (const id of ['F0', 'F1', 'F2']) put(id, 'utility', 68, 310)
  put('KITCHEN', 'galley', 54, 56)
  put('KITCHEN', 'galley', 389, 56)
  put('KITCHEN', 'dispensary', 502, 1100, 2)
  put('CAFE', 'cafe', 300, 60)
  for (const [x, y] of [
    [145, 340],
    [467, 340],
    [145, 918],
    [467, 918],
    [467, 1190],
  ]) {
    put('CAFE', 'dining', x, y)
    put('CAFE', 'stool', x - 75, y + 27, 3)
    put('CAFE', 'stool', x + 121, y + 27, 1)
    put('CAFE', 'stool', x + 27, y - 74)
    put('CAFE', 'stool', x + 27, y + 120, 2)
  }
  put('CONF', 'meeting', 234, 395)
  for (let i = 0; i < 4; i++) {
    put('CONF', 'swivel', 238 + i * 78, 310)
    put('CONF', 'swivel', 238 + i * 78, 536, 2)
  }
  put('GYM', 'treadmill', 580, 155)
  put('GYM', 'therapy', 136, 405)
  put('GYM', 'wheelchair', 462, 475)
  put('GYM', 'chair', 325, 724)
  put('L-WC', 'sanitary', 50, 140)
  put('L-WC', 'sanitary', 266, 140)
  const plan = finish()
  for (const r of plan.items.filter((q) => q.kind === 'room')) {
    if (r.use === 'ward' || r.code === 'DAY') {
      r.finish = 'wood'
      r.accent = 'teal'
    }
    if (['LOBBY', 'CHECK', 'CONF'].includes(r.code)) r.finish = 'carpet'
    if (['XR', 'RAD', 'CT'].includes(r.code)) r.accent = 'ochre'
  }
  return plan
}

// Synthetic load fixture: five connected floors, ten two-bed wards per floor.
// All dimensions are local integer centimetres, no real institution data.
export function hospital100() {
  const plan=empty()
  plan.levels=Array.from({length:5},(_,i)=>({level:i+1}))
  plan.departments=plan.levels.map(({level})=>({id:'D'+level,building:'main',name:'Отделение '+level}))
  const add=(kind,x,y,level,code,extra={})=>{
    const o=item(kind,x,y,plan.items,{level,id:code,code,...extra})
    plan.items.push(o)
    return o
  }
  for(let level=1;level<=5;level++){
    const departmentId='D'+level
    const code='F'+level
    for(let i=0;i<10;i++){
      const n=(level-1)*10+i+1, x=i*450, ward='R'+String(n).padStart(3,'0')
      add('room',x,0,level,ward,{w:450,d:450,name:'Палата '+n,use:'ward',departmentId})
      add('window',x+135,0,level,'WIN-'+ward)
      add('door',x+170,450,level,'DOOR-'+ward)
      add('hub',x+20,320,level,'HUB-'+ward)
      for(let j=0;j<2;j++){
        const num=(n-1)*2+j+1
        add('bed',x+(j?275:60),30,level,'BED-'+String(num).padStart(3,'0'),{name:'Койка '+num})
      }
    }
    add('room',0,450,level,'HALL-'+code,{w:4500,d:340,use:'hall',name:'Коридор '+level,departmentId})
    add('hub',30,480,level,'HUB-HALL-'+code)
    add('wheelchair',200,580,level,'CHAIR-'+code)
    add('room',4500,450,level,'LIFT-'+code,{w:350,d:340,use:'other',name:'Лифт '+level,connector:'lift',connectorId:'LIFT-A',departmentId})
    add('door',4500,560,level,'DOOR-LIFT-'+code,{w:0,d:110,angle:1})
    add('hub',4520,480,level,'HUB-LIFT-'+code)
  }
  return plan
}
