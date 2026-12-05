import React,{useEffect,useRef,useState} from 'react'
import {StudioButton as B,StudioInput as Input,StudioSelect as Select} from 'studio-ui'
import {roleNames,parseRecords,viewerArgs,freeBeds,episodeRows,journalText,exportFile} from './registry.js'

// H03 · registry of synthetic staff and episodes, placements in beds and role views.
// The native service filters every reply by the chosen view; this dialog only displays it.
export function Registry({api,role,close}) {
  const [viewer,setViewer]=useState({role:role==='observer'?'observer':'coordinator',staffId:''}),
    [view,setView]=useState(null),[journal,setJournal]=useState([]),[nurses,setNurses]=useState([]),
    [pending,busy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),
    [importId,setImportId]=useState(''),[records,setRecords]=useState(''),[target,setTarget]=useState({})
  const seq=useRef(0)
  const args=viewerArgs(viewer)
  const call=(action,extra={})=>api({action,...args,...extra})
  async function refresh(full) {
    const reply=await call('registry_read',!full&&view?{sinceRegistryRevision:view.revision,
      sinceOccupancyRevision:view.occupancyRevision,sinceDraftRevision:view.draftRevision}:{})
    if(!reply.unchanged) setView(reply)
    const history=await call('registry_history')
    setJournal(history.journal.slice(-50).reverse())
    if(viewer.role!=='nurse') setNurses((reply.unchanged?view:reply)?.staff?.filter(s=>s.role==='nurse')||nurses)
  }
  async function act(fn,done) {
    if(pending)return
    busy(true);setError('');setNotice('')
    try{await fn();if(done)setNotice(done)}catch(e){setError(e.message)}finally{busy(false)}
  }
  useEffect(()=>{setView(null);act(()=>refresh(true))},[viewer.role,viewer.staffId])
  useEffect(()=>{
    const timer=setInterval(()=>{if(!pending)refresh(false).catch(e=>setError(e.message))},2000)
    return ()=>clearInterval(timer)
  },[view,pending,viewer.role,viewer.staffId])
  const writable=viewer.role!=='observer'&&role!=='observer'
  const place=(action,extra)=>act(async()=>{
    const reply=await call(action,{revision:view.draftRevision,occupancyRevision:view.occupancyRevision,
      commandId:`${action}-${Date.now()}-${++seq.current}`,...extra})
    setView(reply);setTarget({})
    await refresh(true)
  },'Сохранено')
  const rows=episodeRows(view)
  return <div className="hf-backdrop" onClick={()=>!pending&&close()}>
    <section role="dialog" aria-label="Регистр и размещение" onClick={e=>e.stopPropagation()} className="hf-revisions hf-registry">
      <div className="hf-row"><h2>Регистр и размещение</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      <small>Только вымышленные записи. Фильтр роли применяет сервис: чтение, обновления, журнал и экспорт.</small>
      {error&&<p role="alert">{error}</p>}
      {notice&&<p role="status">{notice}</p>}
      <label>Просмотр как
        <Select value={viewer.role==='nurse'?'nurse:'+viewer.staffId:viewer.role} onChange={e=>{
          const v=e.target.value
          setViewer(v.startsWith('nurse:')?{role:'nurse',staffId:v.slice(6)}:{role:v,staffId:''})
        }}>
          {role!=='observer'&&<option value="coordinator">{roleNames.coordinator}</option>}
          <option value="observer">{roleNames.observer}</option>
          {nurses.map(s=><option key={s.id} value={'nurse:'+s.id}>{roleNames.nurse} · {s.name} · {s.departmentId}</option>)}
        </Select>
      </label>
      {view&&<p>Регистр #{view.revision} · Занятость #{view.occupancyRevision} · План #{view.draftRevision}
        {view.departments&&<> · Отделения: {view.departments.join(', ')}</>}</p>}
      {writable&&viewer.role==='coordinator'&&<details className="hf-extra">
        <summary>Импорт сотрудников и эпизодов</summary>
        <label>ID импорта<Input value={importId} onChange={e=>setImportId(e.target.value)}/></label>
        <label>Записи (JSON или строки «staff;N-17;Dana Reed;D1;nurse», «episode;EP-1;John Carter;D1»)
          <textarea rows={5} value={records} onChange={e=>setRecords(e.target.value)}/></label>
        <B disabled={pending||!importId.trim()} onClick={()=>act(async()=>{
          const reply=await call('registry_import',{importId:importId.trim(),records:parseRecords(records)})
          setNotice(reply.duplicate?'Импорт уже выполнен — изменений нет':`Добавлено ${reply.added}, изменено ${reply.updated}`)
          await refresh(true)
        })}>Импортировать</B>
        <small>Повтор того же ID с теми же записями ничего не меняет; с другими — конфликт.</small>
      </details>}
      <h3>Эпизоды</h3>
      <div className="hf-revision-list">{rows.map(e=><div key={e.id} className="hf-row">
        <span><strong>{e.id}</strong> · {e.name} · {e.departmentId}{e.bed?` · ${e.bed} (${e.room||'—'})`:' · не размещён'}</span>
        {writable&&<>
          <Select value={target[e.id]||''} onChange={x=>setTarget({...target,[e.id]:x.target.value})}>
            <option value="">Свободная койка</option>
            {freeBeds(view).map(b=><option key={b.id} value={b.id}>{b.id} · {b.roomId} · {b.departmentId}</option>)}
          </Select>
          {!e.bed&&<B disabled={pending||!target[e.id]} onClick={()=>place('placement_admit',{episodeId:e.id,bed:target[e.id]})}>Разместить</B>}
          {e.bed&&<B disabled={pending||!target[e.id]} onClick={()=>place('placement_transfer',{episodeId:e.id,from:e.bed,to:target[e.id]})}>Перевести</B>}
          {e.bed&&<B disabled={pending} onClick={()=>place('placement_release',{episodeId:e.id,bed:e.bed})}>Выписать</B>}
        </>}
      </div>)}</div>
      {view&&!rows.length&&<p>Нет эпизодов в доступных отделениях</p>}
      <small>Выход браслета из палаты не освобождает койку: только перевод или выписка.</small>
      <h3>Журнал</h3>
      <div className="hf-revision-delta">{journal.map(e=><div key={e.seq}>#{e.seq} · {journalText(e)}</div>)}</div>
      <B disabled={pending||!view} onClick={()=>act(async()=>{
        const data=await call('registry_export')
        const a=document.createElement('a')
        a.href=URL.createObjectURL(exportFile(data))
        a.download=`registry-${viewer.role}${viewer.staffId?'-'+viewer.staffId:''}.json`
        a.click()
        setTimeout(()=>URL.revokeObjectURL(a.href),1000)
      },'Экспорт сохранён')}>Экспорт с фильтром роли</B>
    </section>
  </div>
}
