// Isolated Studio --dev exercise. No replacement bridge or synthetic replies.
import React from 'react'
import { createRoot } from 'react-dom/client'
import Manager from 'studio/panels/generated/PluginManagerPanel'
import { invoke } from 'studio/bridge'
import 'studio/theme/tokens.css'
import 'studio/ui/studio-ui.css'
import 'studio/styles.css'
import 'studio/ui/editor-shell.css'
import 'studio/ui/first-concept.css'
import 'studio/ui/compact-shell.css'
import 'studio/ui/studio-page.css'

const delay = (t) => new Promise((r) => setTimeout(r, t))
const send = async (name, detail = '') => fetch('/mark/' + name, { method: 'POST', body: detail })
const find = (label) =>
  [...document.querySelectorAll('button')].find(
    (b) => b.getAttribute('aria-label') === label || b.textContent.trim() === label,
  )
async function wait(fn, why) {
  for (let i = 0; i < 240; i++) {
    if (fn()) return
    await delay(100)
  }
  throw Error(why + ' · ' + (document.querySelector('[role=status]')?.textContent || ''))
}
const idle = () => !document.querySelector('.hf[aria-busy="true"]')
async function click(label) {
  await wait(() => idle() && find(label) && !find(label).matches(':disabled'), label)
  find(label).click()
  await delay(100)
  await wait(idle, 'Waiting for ' + label)
}
const board = () => document.querySelector('.hf-board>.hf-scene')
async function pointer(type, x, y, target) {
  const svg = board(),
    p = new DOMPoint(0.9915 * x + 0.1305 * y, 0.679 * y - 0.0894 * x).matrixTransform(svg.getScreenCTM())
  const element = target || document.elementFromPoint(p.x, p.y)
  if (!element || !svg.contains(element)) throw Error('Off board ' + type + ' ' + x + ',' + y)
  element.dispatchEvent(
    new PointerEvent('pointer' + type, {
      bubbles: true,
      clientX: p.x,
      clientY: p.y,
      pointerId: 1,
      button: 0,
      buttons: type === 'up' ? 0 : 1,
    }),
  )
  await delay(48)
}
async function frame(name) {
  await delay(420)
  const el = document.querySelector('.hf')
  const note = el.querySelector('.hf-note')?.getBoundingClientRect()
  if (note && [...board().querySelectorAll('[data-plan-label]')].some((label) => {
    const r = label.getBoundingClientRect()
    return Math.max(r.left - note.right, note.left - r.right, r.top - note.bottom, note.top - r.bottom) < 7.95
  })) throw Error('Message overlaps plan label at ' + name)
  const controls = [
    ...el.querySelectorAll('aside input,aside select,aside button,.hf-dock button,.hf-dock label'),
  ]
    .filter((x) => x.offsetWidth)
    .map((x) => {
      const box = x.getBoundingClientRect()
      const clip = x.closest('aside')?.getBoundingClientRect()
      if (!clip) return box
      return {
        left: box.left,
        right: box.right,
        top: Math.max(box.top, clip.top),
        bottom: Math.min(box.bottom, clip.bottom),
      }
    })
    .filter((box) => box.bottom > box.top)
  const gaps = []
  for (let i = 0; i < controls.length; i++)
    for (let j = 0; j < i; j++) {
      const a = controls[i],
        b = controls[j]
      if (Math.max(a.top - b.bottom, b.top - a.bottom, a.left - b.right, b.left - a.right) < 7.95)
        gaps.push([i, j])
    }
  await send(
    name,
    JSON.stringify({
      width: el.clientWidth,
      height: el.clientHeight,
      gaps,
      text: el.innerText.slice(0, 1200),
    }),
  )
}
async function scratchWard(reopen) {
  const part = (id) => board().querySelector('[data-id="' + id + '"]')
  const field = (title) =>
    [...document.querySelectorAll('.hf aside label')]
      .find((l) => l.textContent.trim() === title)
      ?.querySelector('input')
  async function write(title, value) {
    const input = field(title)
    if (!input || input.readOnly) throw Error('Cannot edit ' + title)
    input.focus()
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
    await delay(70)
    input.blur()
    await delay(240)
  }
  async function drag(x, y, X, Y, target) {
    await pointer('down', x, y, target)
    await pointer('move', X, Y, board())
    await pointer('up', X, Y, board())
  }
  async function place(label, x, y) {
    await click(label)
    await pointer('move', x, y)
    await pointer('down', x, y)
    await pointer('up', x, y, board())
  }
  const issue = (text) => document.querySelector('.hf-issues')?.innerText.includes(text)
  const width = () => Number(part('R204')?.querySelector('rect')?.getAttribute('width'))
  if (!reopen) {
    await click('Пресеты')
    const empty = [...document.querySelectorAll('.hf-options button')].find((b) =>
      b.innerText.includes('С нуля'),
    )
    if (!empty) throw Error('Missing empty plan')
    empty.click()
    await delay(300)
    await click('Стена')
    await drag(0, 0, 450, 0)
    await wait(() => issue('Замкните контур'), 'Open contour')
    document.querySelector('.hf-issues')?.scrollIntoView({ block: 'nearest' })
    await frame('open-wall')
    await drag(450, 0, 450, 375)
    await drag(450, 375, 0, 375)
    await drag(0, 375, 0, 0)
    if (width() !== 450 || part('WALL-1')) throw Error('Contour did not form room')
    // Grab the visible face, letting hit testing distinguish it from the floor.
    await drag(457, 175, 507, 175)
    if (width() !== 500) throw Error('Wall drag')
    await write('Ширина', '5,25')
    if (width() !== 525) throw Error('Metric resize')
    await frame('resize')
    await click('Комната')
    await drag(0, 375, 525, 575)
    const purpose = document.querySelector('.hf aside select')
    if (!purpose) throw Error('Room purpose')
    purpose.value = 'hall'
    purpose.dispatchEvent(new Event('change', { bubbles: true }))
    await delay(150)
    await write('Название', 'Коридор')
    await write('Код', 'R204')
    await wait(() => issue('уникальный код'), 'Duplicate room code')
    document.querySelector('.hf-issues')?.scrollIntoView({ block: 'nearest' })
    await frame('duplicate-code')
    await write('Код', 'C1')
    await place('Дверь', 375, 375)
    await place('Кровать', 150, 150)
    for (const [x, why, shot] of [
      [0, 'за стену', 'boundary'],
      [150, 'занято', 'occupied'],
    ]) {
      await place('Кровать', x, 150)
      if (!document.querySelector('.hf-note.bad')?.innerText.includes(why)) throw Error(shot)
      await frame(shot)
      await click('Выбрать')
      if (part('BED-2')) throw Error('Rejected bed persisted')
      if (document.querySelector('.hf-note')) throw Error('Stale placement error')
    }
    await place('Кресло', 425, 125)
    await place('Шлюз', 50, 300)
    await place('Шлюз', 50, 475)
    await click('Выбрать')
    await pointer('down', 375, 375, part('DOOR-1'))
    await pointer('up', 375, 375, board())
    await click('Удалить')
    await wait(() => issue('Нет прохода из коридора'), 'Last door')
    await click('Нет прохода из коридора')
    if (field('Код')?.value !== 'R204') throw Error('Issue did not select inaccessible ward')
    document.querySelector('.hf-issues')?.scrollIntoView({ block: 'nearest' })
    if (!board().querySelector('polygon[stroke="#ff7954"]')) throw Error('Selected error lost highlight')
    await frame('blocked')
    await click('Отменить')
  }
  await wait(
    () => width() === 525 && part('DOOR-1') && part('R205') && !document.querySelector('.hf-issues'),
    'Valid custom plan',
  )
  for (const [id, x, y] of [
    ['BED-1', 92, 40],
    ['CHAIR-1', 383, 84],
    ['HUB-1', 37, 287],
    ['HUB-2', 37, 462],
  ]) {
    const rect = part(id)?.querySelector('rect')
    if (!rect || Number(rect.getAttribute('x')) !== x || Number(rect.getAttribute('y')) !== y)
      throw Error('Position ' + id)
  }
  await click('Выбрать')
  await click('Этаж 1')
  await pointer('down', 250, 475, part('R205'))
  await pointer('up', 250, 475, board())
  if (field('Код')?.value !== 'C1' || document.querySelector('.hf aside select')?.value !== 'hall')
    throw Error('Hall persistence')
  await click('Выбрать')
  if (!reopen) {
    await click('Сохранить')
    await wait(() => document.querySelector('.hf-note')?.innerText.includes('Черновик сохранён'), 'Save')
    await frame('saved')
    return
  }
  const expectText = (...values) => {
    const text = document.querySelector('.hf aside').innerText
    for (const label of values) if (!text.includes(label)) throw Error('Missing shift evidence: ' + label)
  }
  await frame('video-start')
  await frame('reopened')
  // The bottom toolbar changes height. Compare the actual screen placement,
  // including scale, instead of requiring identical viewport bounds.
  const corners = () => {
    const rect = part('R204').querySelector('rect').getBoundingClientRect()
    return [rect.left, rect.top, rect.right, rect.bottom]
  }
  const camera = corners()
  async function sameCamera() {
    await delay(350)
    if (corners().some((v, i) => Math.abs(v - camera[i]) > 1))
      throw Error('Camera moved ' + camera + ' -> ' + corners())
  }
  await click('Смена')
  await wait(() => find('Вызов'), 'Custom shift')
  await sameCamera()
  await frame('custom-shift')
  await click('Вызов')
  await click('Доставить')
  await click('Повтор пакета')
  await click('Вызов')
  await click('Принять с Badge')
  await click('В палату')
  await click('+5 с')
  expectText(
    'Вызовы · 1',
    'Нажатий · 2',
    'staff-01',
    'Прибытие 00:05',
    'На месте · открыт',
    'Повтор · без изменений',
  )
  await frame('custom-accepted')
  await click('Отключить шлюзы')
  await click('+19 с')
  await click('Шаг')
  expectText('Badge · Неизвестно', 'Последняя зона · R204 в 00:05', '00:25', 'На месте · открыт')
  await frame('custom-lost')
  await click('Старый пакет')
  await click('Включить шлюзы')
  await click('Сигнал')
  await click('+5 с')
  expectText('Badge · Подтверждено', 'Зона · R204 в 00:30', 'Поздний пакет')
  await frame('custom-recovered')
  await click('Завершить')
  await click('Строить')
  await sameCamera()
  await pointer('down', 200, 200, part('R204'))
  await pointer('up', 200, 200, board())
  await write('Ширина', '5,5')
  if (width() !== 550) throw Error('Draft edit')
  await click('Сохранить')
  const resume = [...document.querySelectorAll('.hf aside button')].find((b) =>
    b.textContent.includes('Вернуться к смене'),
  )
  if (!resume) throw Error('No archived run')
  resume.click()
  await wait(() => find('Вызов') && width() === 525, 'Run geometry mutated')
  expectText('Завершено вручную · T1', 'Закрыт 00:30')
  await frame('archived')
  await click('Строить')
  if (document.querySelector('.hf-note')) throw Error('Shift notice leaked into draft')
  if (width() !== 550) throw Error('Returning to build lost edits')
  await frame('edited-draft')
  await frame('video-end')
}

