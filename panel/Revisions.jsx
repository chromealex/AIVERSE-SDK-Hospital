import React,{useEffect,useState} from 'react'
import {StudioButton as B,StudioSelect as Select} from 'studio-ui'
import {comparePlans,equalPlan,mergePlans} from './revisions.js'
const labels={added:'Добавлено',removed:'Удалено',changed:'Изменено'}
function Delta({before,after}) {
  const rows=comparePlans(before,after)
  return <section className="hf-extra">
    <small>Добавлено: {rows.filter(r=>r.kind==='added').length} · Удалено: {rows.filter(r=>r.kind==='removed').length} · Изменено: {rows.filter(r=>r.kind==='changed').length}</small>
    <div className="hf-revision-delta">{rows.slice(0,100).map((r,i)=><div key={i}><strong>{r.code}</strong> · {labels[r.kind]} {r.fields.length>0&&<small>({r.fields.join(', ')})</small>}</div>)}</div>
    {!rows.length&&<p>Нет изменений</p>}
    {rows.length>100&&<small>Показаны первые 100 изменений</small>}
  </section>
}
export function Revisions({api,role,local,base,baseRevision,close,adopt}) {
  const [list,setList]=useState(null),[remote,setRemote]=useState(null),[record,setRecord]=useState(null),
    [pending,busy]=useState(false),[error,setError]=useState(''),[choices,setChoices]=useState({}),
    [confirm,setConfirm]=useState(''),[notice,setNotice]=useState('')
  const call=(action,args={})=>api({action,role,...args})
  async function refresh() {
    const next=await call('layout_list')
    const latest=next.currentRevision?await call('layout_get',{targetRevision:next.currentRevision}):null
    if(latest&&latest.currentRevision!==next.currentRevision) throw Error('План изменился при чтении — обновите список')
    setList(next)
    setRemote(latest?.record||null)
    setRecord(null)
    setChoices({})
    setConfirm('')
  }
  async function act(fn) {
    if(pending)return
    busy(true);setError('');setNotice('')
    try{await fn()}catch(e){setError(e.message)}finally{busy(false)}
  }
  useEffect(()=>{act(refresh)},[])
  const stale=list&&list.currentRevision!==baseRevision
  const dirty=!equalPlan(local,base)
  const merge=stale&&remote?mergePlans(base,local,remote.plan,choices):null
  return <div className="hf-backdrop" onClick={()=>!pending&&close()}>
    <section role="dialog" aria-label="Ревизии планировки" onClick={e=>e.stopPropagation()} className="hf-revisions">
      <div className="hf-row"><h2>Ревизии планировки</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      {error&&<p role="alert">{error}</p>}
      {notice&&<p role="status">{notice}</p>}
      <B disabled={pending} onClick={()=>act(refresh)}>Обновить список</B>
      {list&&<>
        <p>Локальная база: {baseRevision||'—'} · Сохранено: {list.currentRevision||'—'} · Опубликовано: {list.publishedRevision||'—'}</p>
        {stale&&<section className="hf-extra">
          <h3>Конфликт редактирования</h3>
          <p>Другой редактор сохранил изменения. Ваш план не перезаписан.</p>
          {remote&&base&&<>
            <Delta before={base} after={remote.plan}/>
            {merge?.conflicts.map(c=><label key={c.key}>{c.label}
              <Select value={choices[c.key]||''} onChange={e=>setChoices({...choices,[c.key]:e.target.value})}>
                <option value="">Выберите версию</option><option value="local">Моя версия</option><option value="remote">Сохранённая версия</option>
              </Select>
              <details><summary>Сравнить значения</summary><pre>{JSON.stringify({local:c.local??null,remote:c.remote??null},null,2)}</pre></details>
            </label>)}
            <B disabled={pending||!merge?.plan} onClick={()=>adopt(remote,merge.plan)}>Объединить в черновик</B>
            <small>После объединения проверьте ошибки и явно сохраните черновик.</small>
          </>}
          {remote&&!base&&<small>Нет общей сохранённой базы. Автоматическое объединение недоступно.</small>}
          {remote&&<B disabled={pending} onClick={()=>confirm==='remote'?adopt(remote,remote.plan):setConfirm('remote')}>{confirm==='remote'?'Подтвердить потерю локальных изменений':'Открыть сохранённую версию'}</B>}
        </section>}
        <B disabled={pending||stale||dirty||!remote||role==='observer'} onClick={()=>act(async()=>{
          await call('layout_publish',{revision:list.currentRevision,publishedRevision:list.publishedRevision})
          await refresh();setNotice('Ревизия опубликована локально')
        })}>Опубликовать сохранённую ревизию</B>
        {dirty&&!stale&&<small>Перед публикацией сохраните текущие изменения.</small>}
        <h3>История</h3>
        <div className="hf-revision-list">{list.revisions.map(r=><B key={r.revision} aria-pressed={record?.revision===r.revision} disabled={pending} onClick={()=>act(async()=>{
          const result=await call('layout_get',{targetRevision:r.revision});setRecord(result.record);setConfirm('')
        })}>#{r.revision} · {r.reason}{r.revision===list.publishedRevision?' · опубликована':''}{r.restoredFrom?' · из #'+r.restoredFrom:''}</B>)}</div>
        {list.nextBeforeRevision&&<B disabled={pending} onClick={()=>act(async()=>{
          const next=await call('layout_list',{beforeRevision:list.nextBeforeRevision})
          if(next.currentRevision!==list.currentRevision)throw Error('История изменилась — обновите список')
          setList({...next,revisions:[...list.revisions,...next.revisions]})
        })}>Более ранние ревизии</B>}
        {record&&<>
          <h3>Ревизия #{record.revision} → текущий черновик</h3>
          <Delta before={record.plan} after={local}/>
          <B disabled={pending||stale||dirty||record.revision===list.currentRevision||role==='observer'} onClick={()=>{
            if(confirm!=='restore'){setConfirm('restore');return}
            act(async()=>{
              const result=await call('layout_restore',{revision:list.currentRevision,targetRevision:record.revision})
              adopt(result.draft,result.draft.plan)
            })
          }}>{confirm==='restore'?'Подтвердить откат новой ревизией':'Восстановить ревизию'}</B>
          {dirty&&<small>Сохраните изменения перед откатом.</small>}
        </>}
      </>}
    </section>
  </div>
}
