// H03 registry helpers: pure, shared by the dialog and the node tests. The plugin owns access control;
// these only shape requests and display what the service returned for the current role.
export const roles = {coordinator:'Координатор', tester:'Тестировщик', nurse:'Медсестра отделения', observer:'Наблюдатель'}
export const kinds = {import:'Импорт', admit:'Размещение', transfer:'Перевод', release:'Выписка', revoke:'Отзыв доступа'}

// Display name for a staff member or episode as returned for this role (masked for an observer).
export function displayName(p) {
  if (!p) return '—'
  if (p.masked) return p.name
  return [p.surname, p.givenName].filter(Boolean).join(' ')
}

// Parse an import file: {importId, staff:[], episodes:[]}. Only shape checks; the service validates content.
export function parseImport(text, fallbackId) {
  let data
  try { data = JSON.parse(text) } catch { throw Error('Файл импорта не JSON') }
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw Error('Ожидается объект {importId, staff, episodes}')
  const staff = data.staff ?? [], episodes = data.episodes ?? []
  if (!Array.isArray(staff) || !Array.isArray(episodes)) throw Error('staff и episodes должны быть списками')
  if (!staff.length && !episodes.length) throw Error('Пустой импорт')
  const importId = String(data.importId || fallbackId || '').trim()
  if (!importId) throw Error('Укажите importId')
  return {importId, staff, episodes}
}

// Requests are built here so the dialog and tests agree on the contract.
export function identity(viewer) {
  return viewer.role === 'nurse' ? {role:'nurse', staffId:viewer.staffId} : {role:viewer.role}
}
export function placementRequest(viewer, kind, {episodeId, bed, fromBed}, revisions, commandId) {
  const r = {action:'placement_set', ...identity(viewer), placement:kind, episodeId, bed, commandId,
             revision:revisions.draft, registryRevision:revisions.registry}
  if (kind === 'transfer') r.fromBed = fromBed
  return r
}

// Episodes grouped by department in plan order, then by internal ID.
export function byDepartment(plan, episodes) {
  const order = new Map((plan?.departments || []).map((d, i) => [d.id, i]))
  const name = new Map((plan?.departments || []).map(d => [d.id, d.name]))
  const groups = new Map()
  for (const e of episodes || []) {
    if (!groups.has(e.departmentId)) groups.set(e.departmentId, [])
    groups.get(e.departmentId).push(e)
  }
  return [...groups.entries()]
    .sort(([a], [b]) => (order.get(a) ?? 1e9) - (order.get(b) ?? 1e9) || String(a).localeCompare(String(b)))
    .map(([id, list]) => ({id, name:name.get(id) || id,
      episodes:list.sort((x, y) => x.id.localeCompare(y.id, undefined, {numeric:true}))}))
}

// Beds the viewer may target: free or unknown, in the episode's department for an admission.
export function freeBeds(occupancy, departmentId) {
  return Object.entries(occupancy?.beds || {})
    .filter(([, b]) => b.eligible && (b.status === 'free' || b.status === 'unknown') && !b.episode &&
      (!departmentId || b.departmentId === departmentId))
    .map(([id]) => id).sort((a, b) => a.localeCompare(b, undefined, {numeric:true}))
}
