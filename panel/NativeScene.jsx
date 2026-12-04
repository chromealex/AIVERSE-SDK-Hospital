import React,{useEffect,useState} from 'react'
import {StudioButton as B} from 'studio-ui'
import {equalPlan} from './revisions.js'

export function NativeScene({api,role,building,level,plan,saved,revision,selected}) {
  const [status,setStatus]=useState(null),[error,setError]=useState('')
  const [open,setOpen]=useState(false)
  const [verified,setVerified]=useState(null),[checking,setChecking]=useState(false)
  const dirty=!equalPlan(plan,saved)
  useEffect(()=>{
    if(!open)return
    let active=true, running=false
    async function read(){
      if(running)return
      running=true
      try{
        const next=await api({action:'layout_scene_status',role,building,level,id:selected||undefined})
        if(active){setStatus(next);setError('')}
      }catch(e){if(active){setStatus(null);setError(e.message)}}
      finally{running=false}
    }
    setStatus(null);setError('')
    read()
    const timer=setInterval(read,2000)
    return()=>{active=false;clearInterval(timer)}
  },[api,role,building,level,revision,open,selected])
  const scope=JSON.stringify([building,level,revision])
  async function verify(){
    setChecking(true)
    setVerified(null)
    try{
      const next=await api({action:'layout_scene_status',role,building,level,id:selected||undefined,verify:true})
      setVerified({scope,ok:!!next.ready&&!!next.integrityChecked&&next.revision===revision})
    }catch{setVerified({scope,ok:false})}
    finally{setChecking(false)}
  }
  const ready=status?.ready&&status.revision===revision&&!dirty
  return <details className="hf-occupancy" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>Нативная 3D-сцена</summary>
    <div className="hf-extra">
      <small>Корпус {building} · этаж {level} · ревизия {revision||'—'}</small>
      {dirty?<p>Сначала сохраните изменения. Сцена не соответствует текущему черновику.</p>:
       ready?<><strong>Экспорт готов · {status.entities} объектов</strong><small>Откройте проект в отдельном окне AIVERSE Studio:</small><code className="hf-native-path">{status.projectFile}</code>
         <B onClick={()=>navigator.clipboard?.writeText(status.projectFile).catch(()=>{})}>Копировать относительный путь</B>
         <B disabled={checking} onClick={verify}>{checking?'Проверка файлов…':'Проверить SHA-256 файлов'}</B>
         {verified?.scope===scope&&<small role="status">{verified.ok?'Контрольные суммы совпали':'Проверка целостности не пройдена'}</small>}
         {status.selectedEntityIds?.length>0&&<><small>Нативные ID выбранного объекта</small>{status.selectedEntityIds.map(id=><code key={id} className="hf-native-path">{id}</code>)}</>}</>:
       <p>Нет актуального экспорта этого этажа. Запустите локальный sync_scene.py; после завершения статус обновится.</p>}
      {error&&<small role="alert">Не удалось проверить экспорт</small>}
      {status?.revision!==undefined&&status.revision!==revision&&<small>Сохранённая ревизия изменилась в другом окне.</small>}
      <small>Экспорт использует настоящие GLB и рендер AIVERSE. Встроенный живой viewport пока не доступен.</small>
    </div>
  </details>
}
