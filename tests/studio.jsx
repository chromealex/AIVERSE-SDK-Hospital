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
  const controls = [
    ...el.querySelectorAll('aside input,aside select,aside button,.hf-dock button,.hf-dock label'),
  ].filter((x) => x.offsetWidth)
  const gaps = []
  for (let i = 0; i < controls.length; i++)
    for (let j = 0; j < i; j++) {
      const a = controls[i].getBoundingClientRect(),
        b = controls[j].getBoundingClientRect()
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
  if (location.search.includes('restore') || (await (await fetch('/phase')).text()) === 'restore') {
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
  if ((await (await fetch('/phase')).text()) === 'hospital') {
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
    await click('Основной')
    await click('Смена')
    await wait(() => find('Вызов'), 'Valley shift')
    await click('Вызов')
    await click('Доставить')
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
  const initial = deskX()
  await pointer('down', 400, 750, piece('DESK-1'))
  await pointer('move', 400, 675, board())
  await pointer('up', 400, 675, board())
  if (deskX() !== initial || Number(piece('DESK-1').querySelector('rect').getAttribute('y')) !== 587)
    throw Error('Desk move')
  await pointer('down', 200, 150, piece('BED-1'))
  await pointer('up', 200, 150, board())
  await click('Копировать')
  await pointer('move', 975, 725, board())
  await pointer('down', 975, 725, board())
  await pointer('up', 975, 725, board())
  if (!piece('BED-3')) throw Error('Bed copy')
  await click('Отменить')
  if (piece('BED-3')) throw Error('Copy undo')
  await click('Повторить')
  if (!piece('BED-3')) throw Error('Copy redo')
  const reflectedDesk = board().querySelector('[data-reflection="DESK-1"]')?.getAttribute('transform')
  if (!reflectedDesk || board().querySelectorAll('[data-daylight]').length !== 2)
    throw Error('Missing plan light')
  await frame('moved')
  await click('Пресеты')
  await choose('Мини-отделение')
  if (
    piece('BED-3') ||
    deskX() !== initial ||
    Number(piece('DESK-1').querySelector('rect').getAttribute('y')) !== 662
  )
    throw Error('Edited source preset')
  if (board().querySelector('[data-reflection="DESK-1"]')?.getAttribute('transform') === reflectedDesk)
    throw Error('Reflection did not follow the desk')
  await click('Комната')
  await pointer('down', -400, 450)
  await pointer('move', 0, 800)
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
