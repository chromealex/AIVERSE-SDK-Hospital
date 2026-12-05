// H04 work helpers (pure): task state labels, available actions per role, grouping and clock text.
export const taskKinds = {care:'Уход', delivery:'Доставка', custom:'Задача', transfer:'Перевод', cleaning:'Уборка'}
export const taskStatuses = {open:'Открыта', offered:'Предложена', accepted:'Принята', started:'В работе', done:'Готово',
  cancelled:'Отменена', requested:'Ждёт подтверждения'}
export const noticeKinds = {unaccepted:'Не принята 5 мин', handover:'Передача смены'}

export function clock(ms) {
  const s = Math.floor((ms || 0) / 1000), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
// Actions the viewer may try on a task; the plugin still decides. me: staff ID of a nurse viewer.
export function actions(task, viewer) {
  const full = viewer.role === 'coordinator' || viewer.role === 'tester'
  const me = viewer.staffId
  const out = []
  if (task.status === 'open' && full) out.push('offer')
  if (task.status === 'offered' && full) out.push('offer')
  if (task.status === 'offered' && (full || (task.candidates || []).includes(me))) out.push('accept')
  if (task.status === 'accepted' && (full || task.assignee === me)) out.push('start', 'done')
  if (task.status === 'started' && (full || task.assignee === me)) out.push('done')
  if (task.status === 'requested' && (full || (viewer.role === 'nurse' && viewer.departmentId === task.toDepartment))) out.push('confirm')
  if (full && ['open', 'offered', 'accepted', 'started', 'requested'].includes(task.status)) out.push('cancel')
  return out
}
export function byStatus(tasks) {
  const order = ['requested', 'offered', 'open', 'accepted', 'started', 'done', 'cancelled']
  return [...(tasks || [])].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status) ||
    a.id.localeCompare(b.id, undefined, {numeric: true}))
}
export function personName(p) { return !p ? '—' : p.masked ? p.name : [p.surname, p.givenName].filter(Boolean).join(' ') }
