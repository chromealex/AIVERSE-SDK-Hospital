import React,{useState,useRef} from 'react'
import {StudioButton as B} from 'studio-ui'
import {importBimCampus} from './bimCampus.js'

export function BimImport({api,role,adopt}) {
  const [preview,setPreview]=useState(null),[issues,setIssues]=useState([]),[error,setError]=useState('')
  const [pending,setPending]=useState(false),[confirmed,setConfirmed]=useState(false)
  const input=useRef(null)
  const allowed=role==='tester'||role==='coordinator'
  async function load(file) {
    if(!file||pending)return
    setPending(true);setError('');setPreview(null);setIssues([]);setConfirmed(false)
    try {
      if(file.size>8*1024*1024)throw new Error('BIM JSON больше 8 МиБ')
      const next=importBimCampus(JSON.parse(await file.text()))
      if(new TextEncoder().encode(JSON.stringify(next.plan)).length>3*1024*1024)throw new Error('План больше 3 МиБ')
      const validated=await api({action:'validate',role,source:'demo',plan:next.plan})
      if(!Array.isArray(validated.issues))throw new Error('Не получена диагностика плана')
      setIssues(validated.issues);setPreview(next)
    } catch(e){setError(e.message)}
    finally{setPending(false)}
  }
  if(!allowed)return null
  return <section aria-label="Импорт BIM">
    <h3>Импорт IFC / BIM</h3>
    <p>Выберите нейтральный AIVERSE BIM JSON, полученный офлайн-конвертером IFC. Только вымышленные данные. Исходный IFC напрямую пока не читается.</p>
    <input ref={input} type="file" accept=".json,application/json" hidden onChange={e=>{const f=e.target.files?.[0];e.target.value='';load(f)}}/>
    <B disabled={pending} onClick={()=>input.current?.click()}>{pending?'Проверка…':'Выбрать BIM JSON'}</B>
    {error&&<p role="alert">{error}</p>}
    {preview&&<div className="hf-revision-delta">
      <p>Корпусов: {preview.buildingCount} · этажей: {preview.levelCount} · помещений: {preview.roomCount} · дверей: {preview.doorCount} · вертикальных связей: {preview.verticalConnectorCount}</p>
      <details><summary>Корпуса и отметки этажей</summary>
        {preview.plan.buildings.map(b=><div key={b.id}><strong>{b.name}</strong>
          {preview.plan.levels.filter(l=>l.building===b.id).map(l=><p key={l.level}>{l.ifcName} · {(l.elevationCm/100).toFixed(2)} м от начала кампуса</p>)}
        </div>)}
      </details>
      {preview.stairDimensionEvidence.length>0&&<details><summary>Размеры лестничных маршей из атрибутов IFC ({preview.stairDimensionEvidence.length})</summary>
        <p>Справочные данные исходного IFC, согласованные с отметками этажей. Не проверены по геометрии, не сохраняются в план и не разрешают 3D-экспорт.</p>
        {preview.stairDimensionEvidence.slice(0,100).map(d=><p key={d.id}>{d.id}: подступенков {d.risers}, проступей {d.treads}; высота {(d.riserHeightM*100).toFixed(2)} см, глубина {(d.treadLengthM*100).toFixed(2)} см</p>)}
        {preview.stairDimensionEvidence.length>100&&<small>Показаны первые 100 маршей.</small>}
      </details>}
      {preview.stairGeometryEvidence.length>0&&<details><summary>Профили лестничных маршей IFC ({preview.stairGeometryEvidence.length})</summary>
        <p>Проверенный на согласованность исходный профиль. Не подтверждает свободное пространство, перекрытия, ограждения или доступность. Не сохраняется в план.</p>
        {preview.stairGeometryEvidence.slice(0,100).map(d=><div key={d.id}>
          <p>{d.id}: ширина {d.widthM.toFixed(2)} м · длина {d.runM.toFixed(2)} м · подъём {d.riseM.toFixed(2)} м · {d.sign>0?'+':'−'}{d.axis}</p>
          <svg width="280" height="100" style={{maxWidth:'100%'}} viewBox={[-.02*d.runM,-.02*d.riseM,1.04*d.runM,1.04*d.riseM].join(' ')} role="img" aria-label="Боковой профиль лестничного марша IFC">
            <polygon points={d.profile.map(p=>p[0]+','+(d.riseM-p[1])).join(' ')} fill="currentColor" fillOpacity=".22" stroke="currentColor" strokeWidth="1" vectorEffect="non-scaling-stroke"/>
          </svg>
        </div>)}
        {preview.stairGeometryEvidence.length>100&&<small>Показаны первые 100 профилей.</small>}
      </details>}
      {preview.slabOpeningEvidence.length>0&&<details><summary>Сквозные отверстия перекрытий IFC ({preview.slabOpeningEvidence.length})</summary>
        <p>Справочные размеры проёмов. Связь с лестницей, свободное пространство и несущая конструкция не подтверждены. Отверстия не сохраняются в план и не вырезаются при экспорте.</p>
        {preview.slabOpeningEvidence.slice(0,100).map(d=><p key={d.id}>{d.id} · плита {d.slabId} · этаж {d.storey}: {d.widthM.toFixed(2)} × {d.depthM.toFixed(2)} м · толщина плиты {d.thicknessM.toFixed(2)} м</p>)}
        {preview.slabOpeningEvidence.length>100&&<small>Показаны первые 100 отверстий.</small>}
      </details>}
      {preview.stairVoidEvidence.length>0&&<details><summary>Геометрические совпадения лестниц и отверстий ({preview.stairVoidEvidence.length})</summary>
        <p>Кандидаты по геометрии, не явная семантическая связь IFC. Не подтверждают высоту прохода или доступность. Не сохраняются в план и не разрешают экспорт.</p>
        {preview.stairVoidEvidence.slice(0,100).map(d=><p key={d.connectorId}>{d.connectorId} → {d.openingId} · плита {d.slabId} · этаж {d.storey}</p>)}
        {preview.stairVoidEvidence.length>100&&<small>Показаны первые 100 совпадений.</small>}
      </details>}
      {preview.stairPartEvidence.length>0&&<details><summary>Явные детали лестниц IFC ({preview.stairPartEvidence.length})</summary>
        <p>Прямоугольные и ориентированные исходные детали, не полная сборка лестницы. Не подтверждают безопасность и не разрешают экспорт.</p>
        {preview.stairPartEvidence.slice(0,100).map(d=><p key={d.id}>{({landing:'Площадка',handrail:'Поручень',guardrail:'Ограждение',balustrade:'Балюстрада',post:'Стойка'})[d.kind]} {d.id} · лестница {d.connectorId}{d.flightId?` · марш ${d.flightId}`:''}{d.railId?` · ограждение ${d.railId}`:''}: {d.widthM.toFixed(2)} × {d.depthM.toFixed(2)} × {d.heightM.toFixed(2)} м{d.oriented?' (локальные размеры)':''}{Number.isFinite(d.inclinationDeg)?` · наклон ${d.inclinationDeg.toFixed(1)}°`:''}</p>)}
        {preview.stairPartEvidence.length>100&&<small>Показаны первые 100 деталей.</small>}
      </details>}
      <p>Пропущено/диагностика IFC: {preview.diagnostics.length} · замечания Hospital: {issues.length}</p>
      {preview.diagnostics.slice(0,100).map((d,i)=><small key={i}>{d.id}: {d.reason}</small>)}
      {issues.slice(0,100).map((d,i)=><small key={i}>{d.id}: {d.message}</small>)}
      {(preview.diagnostics.length>100||issues.length>100)&&<small>Показаны первые 100 записей каждого типа.</small>}
      <small>Все комнаты требуют назначения. Отметки этажей используются при экспорте кампуса; высоты стен и верхнего перекрытия пока условные. Лестницы и лифты импортируются как явные связи площадок без точной 3D-геометрии. Импортированные лифты недоступны для каталок до проверки размеров. Нативный экспорт этажей с такими площадками пока заблокирован. Проходы через зазоры требуют явной связи двух IFC-пространств. Стены произвольной формы и оборудование не импортируются. Нативный экспорт реконструирует прямоугольный простенок и открытый проём; сложные сочетания отклоняются. Полная IFC-геометрия стены и створки не импортируется.</small>
      <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Заменить только текущий несохранённый план, включая возможные несохранённые правки. Сохранённая и опубликованная планировки пока не изменятся.</label>
      <B disabled={!confirmed||pending} onClick={()=>{if(!adopt(preview.plan))setError('Импорт отклонён: проверьте занятые койки и состояние проекта')}}>Открыть черновик</B>
    </div>}
  </section>
}
