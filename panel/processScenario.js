const MIN = 60000
export const resources = [
  {id: 1, name: 'Регистрация'}, {id: 2, name: 'Сортировка'},
  {id: 3, name: 'Осмотр'}, {id: 4, name: 'Диагностика'}, {id: 5, name: 'Выход'}
]
export const defaultProcessForm = {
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
  return {action: 'process_scenario_compare', seed: 204, repeats,
    baselineScenario: scenario(triageBase, examBase), variantScenario: scenario(triageVariant, examVariant)}
}

export function makeLayoutComparison(form, context, roomMap, mode = 'walk') {
  if (!context || !Number.isSafeInteger(context.publishedRevision) || context.publishedRevision < 1 ||
      !Number.isSafeInteger(context.flowRevision) || context.flowRevision < 0 || !Array.isArray(context.rooms))
    throw new Error('Опубликуйте планировку и загрузите помещения')
  if (!['walk','trolley'].includes(mode)) throw new Error('Недопустимый режим движения')
  const ids = new Set(context.rooms.map(r => r.id))
  const poolRooms = resources.map(r => {
    const roomId = roomMap[r.id]
    if (!ids.has(roomId)) throw new Error('Выберите помещение: ' + r.name)
    return {pool: r.id, roomId}
  })
  return {...makeProcessComparison(form), action: 'process_layout_compare',
    publishedRevision: context.publishedRevision, flowRevision: context.flowRevision, poolRooms, mode}
}
