// H03 · pure helpers for the registry dialog. The native service owns validation and role filters;
// these only prepare requests and arrange the filtered reply for display.
export const roleNames = {coordinator:'Координатор',observer:'Наблюдатель',nurse:'Медсестра отделения',tester:'Испытатель'}
export const actionNames = {import:'Импорт',placement_admit:'Размещение',placement_transfer:'Перевод',placement_release:'Выписка'}

// Accepts a JSON array or one record per line ("kind;externalId;name;departmentId;role").
export function parseRecords(text) {
  const t=String(text||'').trim()
  if(!t) throw Error('Нет записей для импорта')
  if(t.startsWith('[')) {
    const list=JSON.parse(t)
    if(!Array.isArray(list)) throw Error('Ожидается массив записей')
    return list
  }
  return t.split(/\r?\n/).map(l=>l.trim()).filter(Boolean).map((line,i)=>{
    const [kind,externalId,name,departmentId,role]=line.split(';').map(s=>s.trim())
    if(!kind||!externalId||!name||!departmentId) throw Error(`Строка ${i+1}: нужны тип, внешний ID, имя и отделение`)
    if(kind!=='staff'&&kind!=='episode') throw Error(`Строка ${i+1}: тип staff или episode`)
    return kind==='staff'?{kind,externalId,name,departmentId,role:role||'nurse'}:{kind,externalId,name,departmentId}
  })
}
export function viewerArgs(viewer) {
  if(viewer.role==='nurse') return {role:'nurse',staffId:viewer.staffId}
  return {role:viewer.role}
}
export function freeBeds(view,departmentId) {
  return (view?.beds||[]).filter(b=>b.status==='free'&&(!departmentId||b.departmentId===departmentId))
}
export function episodeRows(view) {
  const beds=new Map((view?.beds||[]).map(b=>[b.id,b]))
  return (view?.episodes||[]).map(e=>({...e,room:e.bed?beds.get(e.bed)?.roomId:undefined}))
    .sort((a,b)=>String(a.departmentId).localeCompare(String(b.departmentId))||String(a.id).localeCompare(String(b.id)))
}
export function journalText(entry) {
  const what=actionNames[entry.action]||entry.action
  if(entry.action==='import') return `${what} ${entry.importId}: +${entry.added??0}, изменено ${entry.updated??0} · ${Object.entries(entry.byDepartment||{}).map(([d,n])=>d+' '+n).join(', ')}`
  const where=entry.action==='placement_transfer'?`${entry.from} → ${entry.to}`:entry.bed
  return `${what} ${entry.episodeId} · ${where}${entry.staffId?' · '+entry.staffId:''}`
}
export function exportFile(view) {
  return new Blob([JSON.stringify(view,null,2)],{type:'application/json'})
}
