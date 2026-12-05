// Device registry helpers (pure). The plugin decodes, matches and filters by role; these shape requests and text.
export const deviceKinds = {receiver:'Шлюз', badge:'Бейдж сотрудника', band:'Браслет пациента', tag:'Метка оборудования',
  sensor:'Датчик помещения', watch:'Часы (приложение)', dispenser:'Дозатор антисептика'}
export const alertKinds = {button:'Кнопка SOS', fall:'Падение', battery:'Низкий заряд'}
// Which assignee types a device kind accepts (mirrors src/Devices.h assignable()).
export const assignTypes = {badge:['staff'], band:['episode'], watch:['staff','episode'], tag:['asset'], sensor:['room'], dispenser:['room'], receiver:[]}
export const assignTypeNames = {staff:'Сотрудник', episode:'Пациент', asset:'Оборудование', room:'Помещение'}

export function guessKind(identity) {
  if (identity.startsWith('app:')) return 'watch'
  if (identity.startsWith('ruuvi-') || identity.startsWith('bthome')) return 'sensor'
  return 'badge'
}
export function ago(timeMs, nowMs) {
  if (!timeMs) return '—'
  const s = Math.max(0, Math.round((nowMs - timeMs) / 1000))
  return s < 60 ? `${s} с назад` : s < 3600 ? `${Math.round(s / 60)} мин назад` : `${Math.round(s / 3600)} ч назад`
}
export function batteryText(b) {
  if (!b) return '—'
  return b.percent != null ? `${b.percent} %` : `${(b.millivolts / 1000).toFixed(2)} В`
}
export function environmentText(e) {
  if (!e) return ''
  const t = e.temperatureCenti != null ? `${(e.temperatureCenti / 100).toFixed(1)} °C` : ''
  const h = e.humidityCenti != null ? `${(e.humidityCenti / 100).toFixed(0)} %` : ''
  return [t, h].filter(Boolean).join(' · ')
}
export function assigneeText(device, roomName) {
  const a = device.assignedTo
  if (!a) return device.kind === 'receiver' ? (device.room ? roomName(device.room) : 'не размещён') : 'не назначено'
  if (a.person) return a.person.masked ? a.person.name : [a.person.surname, a.person.givenName].filter(Boolean).join(' ')
  return a.type === 'room' ? roomName(a.id) : a.id
}
// Profiles from files: one profile object or {profiles:[...]} per file; duplicate IDs: later file wins.
export function mergeProfiles(current, texts) {
  const byId = new Map(current.map(p => [p.id, p]))
  for (const text of texts) {
    let data
    try { data = JSON.parse(text) } catch { throw Error('Профиль не JSON') }
    for (const p of Array.isArray(data?.profiles) ? data.profiles : [data]) {
      if (!p || typeof p.id !== 'string' || !['frame', 'envelope'].includes(p.kind)) throw Error('Профиль без id или kind')
      byId.set(p.id, p)
    }
  }
  return [...byId.values()]
}
export function openAlerts(alerts) { return (alerts || []).filter(a => !a.acknowledged).sort((a, b) => b.seq - a.seq) }
