import {applyResourceCalendar, defaultCalendarForm} from './processCalendars.js'
const MIN = 60000
export const resources = [
  {id: 1, name: 'Регистрация'}, {id: 2, name: 'Сортировка'},
  {id: 3, name: 'Осмотр'}, {id: 4, name: 'Диагностика'}, {id: 5, name: 'Выход'}
]
export const defaultProcessForm = {
  ...defaultCalendarForm,
  patients: 60, interval: 3, horizon: 480,
  triageBase: 2, triageVariant: 3, examBase: 2, examVariant: 3,
  diagnostics: 1, repeats: 20
}
export function makeProcessComparison(form) {
  function int(key, min, max) {
    const raw = form[key]
    if (raw === '' || raw == null) throw new Error('Заполните все параметры')
    const value = Number(raw)
    if (!Number.isSafeInteger(value) || value < min || value > max) throw new Error('Недопустимый параметр: ' + key)
    return value
  }
  const patients = int('patients', 1, 500), interval = int('interval', 1, 60), horizon = int('horizon', 30, 1440)
  const triageBase = int('triageBase', 1, 100), triageVariant = int('triageVariant', 1, 100)
  const examBase = int('examBase', 1, 100), examVariant = int('examVariant', 1, 100)
  const diagnostics = int('diagnostics', 1, 100), repeats = int('repeats', 1, 100)
  if ((patients - 1) * interval >= horizon) throw new Error('Последнее поступление выходит за горизонт')
  const step = (pool, minutes, jitter = 0) => ({pool, durationMs: minutes * MIN, jitterMs: jitter * MIN})
  const jobs = Array.from({length: patients}, (_, i) => ({
    id: i + 1, arrivalMs: i * interval * MIN,
    steps: [step(1, 2, 1), step(2, 6, 2), step(3, 15, 4), ...(i % 3 === 0 ? [step(4, 10, 3)] : []), step(5, 3, 1)]
  }))
  const scenario = (triage, exam) => ({
    horizonMs: horizon * MIN, jobs,
    pools: [1, triage, exam, diagnostics, 1].map((capacity, i) => ({id: i + 1, capacity}))
  })
  return applyResourceCalendar({action: 'process_scenario_compare', seed: 204, repeats,
    baselineScenario: scenario(triageBase, examBase), variantScenario: scenario(triageVariant, examVariant)},form,'ed')
}


export const surgicalResources = [
  {id: 1, name: 'Приём'}, {id: 2, name: 'Операционные'}, {id: 3, name: 'Восстановление'},
  {id: 4, name: 'Уборка'}, {id: 5, name: 'Койки (удержание)'}, {id: 6, name: 'Хирурги'},
  {id: 7, name: 'Анестезиологи'}, {id: 8, name: 'Комплекты оборудования'}, {id: 9, name: 'Медсёстры'}
]
export const defaultSurgicalForm = {
  ...defaultCalendarForm,
  patients: 20, interval: 15, horizon: 1440, repeats: 20,
  bedsBase: 4, bedsVariant: 6, roomsBase: 2, roomsVariant: 2,
  surgeonsBase: 1, surgeonsVariant: 2, anesthesiaBase: 1, anesthesiaVariant: 2,
  equipmentBase: 2, equipmentVariant: 2, nurses: 2, recovery: 2, cleaners: 1
}
export function makeSurgicalComparison(form) {
  function int(key, min, max) {
    const raw = form[key]
    if (raw === '' || raw == null) throw new Error('Заполните все параметры')
    const value = Number(raw)
    if (!Number.isSafeInteger(value) || value < min || value > max) throw new Error('Недопустимый параметр: ' + key)
    return value
  }
  const patients = int('patients',1,500), interval = int('interval',1,240), horizon = int('horizon',30,10080)
  const repeats = int('repeats',1,100), nurses = int('nurses',1,100), recovery = int('recovery',1,100), cleaners = int('cleaners',1,100)
  if ((patients - 1) * interval >= horizon) throw new Error('Последнее поступление выходит за горизонт')
  const step = (pool, minutes, jitter, additionalPools = []) => ({pool, durationMs:minutes*MIN, jitterMs:jitter*MIN, additionalPools})
  const jobs = Array.from({length:patients}, (_,i) => ({
    id:i+1, arrivalMs:i*interval*MIN, retainedPools:[5],
    steps:[step(1,15,3,[9]), step(2,60,15,[6,7,8]), step(3,90,20,[9]), step(4,20,5)]
  }))
  const scenario = suffix => ({
    horizonMs:horizon*MIN, jobs,
    pools:[1,int('rooms'+suffix,1,100),recovery,cleaners,int('beds'+suffix,1,100),
      int('surgeons'+suffix,1,100),int('anesthesia'+suffix,1,100),int('equipment'+suffix,1,100),nurses]
      .map((capacity,i) => ({id:i+1,capacity}))
  })
  return applyResourceCalendar({action:'process_scenario_compare', seed:204, repeats,
    baselineScenario:scenario('Base'), variantScenario:scenario('Variant')},form,'surgery')
}
export function layoutResources(preset) {
  return preset === 'surgery' ? surgicalResources.slice(0,4) : resources
}

export function makeLayoutComparison(form, context, roomMap, mode = 'walk', preset = 'ed') {
  if (!context || !Number.isSafeInteger(context.publishedRevision) || context.publishedRevision < 1 ||
      !Number.isSafeInteger(context.flowRevision) || context.flowRevision < 0 || !Array.isArray(context.rooms))
    throw new Error('Опубликуйте планировку и загрузите помещения')
  if (!['walk','trolley'].includes(mode)) throw new Error('Недопустимый режим движения')
  const ids = new Set(context.rooms.map(r => r.id))
  if (!['ed','surgery'].includes(preset)) throw new Error('Неизвестный сценарий')
  const poolRooms = layoutResources(preset).map(r => {
    const roomId = roomMap[r.id]
    if (!ids.has(roomId)) throw new Error('Выберите помещение: ' + r.name)
    return {pool: r.id, roomId}
  })
  const comparison = preset === 'surgery' ? makeSurgicalComparison(form) : makeProcessComparison(form)
  return {...comparison, action: 'process_layout_compare',
    publishedRevision: context.publishedRevision, flowRevision: context.flowRevision, poolRooms, mode}
}
