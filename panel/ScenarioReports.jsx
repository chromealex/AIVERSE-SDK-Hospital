import React,{useEffect,useRef,useState} from 'react'
import {StudioButton as B,StudioSelect as Select} from 'studio-ui'
import {archiveRequest,reportComparable,reportDiff,reportMetrics} from './scenarioReports.js'

const fmt=(v,unit='')=>v==null?'—':Number(v).toLocaleString('ru-RU',{maximumFractionDigits:2})+unit
const names={process_scenario_compare:'What-If',process_layout_compare:'What-If · планировка',process_optimize:'Оптимизатор',process_layout_optimize:'Оптимизатор · планировка'}
export function ScenarioReports({api,role,completed,visible}) {
  const [list,setList]=useState([]),[leftId,setLeftId]=useState(''),[rightId,setRightId]=useState('')
  const [left,setLeft]=useState(null),[right,setRight]=useState(null),[pending,setPending]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
  const [exportText,setExportText]=useState(''),[deleteId,setDeleteId]=useState('')
  const alive=useRef(true),busy=useRef(false)
  const call=args=>api({...args,role,source:'demo'})
  async function refresh(){const r=await call({action:'scenario_report_list'});if(alive.current)setList(r.reports)}
  async function run(fn){
    if(busy.current)return
    busy.current=true;setPending(true);setError('');setNotice('')
    try{await fn()}catch(e){if(alive.current)setError(e.message)}
    finally{busy.current=false;if(alive.current)setPending(false)}
  }
  useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[])
  useEffect(()=>{if(visible)run(refresh)},[visible,role])
  async function select(id,side){
    const setter=side==='left'?setLeft:setRight, setId=side==='left'?setLeftId:setRightId
    setId(id);setter(null);setExportText('');setDeleteId('')
    if(id)await run(async()=>{const r=await call({action:'scenario_report_get',reportId:id});if(alive.current)setter(r)})
  }
  function exportReport(report){
    const json=JSON.stringify(report,null,2);setExportText(json)
  }
  function download(){
    const blob=new Blob([exportText],{type:'application/json'}),url=URL.createObjectURL(blob)
    const a=document.createElement('a');a.href=url;a.download='hospital-scenario-report.json';a.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  const options=list.map(r=><option key={r.id} value={r.id}>{r.savedAt} · {names[r.action]||r.action} · {r.id.slice(0,8)}</option>)
  return <section className="hf-cc-section" aria-label="Архив отчётов">
    <h3>Архив синтетических отчётов</h3>
    <small>До 32 отчётов, 8 МиБ на проект. Сохранение повторяет последний успешно выполненный запрос на сервере; если ревизии маршрутов устарели, расчёт отклоняется. Рабочие данные не меняются.</small>
    <div className="hf-row">
      <B disabled={pending||!completed} onClick={()=>run(async()=>{
        const saved=await api(archiveRequest(role,completed));if(!alive.current)return
        await refresh();setLeftId(saved.id);setLeft(saved);setNotice('Отчёт сохранён');setExportText('')
      })}>Сохранить последний расчёт</B>
      <B disabled={pending} onClick={()=>run(refresh)}>Обновить архив</B>
    </div>
    {completed&&<small>Последний расчёт: {names[completed.request.action]} · не применён к рабочим данным.</small>}
    {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <div className="hf-row">
      <label>Отчёт A<Select disabled={pending} value={leftId} onChange={e=>select(e.target.value,'left')}><option value="">Выбрать…</option>{options}</Select></label>
      <label>Отчёт B<Select disabled={pending} value={rightId} onChange={e=>select(e.target.value,'right')}><option value="">Выбрать…</option>{options}</Select></label>
    </div>
    {[left,right].map((r,i)=>r&&<div key={i} className="hf-cc-section"><h4>Отчёт {i?'B':'A'} · {names[r.action]}</h4>
      <small>{r.savedAt} · модель {r.modelFingerprint?.slice(0,12)||'не указана'} · {r.result.publishedRevision!=null?'План '+r.result.publishedRevision+' / маршруты '+r.result.flowRevision:'Абстрактный сценарий'}</small>
      {reportMetrics(r).map(m=><p key={m.key}>{m.label}: {fmt(m.value,m.unit)}</p>)}
      <div className="hf-row"><B disabled={pending} onClick={()=>exportReport(r)}>JSON-экспорт</B>
        <B disabled={pending} onClick={()=>setDeleteId(r.id)}>Удалить…</B></div>
      {deleteId===r.id&&<div className="hf-row"><small>Удалить сохранённый отчёт?</small><B disabled={pending} onClick={()=>run(async()=>{
        await call({action:'scenario_report_delete',reportId:r.id})
        if(!alive.current)return
        if(leftId===r.id){setLeftId('');setLeft(null)}if(rightId===r.id){setRightId('');setRight(null)}
        setDeleteId('');setExportText('');await refresh()
      })}>Подтвердить</B><B onClick={()=>setDeleteId('')}>Отмена</B></div>}
    </div>)}
    {left&&right&&<div><h4>Сравнение A → B</h4>
      {!reportComparable(left,right)&&<p role="status">Разные исходные условия, ограничения, ревизии или версия модели. Показаны значения отдельно; разница не рассчитывается.</p>}
      <table><thead><tr><th>Показатель</th><th>A</th><th>B</th><th>B − A</th></tr></thead><tbody>
        {reportDiff(left,right).map(m=><tr key={m.key}><td>{m.label}</td><td>{fmt(m.value,m.unit)}</td><td>{fmt(m.right,m.unit)}</td><td>{fmt(m.delta,m.unit)}</td></tr>)}
      </tbody></table>
      <small>Для оптимизатора сравниваются первые ранги, а не вся область поиска. Синтетические результаты не подтверждают клиническую эффективность.</small>
    </div>}
    {exportText&&<div><label>Экспорт JSON (можно выделить и скопировать)<textarea readOnly value={exportText} rows={8} style={{width:'100%'}}/></label>
      <B onClick={download}>Скачать JSON</B></div>}
  </section>
}