async function exercise() {
  let path = ''
  for (let i = 0; i < 120 && !path; i++) {
    try {
      path = (await invoke('studio.snapshot', {})).project.path
    } catch {}
    await delay(250)
  }
  if (!path) throw Error('No project')
  const root = createRoot(document.getElementById('root'))
  root.render(<Manager projectPath={path} />)
  await click('Open Hospital SDK')
  await wait(board, 'Plugin mount')
  await delay(800)
  await wait(idle, 'Initial project read')
  const phase = await (await fetch('/phase')).text()
  const paired = async (name) => {
    for (let i = 0; i < 180; i++) {
      if ((await (await fetch('/pair/' + name, { cache: 'no-store' })).text()) === 'yes') return
      await delay(200)
    }
    throw Error('Missing peer frame ' + name)
  }
  const ticket = () => document.querySelector('[data-task="T1"]')?.innerText || ''
  const coordinatorOnly = () => {
    if (
      document.querySelector('select[aria-label="Режим"]')?.value !== 'coordinator' ||
      find('Шаг') ||
      find('Вызов') ||
      document.querySelector('.hf-journal,.hf-walk,[data-walk]')
    )
      throw Error('Coordinator role isolation')
  }
  if (phase === 'pair-coordinator') {
    await click('Войти координатором')
    await wait(() => find('Инспектор') && document.querySelector('.hf-controls'), 'Join live run')
    coordinatorOnly()
    await frame('desk-ready')
    await wait(
      () =>
        ticket().includes('staff-01') &&
        document.querySelector('.hf-signal')?.innerText.includes('Зона уточняется'),
      'Live acceptance',
    )
    coordinatorOnly()
    await frame('desk-accepted')
    await click('Встреча в коридоре')
    await wait(() => ticket().includes('На месте') && find('Завершить'), 'Live arrival')
    await frame('desk-arrived')
    await click('Завершить')
    await wait(() => ticket().includes('Завершён вручную'), 'Local close')
    await frame('desk-closed')
    await wait(
      () => document.querySelector('.hf aside h2')?.textContent.includes('№2') && !ticket(),
      'Follow new run',
    )
    coordinatorOnly()
    await frame('desk-new')
    return
  }
  if (phase === 'scratch' || phase === 'reopen') return scratchWard(phase === 'reopen')
  if (location.search.includes('restore') || phase === 'restore') {
    const resume = [...document.querySelectorAll('button')].find((b) =>
      b.textContent.includes('Вернуться к смене'),
    )
    if (!resume) throw Error('No saved shift')
    resume.click()
    await wait(() => find('Проверить повтор'), 'restore')
    const journal = () => document.querySelector('.hf-journal')?.innerText || ''
    if (
      !journal().includes('Завершено вручную · T1') ||
      !journal().includes('00:25') ||
      !journal().includes('00:30')
    )
      throw Error('Missing persistent journal')
    await click('Проверить повтор')
    await delay(4400)
    await frame('07')
    const change = async (el, value) => {
      el.value = value
      el.dispatchEvent(new Event('change', { bubbles: true }))
      await delay(120)
      await wait(idle, 'Role or device change')
    }
    await click('Вызов')
    const details = document.querySelector('.hf aside details')
    details.open = true
    await change(details.querySelector('select'), 'Band')
    await click('Выдать / заменить')
    details.open = false
    await click('Вызов')
    const ticket = (id) => document.querySelector('[data-task="' + id + '"]')
    await wait(() => ticket('T3'), 'second active call')
    const select = async (id) => {
      ticket(id).querySelector('button').click()
      await delay(250)
      if (!board().textContent.includes(id)) throw Error('Wrong room label ' + id)
    }
    await select('T2')
    await click('Доставить')
    await select('T3')
    await click('Доставить')
    await click('Принять с Badge')
    if (!ticket('T3').innerText.includes('staff-01') || !ticket('T2').innerText.includes('ждёт принятия'))
      throw Error('Crossed task actions')
    await click('+5 с')
    await frame('queue')
    await click('Завершить')
    if (
      !ticket('T3').innerText.includes('Завершён вручную') ||
      !ticket('T2').innerText.includes('ждёт принятия')
    )
      throw Error('Closed wrong call')
    const role = document.querySelector('select[aria-label="Режим"]')
    await change(role, 'coordinator')
    if (journal() || find('Вызов') || document.querySelector('.hf aside details'))
      throw Error('Tester controls leaked')
    await frame('coordinator')
    await change(role, 'tester')
    if (!journal().includes('Завершено вручную · T3')) throw Error('Role return lost history')
    await frame('tester')
    return
  }
  const missingBed = 'Добавьте кровать в основную палату'
  const missingChair = 'Добавьте кресло для метки'
  const missingHub = 'В зоне нужен шлюз'
  if (phase === 'repair') {
    await wait(() => find(missingBed), 'Missing saved draft issue')
    const has = (id) => board().querySelector('[data-id="' + id + '"]')
    if (has('BED-1') || has('CHAIR-1') || has('WHEELCHAIR-1') || has('HUB-1') ||
        has('R205') || !has('DOOR-1') || !has('HUB-2')) throw Error('Wrong draft')
    await click('Смена')
    if (find('Вызов') || find('Смена').getAttribute('aria-pressed') !== 'false' ||
        !document.querySelector('.hf-note')?.innerText.includes(missingBed))
      throw Error('Incomplete plan must stay in build mode')
    await frame('draft-blocked')
    await click('Устройства')
    await click('Свернуть каталог')
    await click(missingBed)
    if (find('Кровать')?.getAttribute('aria-pressed') !== 'true') throw Error('Bed tool not ready')
    await pointer('move', 200, 150)
    await frame('draft-placement')
    await pointer('down', 200, 150)
    await pointer('up', 200, 150, board())
    await wait(() => has('BED-1') && !find(missingBed), 'Repair bed')
    await click('Мебель')
    await click('Свернуть каталог')
    await click(missingHub)
    if (find('Шлюз')?.getAttribute('aria-pressed') !== 'true') throw Error('Hub tool not ready')
    await pointer('move', 50, 325)
    await pointer('down', 50, 325)
    await pointer('up', 50, 325, board())
    await wait(() => has('HUB-1') && !find(missingHub), 'Repair hub')
    await frame('draft-hub-restored')
    await click('Устройства')
    await click('Свернуть каталог')
    await click(missingChair)
    if (find('Кресло')?.getAttribute('aria-pressed') !== 'true') throw Error('Chair tool not ready')
    await pointer('move', 400, 650)
    await pointer('down', 400, 650)
    await pointer('up', 400, 650, board())
    await wait(() => has('CHAIR-1') && !document.querySelector('.hf-issues'), 'Repair floor')
    await frame('draft-chair-restored')
    await click('Смена')
    await wait(() => find('Вызов'), 'Start after repair')
    if (!has('BED-1') || !has('HUB-1') || !has('HUB-2') || !has('CHAIR-1') ||
        !has('DOOR-1')) throw Error('Lost layout after repair')
    await frame('draft-started')
    return
  }
  await click('Пресеты')
  await frame('F2')
  const choose = async (title) => {
    const button = [...document.querySelectorAll('.hf-options button')].find((b) =>
      b.innerText.includes(title),
    )
    if (!button) throw Error(title)
    button.click()
    await delay(380)
  }
  if (phase === 'load100') {
    await choose('Учебная больница · 100 коек')
    await click('Сохранить')
    await wait(()=>document.querySelector('.hf-note')?.innerText.includes('Черновик сохранён'),'Save 100-bed plan')
    await click('Поиск по больнице')
    const input=document.querySelector('input[aria-label="Код или название"]')
    if(!input)throw Error('Missing global search')
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'BED-100')
    input.dispatchEvent(new Event('input',{bubbles:true}))
    await wait(()=>document.querySelector('.hf-search-results button')?.innerText.includes('BED-100'),'Find bed 100')
    document.querySelector('.hf-search-results button').click()
    await wait(()=>board().querySelector('[data-id="BED-100"]'),'Focus bed on fifth floor')
    const summary=document.querySelector('details[data-occupancy-revision] summary')
    await wait(()=>summary?.innerText.includes('100'),'100-bed summary')
    summary.click()
    const call=(action,args={})=>invoke('studio.op',{op:'hospital_foundation',expectedProject:path,
      params:{action,role:'tester',...args}}).then(r=>r.result)
    let data=await call('occupancy_read')
    const latencies=[]
    // Small native Studio DOM smoke; the 30-minute headless test is separate.
    for(let i=0;i<10;i++){
      const bed='BED-'+String(100-i).padStart(3,'0')
      const at=performance.now()
      data=await call('occupancy_set',{id:bed,status:'occupied',revision:data.draftRevision,
        occupancyRevision:data.revision,commandId:'studio-load100-'+i})
      await wait(()=>Number(document.querySelector('details[data-occupancy-revision]')?.dataset.occupancyRevision)>=data.revision,'Occupancy revision displayed')
      latencies.push(performance.now()-at)
    }
    latencies.sort((a,b)=>a-b)
    const p95=latencies[Math.ceil(latencies.length*.95)-1]
    await send('load100-latency',JSON.stringify({samples:latencies.length,p95Ms:p95}))
    if(p95>2000)throw Error('Studio occupancy p95 > 2 seconds')
    await frame('load100-search-and-occupancy')
    return
  }
  if (phase === 'incomplete') {
    await choose('С нуля')
    await wait(() => find('Нужны палата и коридор'), 'Missing room issue')
    await click('Нужны палата и коридор')
    if (find('Комната')?.getAttribute('aria-pressed') !== 'true') throw Error('Room tool not ready')
    await click('Пресеты')
    await choose('Палата 204')
    for (const [id, x, y] of [
      ['BED-1', 200, 150], ['CHAIR-1', 475, 150], ['WHEELCHAIR-1', 400, 650], ['HUB-1', 50, 325],
    ]) {
      const target = board().querySelector('[data-id="' + id + '"]')
      if (!target) throw Error('Missing ' + id + ' before removal')
      await pointer('down', x, y, target)
      await pointer('up', x, y, board())
      await click('Удалить')
      await wait(() => !board().querySelector('[data-id="' + id + '"]'), 'Remove ' + id)
    }
    await wait(() => find(missingBed) && find(missingChair) && find(missingHub), 'Missing object issues')
    await click('Сохранить')
    await wait(() => document.querySelector('.hf-note')?.innerText.includes('Черновик сохранён'), 'Save incomplete')
    await frame('draft-saved')
    return
  }
  if (phase === 'reconnect') {
    // tests/reconnect.py briefly holds a real exclusive lock after the first frame.
    await choose('Палата 204')
    await click('Смена')
    await click('Вызов')
    await click('Доставить')
    await click('Принять с Badge')
    const clock = () => document.querySelector('.hf-controls strong')?.textContent
    const stale = () => document.querySelector('.hf-offline')
    await click('Пуск')
    await wait(() => clock() === '00:01', 'Clock did not start')
    await frame('lock-start')
    await wait(stale, 'Missing stale data warning')
    await wait(idle, 'Pending write')
    if (!find('Пуск') || !ticket().includes('staff-01')) throw Error('Lost snapshot or running clock')
    for (const label of ['Шаг', 'Пуск', 'Вызов', 'Сброс'])
      if (!find(label)?.matches(':disabled')) throw Error('Enabled during outage: ' + label)
    const frozen = clock()
    await frame('lock-offline')
    await wait(() => !stale() && !find('Шаг')?.matches(':disabled'), 'No reconnect')
    await delay(1600)
    if (clock() !== frozen || !find('Пуск') || !ticket().includes('staff-01'))
      throw Error('Unexpected clock advance or state loss')
    await click('Шаг')
    if (clock() !== '00:' + String(Number(frozen.slice(-2)) + 1).padStart(2, '0'))
      throw Error('Expected just one explicit step')
    await frame('lock-recovered')
    return
  }
  if (phase === 'pair-tester') {
    await choose('Палата 204')
    await click('Смена')
    await wait(() => find('Вызов'), 'Start paired run')
    await frame('operator-ready')
    await paired('desk-ready')
    await frame('video-start')
    await click('Вызов')
    await click('Доставить')
    await click('Принять с Badge')
    const details = document.querySelector('.hf aside details')
    details.open = true
    await click('Туда и обратно · R204')
    details.open = false
    document.querySelector('.hf aside').scrollTop = 0
    await click('+5 с')
    await wait(() => document.querySelector('[data-walk]')?.dataset.elapsed === '5', 'Operator position')
    await frame('operator-accepted')
    await wait(
      () =>
        ticket().includes('Встреча · C1') &&
        document.querySelector('.hf-journal')?.innerText.includes('Встреча · C1'),
      'Meeting from coordinator',
    )
    await frame('operator-meeting')
    await click('+5 с')
    await wait(
      () =>
        ticket().includes('Завершён вручную') &&
        document.querySelector('.hf-journal')?.innerText.includes('Завершено вручную · T1'),
      'Remote close',
    )
    await frame('operator-closed')
    await frame('video-end')
    await paired('desk-closed')
    await click('Сброс')
    await paired('desk-new')
    return
  }
  if (phase === 'glazing') {
    await choose('Мини-отделение')
    await click('Свернуть каталог')
    await frame('video-start')
    for (let i = 0; i < 13; i++) {
      const svg = board()
      const point = new DOMPoint(0.9915 * 395 + 0.1305 * 437, 0.679 * 437 - 0.0894 * 395).matrixTransform(
        svg.getScreenCTM(),
      )
      svg.dispatchEvent(
        new WheelEvent('wheel', {
          bubbles: true,
          deltaY: -100,
          clientX: point.x,
          clientY: point.y,
        }),
      )
      await delay(140)
    }
    await frame('glazing')
    await frame('video-end')
    return
  }
  if (phase === 'walk') {
    await choose('Палата 204')
    await click('Смена')
    await wait(() => find('Вызов'), 'Start walk')
    const details = document.querySelector('.hf aside details')
    details.open = true
    await click('Туда и обратно · R204')
    details.open = false
    document.querySelector('.hf aside').scrollTop = 0
    const checkWalk = async (t) => {
      await wait(
        () => board().querySelector('[data-walk="DOOR-1"]')?.dataset.elapsed === String(t),
        'Walk step ' + t,
      )
      if (!document.querySelector('.hf-walk')?.innerText.includes(t + ' из 20 с'))
        throw Error('Wrong walk time')
    }
    await checkWalk(0)
    await frame('video-start')
    for (let i = 1; i <= 20; i++) {
      await click('Шаг')
      await checkWalk(i)
      await delay(190)
      if (i === 5 || i === 10 || i === 20) {
        const label = i === 5 ? 'Зона уточняется' : i === 10 ? 'Зона · R204' : 'Зона · C1'
        if (!document.querySelector('.hf aside').innerText.includes(label)) throw Error('Wrong estimate ' + i)
        await frame('walk' + i)
      }
      if (i === 8) {
        const role = document.querySelector('select[aria-label="Режим"]')
        const switchTo = async (value) => {
          role.value = value
          role.dispatchEvent(new Event('change', { bubbles: true }))
          await delay(300)
          await wait(idle, 'Switch role')
        }
        await switchTo('coordinator')
        if (board().querySelector('[data-walk]') || document.querySelector('.hf-walk') || find('Шаг'))
          throw Error('Model visible to coordinator')
        await frame('walk-coordinator')
        await switchTo('tester')
        await checkWalk(8)
        await frame('walk-tester')
      }
    }
    await frame('video-end')
    return
  }
  if (phase === 'hospital') {
    const onPlan = (id) => board().querySelector('[data-id="' + id + '"]')
    await choose('Valley · вся больница')
    await wait(() => onPlan('LOBBY') && onPlan('CHECK') && onPlan('ENTRY'), 'Main entrance and reception')
    await frame('valley')
    await click('Свернуть каталог')
    await click('Инспектор')
    await frame('overview')
    await click('Инспектор')
    await click('Развернуть каталог')
    await frame('video-start')
    await click('Главный вход')
    await frame('entrance')
    await click('Мебель')
    await wait(() => find('Диван') && find('Стул'), 'Furniture catalogue')
    await frame('furniture')
    await click('Оборудование')
    await wait(() => find('МРТ') && find('Рентген'), 'Imaging catalogue')
    await frame('equipment')
    await click('Строительство')
    await click('Вход ER')
    await frame('er')
    await click('Нижний')
    if (onPlan('ENTRY') || !onPlan('CAFE') || !onPlan('L-LIFT')) throw Error('Lower level')
    if (!document.querySelector('.hf aside h2')?.innerText.includes('Нижний'))
      throw Error('Wrong inspector floor')
    await frame('lower')
    await frame('video-end')
    await click('Сохранить')
    await click('Выход на террасу')
    const cafe = () => onPlan('CAFE')?.querySelector('rect')?.getBoundingClientRect()
    const before = cafe()
    await pointer('down', 2300, 1790, onPlan('CAFE'))
    await pointer('up', 2300, 1790, board())
    const checkCafe = async (shift) => {
      await delay(400)
      const box = cafe()
      if (
        !box ||
        onPlan('ENTRY') ||
        ['left', 'right', 'top', 'bottom'].some((k) => Math.abs(box[k] - before[k]) > 1)
      )
        throw Error('Changed lower-level camera')
      const aside = document.querySelector('.hf aside')
      if (
        shift
          ? !aside.innerText.includes('Кафе · CAFE')
          : !Array.from(aside.querySelectorAll('input')).some((el) => el.value === 'CAFE')
      )
        throw Error('Lost café selection')
    }
    await checkCafe(false)
    await frame('cafe-build')
    await click('Смена')
    await wait(() => find('Вызов'), 'Valley shift')
    await checkCafe(true)
    await frame('cafe-shift')
    await click('Строить')
    await checkCafe(false)
    await click('Смена')
    await checkCafe(true)
    await click('Вызов')
    await click('Доставить')
    await checkCafe(true)
    const ticket = document.querySelector('[data-task] button')
    if (!ticket) throw Error('Missing cross-floor call')
    ticket.click()
    await wait(
      () =>
        onPlan('V101') &&
        !onPlan('CAFE') &&
        document.querySelector('.hf aside').innerText.includes('Палата 101 · V101'),
      'Follow call to main floor',
    )
    const ward = onPlan('V101').querySelector('rect').getBoundingClientRect()
    const area = board().getBoundingClientRect()
    if (
      ward.width < 100 ||
      ward.left < area.left ||
      ward.right > area.right ||
      ward.top < area.top ||
      ward.bottom > area.bottom
    )
      throw Error('Call target outside view')
    await frame('valley-shift')
    await click('Строить')
    await click('Пресеты')
    await choose('Ocean · блок B')
    await wait(() => onPlan('POST') && onPlan('B312'), 'Twelve ward rooms')
    await frame('ocean')
    await click('Смена')
    await wait(() => find('Вызов'), 'Ocean shift')
    await frame('ocean-shift')
    return
  }
  await choose('С нуля')
  await click('Стена')
  await pointer('down', -150, 0)
  await pointer('move', 425, 0)
  await frame('F1')
  await pointer('up', 425, 0)
  await click('Пресеты')
  await choose('Мини-отделение')
  await click('Выбрать')
  for (const [x, y, id] of [
    [592, 44, 'CABINET-2'],
    [370, 417, 'DOOR-1'],
    [910, 417, 'DOOR-2'],
  ]) {
    await pointer('down', x, y)
    await pointer('up', x, y)
    if (![...document.querySelectorAll('.hf aside input')].some((el) => el.value === id))
      throw Error(
        'Selection near partition ' + id + ' ' + document.querySelector('.hf aside h2')?.textContent,
      )
  }
  await click('Мебель')
  if (find('Стена') || !find('Кровать')) throw Error('Category filter')
  await frame('furniture')
  const search = document.querySelector('.hf-search input')
  const setText = async (input, text) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, text)
    input.dispatchEvent(new Event('input', { bubbles: true }))
    await delay(120)
  }
  await setText(search, 'ШЛЮЗ')
  if (!find('Шлюз') || find('Кровать')) throw Error('Cross-category search')
  await click('Шлюз')
  await pointer('move', 300, 350)
  board().dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, button: 2 }))
  await delay(120)
  if (find('Выбрать').getAttribute('aria-pressed') !== 'true') throw Error('Right click did not cancel')
  await click('Свернуть каталог')
  if (document.querySelector('.hf-catalog')) throw Error('Catalog still open')
  await frame('compact')
  await click('Все')
  const piece = (id) => board().querySelector('[data-id="' + id + '"]')
  const deskX = () => Number(piece('DESK-1').querySelector('rect').getAttribute('x'))
  const shadow = (id) => board().querySelector('[data-shadow="' + id + '"]')
  const originalY = Number(shadow('DESK-1')?.getAttribute('y'))
  if (!shadow('PLANT-1')?.closest('[clip-path]') || !shadow('PLANT-2')?.closest('[clip-path]'))
    throw Error('Missing floor-clipped plant shadows')
  const checkStand = (x, y) => {
    const rect = piece('STAND-1')?.querySelector('rect')
    if (!rect || Number(rect.getAttribute('x')) !== x || Number(rect.getAttribute('y')) !== y)
      throw Error('Side table position ' + x + ',' + y)
  }
  checkStand(475, 215)
  await pointer('down', 498, 238)
  await pointer('move', 423, 313, board())
  await pointer('up', 423, 313, board())
  checkStand(400, 290)
  await click('Отменить')
  checkStand(475, 215)
  await click('Повторить')
  checkStand(400, 290)
  const hallLight = board().querySelector('[data-floor-light="C1"]')
  if (
    hallLight?.querySelectorAll('[data-spill]').length !== 2 ||
    board().querySelectorAll('[data-spill]').length !== 2 ||
    board().querySelectorAll('[data-window-reflection]').length !== 2 ||
    board().querySelectorAll('[data-reading-light]').length !== 2
  ) throw Error('Missing or misplaced ward lighting')
  const initial = deskX()
  const counter = piece('DESK-1').querySelector('rect')
  const glow = () => hallLight.querySelector('[data-counter-light="DESK-1"]')?.getAttribute('transform')
  const originalGlow = glow()
  if (!originalGlow || initial !== 162 || Number(counter.getAttribute('width')) !== 512 ||
      Number(counter.getAttribute('height')) !== 230) throw Error('Incomplete counter bounds')
  // Grab the rear cabinets beyond the old rectangle. A 1.75 m move crosses the wall by 3 cm.
  await pointer('down', 400, 640)
  await pointer('move', 400, 465, board())
  await frame('counter-wall')
  await pointer('up', 400, 465, board())
  if (!document.querySelector('.hf-note')?.innerText.includes('за стену') ||
      Number(piece('DESK-1').querySelector('rect').getAttribute('y')) !== 622 ||
      glow() !== originalGlow) throw Error('Rear cabinets crossed wall')
  await frame('counter-selected')
  await pointer('down', 400, 750, piece('DESK-1'))
  await pointer('move', 400, 675, board())
  await pointer('up', 400, 675, board())
  if (deskX() !== initial || Number(piece('DESK-1').querySelector('rect').getAttribute('y')) !== 547 || glow() === originalGlow)
    throw Error('Desk move')
  await pointer('down', 200, 150, piece('BED-1'))
  await pointer('up', 200, 150, board())
  await click('Копировать')
  await pointer('move', 875, 250, board())
  await pointer('down', 875, 250, board())
  await pointer('up', 875, 250, board())
  if (!piece('BED-3')) throw Error('Bed copy')
  await click('Отменить')
  if (piece('BED-3')) throw Error('Copy undo')
  await click('Повторить')
  if (!piece('BED-3') || document.querySelector('.hf-issues')) throw Error('Invalid room after copy redo')
  const reflectedDesk = board().querySelector('[data-reflection="DESK-1"]')?.getAttribute('transform')
  if (!reflectedDesk || board().querySelectorAll('[data-daylight]').length !== 2)
    throw Error('Missing plan light')
  if (Math.abs(originalY - Number(shadow('DESK-1')?.getAttribute('y')) - 75 * .679) > .01)
    throw Error('Shadow did not follow the desk')
  checkStand(400, 290)
  await frame('moved')
  await click('Пресеты')
  await choose('Мини-отделение')
  if (
    piece('BED-3') ||
    Number(shadow('DESK-1')?.getAttribute('y')) !== originalY ||
    deskX() !== initial ||
    Number(piece('DESK-1').querySelector('rect').getAttribute('y')) !== 622 || glow() !== originalGlow
  )
    throw Error('Edited source preset')
  if (board().querySelector('[data-reflection="DESK-1"]')?.getAttribute('transform') === reflectedDesk)
    throw Error('Reflection did not follow the desk')
  checkStand(475, 215)
  await frame('preset-original')
  await click('Комната')
  await pointer('down', -400, 450)
  await pointer('move', 0, 800)
  const layers = [...board().querySelectorAll('[data-room-layer]')].map((el) => el.dataset.roomLayer)
  if (layers.join() !== 'R205,R204,C1') throw Error('Shared partition order ' + layers.join())
  await frame('approved')
  await pointer('up', 0, 800)
  await click('Отменить')
  await click('Кровать')
  await pointer('move', 205, 140)
  await frame('F3')
  await click('Выбрать')
  await click('Пресеты')
  await choose('Палата 204')
  await frame('video-start')
  const wall = board().querySelector('[data-id="C1"][data-edge="2"]')
  await pointer('down', 250, 790, wall)
  for (let i = 1; i <= 16; i++) await pointer('move', 250, 790 - i * 5, board())
  await pointer('up', 250, 710, board())
  await delay(400)
  await click('Отменить')
  await pointer('down', 393, 636, board().querySelector('[data-id="WHEELCHAIR-1"]'))
  await pointer('up', 393, 636, board())
  await click('Повернуть')
  await delay(800)
  await click('Повернуть')
  await delay(600)
  await click('Выбрать')
  await frame('F4')
  await click('Смена')
  await wait(() => find('Вызов'), 'Start')
  await frame('01')
  await frame('video-end')
  await click('Вызов')
  await click('Доставить')
  await frame('02')
  await click('Повтор пакета')
  await click('Вызов')
  await frame('03')
  await click('Принять с Badge')
  await click('В палату')
  await click('+5 с')
  await frame('04')
  await click('Отключить шлюзы')
  await click('+19 с')
  await frame('C3-19')
  await click('Шаг')
  await frame('05')
  await click('Старый пакет')
  await click('Включить шлюзы')
  await click('Сигнал')
  await frame('C3-one')
  await click('+5 с')
  await frame('06')
  await click('Завершить')
  await frame('closed')
  await click('Строить')
  document.getElementById('root').style.width = '390px'
  await delay(300)
  if (document.querySelector('.hf aside')) throw Error('Narrow plan obscured')
  await frame('narrow')
  await click('Инспектор')
  if (!document.querySelector('.hf aside')) throw Error('Inspector toggle')
  await frame('narrow-inspector')
}
exercise()
  .then(() => send('done'))
  .catch((e) => send('failure', String(e)))
