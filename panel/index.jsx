import React, { useState, useRef, useEffect, useLayoutEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { StudioButton as B, StudioInput as Input, StudioSelect as Select, createPanelInput } from 'studio-ui'
import 'studio-ui/ClinicalWorkspace.css'
import 'studio-ui/MedicalFields.css'
import {
  Undo2,
  Redo2,
  Minus,
  Plus,
  LayoutGrid,
  MousePointer2,
  Trash2,
  Copy,
  RotateCw,
  X,
  PanelRight,
  Focus,
  FolderOpen,
  Save,
  Play,
  Pause,
  StepForward,
  Radio,
  ChevronDown,
  Building2,
  Armchair,
  Stethoscope,
  House,
  Search,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Hammer,
  Activity,
} from 'lucide-react'
import {
  item,
  names,
  categories,
  empty,
  preset,
  position,
  placementBox,
  floorLevels,
  floorLabel,
  addFloor,
  removeFloor,
  maxLevel,
  mainBuilding,
  buildingOf,
  buildings,
  departments,
  addBuilding,
  renameBuilding,
  removeBuilding,
  addDepartment,
  renameDepartment,
  removeDepartment,
  loop,
  nearestWall,
  solid,
  line,
  area,
  metres,
  inside,
  boundary,
} from './plan'
import { valley, ocean, hospital100 } from './hospitals'
import { Revisions } from './Revisions.jsx'
import { Registry } from './Registry.jsx'
import { Devices } from './Devices.jsx'
import { Work } from './Work.jsx'
import { Flow } from './Flow.jsx'
import { History } from './History.jsx'
import { BimImport } from './BimImport.jsx'
import { allPortalsValid } from './portalGeometry.js'
import { CommandCenter } from './CommandCenter.jsx'
import { canOpenCommandCenter } from './commandCenter.js'
import { Stock } from './Stock.jsx'
import { Modules } from './Modules.jsx'
import { displayName } from './registry.js'
import { NativeScene } from './NativeScene.jsx'
import { SiteView, SiteInspector, useSiteSummary } from './Site.jsx'
import { rotateBuilding, removeSiteItem, siteBounds, dropSiteItem } from './site.js'
import { bedStatuses,bedRoom,searchObjects,occupiedConflict } from './occupancy.js'
import { findUnderlay,setUnderlay,heightCm,calibrate,importRaster,storeRaster,readRaster } from './underlay.js'
import { Defs, Scene, Thumb, xy, inverse } from './Scene'
import { Controls, Monitor, journalRows } from './Shift'
import './style.css'

const icon = 16
const uid = () => crypto.randomUUID?.() || Date.now() + '-' + Math.random()
function PlanNote({ error, message }) {
  const note = useRef()
  useLayoutEffect(() => {
    const node = note.current
    const board = node.parentElement
    const bounds = board.getBoundingClientRect()
    const { width, height } = node.getBoundingClientRect()
    const labels = [...board.querySelectorAll('.hf-scene [data-plan-label]')].map((el) => el.getBoundingClientRect())
    // Keep dimensions and zone labels readable when the bottom of the plan is selected.
    const middle = (bounds.width - width) / 2
    for (let bottom = 18; bottom + height <= bounds.height - 12; bottom += height + 10) {
      const y = bounds.bottom - bottom - height
      for (const offset of [middle, 12, bounds.width - width - 12]) {
        const x = bounds.left + offset
        if (labels.some((r) => x < r.right + 9 && x + width > r.left - 9 &&
            y < r.bottom + 9 && y + height > r.top - 9)) continue
        node.style.left = offset + width / 2 + 'px'
        node.style.bottom = bottom + 'px'
        return
      }
    }
    node.style.left = ''
    node.style.bottom = ''
  })
  return <div ref={note} className={'hf-note ' + (error ? 'bad' : '')} role="status">{error || message}</div>
}
function Field({ title, val, change, metric = false, locked = false }) {
  const [text, set] = useState('')
  useEffect(() => set(metric ? metres(val) : String(val ?? '')), [val, metric])
  function commit() {
    let value = metric ? Math.round(Number(text.replace(',', '.').replace(/\s*м$/, '')) * 100) : text.trim()
    if ((metric && (!Number.isFinite(value) || value < 5 || value > 5000)) || (!metric && !value)) {
      set(metric ? metres(val) : val)
      return
    }
    if (value !== val && change?.(value) === false) value = val
    set(metric ? metres(value) : value)
  }
  return (
    <label>
      {title}
      <Input
        value={text}
        readOnly={locked}
        onFocus={(e) => e.target.select()}
        onChange={(e) => set(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === 'Enter') e.target.blur()
        }}
      />
    </label>
  )
}
function Inspector({ floorName, obj, ghost, snap, toggle, patch, remove, rotate, copy, issues, focus, departmentList }) {
  const o = placementBox(ghost || obj)
  return (
    <>
      <h2>{names[o?.kind] || floorName}</h2>
      {o && (
        <div className="hf-fields" key={o.id}>
          <Field title="Название" val={o.name} locked={!!ghost} change={(name) => patch({ name })} />
          {o.w > 0 && (
            <Field
              title={line(o) ? 'Длина' : 'Ширина'}
              metric
              val={o.w}
              locked={!!ghost || solid(o)}
              change={(w) => patch({ w })}
            />
          )}
          {o.d > 0 && (
            <Field
              title={line(o) ? 'Длина' : 'Глубина'}
              metric
              val={o.d}
              locked={!!ghost || solid(o)}
              change={(d) => patch({ d })}
            />
          )}
          {o.kind === 'room' && <Field title="Площадь" locked val={area(o)} />}
        </div>
      )}
      <label className="hf-snap">
        Привязка к сетке
        <B role="switch" aria-label="Привязка к сетке" aria-checked={snap} onClick={toggle}>
          <i />
        </B>
      </label>
      {o && !ghost && (
        <div className="hf-fields">
          <Field title="Код" val={o.code} change={(code) => patch({ code })} />
          {o.kind === 'room' && (
            <label>
              Назначение
              <Select value={o.use} onChange={(e) => patch({ use: e.target.value })}>
                <option value="ward">Палата</option>
                <option value="hall">Коридор</option>
                <option value="other">Помещение</option>
              </Select>
            </label>
          )}
          {o.kind === 'room' && (
            <>
              <label>
                Связь между этажами
                <Select disabled={!!o.ifcConnectorId} value={o.connector || ''} onChange={(e) => {
                  const value = e.target.value
                  patch({ connector: value || undefined, connectorId: value ? value + '-1' : undefined })
                }}>
                  <option value="">Нет</option>
                  <option value="lift">Лифт</option>
                  <option value="stairs">Лестница</option>
                </Select>
              </label>
              {o.connector && !o.ifcConnectorId && <Field title="Код связи" val={o.connectorId || o.connector} change={connectorId => patch({ connectorId })} />}
              {o.ifcConnectorId && <small>IFC · {o.connectorId} · {o.ifcLandingCount} площадок. Геометрия и доступность не проверены.</small>}
              <label>
                Отделение
                <Select value={o.departmentId || ''} onChange={e => patch({departmentId:e.target.value || undefined})}>
                  <option value="">Не назначено</option>
                  {departmentList.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                </Select>
              </label>
              <label>
                Переход между корпусами
                <Select value={o.passageId ? 'yes' : ''} onChange={e => patch({passageId:e.target.value ? 'P1' : undefined})}>
                  <option value="">Нет</option>
                  <option value="yes">Переход</option>
                </Select>
              </label>
              {o.passageId && <Field title="Код перехода" val={o.passageId} change={passageId=>patch({passageId})} />}
            </>
          )}
          <div className="hf-row">
            <B aria-label="Повернуть" title="Повернуть · R" onClick={rotate}>
              <RotateCw size={icon} />
            </B>
            <B aria-label="Копировать" title="Копировать" onClick={copy}>
              <Copy size={icon} />
            </B>
            <B aria-label="Удалить" title="Удалить" onClick={remove}>
              <Trash2 size={icon} />
            </B>
          </div>
        </div>
      )}
      {!o && (
        <p>
          Выберите инструмент внизу. Потяните по сетке, чтобы построить комнату или стену. Колесо меняет
          масштаб, средняя кнопка перемещает план.
        </p>
      )}
      {issues.length > 0 && !ghost && (
        <section className="hf-issues">
          <h3>Проверка этажа · {issues.length}</h3>
          {issues.map((e, i) => (
            <B key={i} onClick={() => focus(e)}>
              {e.message}
            </B>
          ))}
        </section>
      )}
    </>
  )
}
const sections = {
  Все: LayoutGrid,
  Строительство: Building2,
  Мебель: Armchair,
  Оборудование: Stethoscope,
  Устройства: Radio,
}
const searchTerms = {
  coffee: 'журнальный стол',
  meeting: 'переговорный стол',
  swivel: 'офисное кресло',
  scanner: 'компьютерный томограф',
  mri: 'магнитно-резонансный томограф',
  treadmill: 'беговая дорожка',
}
function Library({ tool, activate, openPresets, repair }) {
  const [category, setCategory] = useState('Все')
  const [query, setQuery] = useState('')
  const [expanded, expand] = useState(true)
  const list = useRef()
  const [overflow, setOverflow] = useState(false)
  const term = query.trim().toLocaleLowerCase('ru')
  const kinds = term
    ? Object.keys(names).filter(
        (k) => names[k].toLocaleLowerCase('ru').includes(term) || searchTerms[k]?.includes(term),
      )
    : categories[category] || Object.keys(names)
  useLayoutEffect(() => {
    const el = list.current
    if (!el) return
    el.scrollLeft = 0
    const check = () => setOverflow(el.scrollWidth > el.clientWidth + 1)
    const observer = new ResizeObserver(check)
    observer.observe(el)
    check()
    return () => observer.disconnect()
  }, [category, term, expanded])
  useLayoutEffect(() => {
    if (!repair) return
    setCategory('Все')
    setQuery('')
    expand(true)
  }, [repair])
  useLayoutEffect(() => {
    if (!repair || repair.tool !== tool || !expanded) return
    list.current?.querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }, [repair, tool, category, term, expanded])
  function switchTo(k) {
    setCategory(k)
    setQuery('')
    expand(true)
    activate('select')
  }
  function scroll(direction) {
    list.current?.scrollBy({ left: direction * list.current.clientWidth * 0.85, behavior: 'smooth' })
  }
  return (
    <footer className="hf-shelf">
      {expanded && (
        <div className="hf-tray" data-scroll={overflow}>
          <B aria-label="Назад по каталогу" onClick={() => scroll(-1)}>
            <ChevronLeft />
          </B>
          <div className="hf-catalog" ref={list} aria-label="Предметы" role="group">
            {kinds.map((k) => (
              <B
                key={k}
                title={searchTerms[k] || names[k]}
                aria-pressed={tool === k}
                onClick={() => activate(tool === k ? 'select' : k)}
              >
                <span>
                  <Thumb kind={k} />
                </span>
                {names[k]}
              </B>
            ))}
            {!kinds.length && <p role="status">Ничего не найдено</p>}
          </div>
          <B aria-label="Вперёд по каталогу" onClick={() => scroll(1)}>
            <ChevronRight />
          </B>
        </div>
      )}
      <div className="hf-dock">
        <B className="hf-presets" onClick={openPresets} aria-label="Пресеты">
          <House />
          <span>Пресеты</span>
        </B>
        <nav aria-label="Категория">
          {Object.entries(sections).map(([key, Icon]) => (
            <B
              key={key}
              title={key}
              aria-label={key}
              aria-pressed={expanded && !term && category === key}
              onClick={() => switchTo(key)}
            >
              <Icon />
              <span>{key}</span>
            </B>
          ))}
        </nav>
        <label className="hf-search">
          <Search />
          <input
            type="search"
            placeholder="Найти предмет"
            aria-label="Найти предмет"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              expand(true)
              activate('select')
            }}
            onKeyDown={(e) => {
              if (e.key === 'Escape') {
                setQuery('')
                e.target.blur()
              } else if (e.key === 'Enter' && kinds.length === 1) {
                activate(kinds[0])
                e.target.blur()
              }
            }}
          />
        </label>
        <B
          aria-label={expanded ? 'Свернуть каталог' : 'Развернуть каталог'}
          aria-expanded={expanded}
          onClick={() => expand(!expanded)}
        >
          {expanded ? <ChevronDown /> : <ChevronUp />}
        </B>
      </div>
    </footer>
  )
}

function floorOf(plan, level = 1, building = mainBuilding) {
  return { ...plan, items: plan.items.filter((o) => buildingOf(o)===building && (o.level ?? 1) === level) }
}
function Presets({ choose, close, doc, api, role, adoptBim }) {
  const samples = React.useMemo(() => [valley(), ocean(), hospital100()], [])
  return (
    <div className="hf-backdrop" onClick={close}>
      <section role="dialog" aria-label="Пресеты" onClick={(e) => e.stopPropagation()}>
        <div className="hf-row">
          <h2>Новый план</h2>
          <B aria-label="Закрыть" onClick={close}>
            <X size={18} />
          </B>
        </div>
        <p>Откроется редактируемая копия. Сохранённый проект останется доступен до следующей записи.</p>
        <BimImport api={api} role={role} adopt={adoptBim}/>
        <div className="hf-options">
          {[
            [empty(), 'С нуля'],
            [preset(false), 'Палата 204'],
            [preset(true), 'Мини-отделение'],
            [samples[0], 'Valley · вся больница'],
            [samples[1], 'Ocean · блок B'],
            [samples[2], 'Учебная больница · 100 коек'],
            [doc.template, 'Мой шаблон'],
            [doc.draft?.plan, 'Открыть сохранённый'],
          ].map(
            ([p, label], i) =>
              p && (
                <B key={label} onClick={() => choose(p)}>
                  <Scene mini plan={floorOf(p)} cam={fit(floorOf(p), 1.46, true)} />
                  <strong>{label}</strong>
                  <small>
                    Комнат · {p.items.filter((o) => o.kind === 'room').length}　 Коек ·{' '}
                    {p.items.filter((o) => o.kind === 'bed').length}
                  </small>
                  <small>
                    {i === 0
                      ? 'Строительство'
                      : i < 3
                        ? 'Вызов и потеря связи'
                        : i === 3
                          ? 'Два уровня · главный вход и ER'
                          : i === 4
                            ? '12 одноместных палат'
                            : i === 5 ? '5 этажей · 50 палат' : 'Редактирование'}
                  </small>
                </B>
              ),
          )}
        </div>
      </section>
    </div>
  )
}
function fit(plan, ratio, mini = false) {
  const items = plan.items,
    wide = items.some((o) => o.code === 'R205')
  if (!items.length) return { x: -450, y: -300, w: 1500, h: 1500 / ratio }
  const points = items.flatMap((o) => [
    xy(o.x, o.y, 196),
    xy(o.x + o.w, o.y, 196),
    xy(o.x, o.y + o.d),
    xy(o.x + o.w, o.y + o.d),
  ])
  const xs = points.map((p) => p[0]),
    ys = points.map((p) => p[1])
  const building = wide && !mini && Math.min(...xs) > -1
  const large = items.length > 75
  const l = Math.min(...xs) - (large ? 320 : building ? 480 : 75),
    r = Math.max(...xs) + (large ? 200 : building ? 8 : 54),
    t = Math.min(...ys) - (large ? 580 : building ? 15 : 36),
    b = Math.max(...ys) + (large ? 340 : building ? 8 : 35)
  const w = Math.max(r - l, (b - t) * ratio),
    h = w / ratio
  return { x: (l + r - w) / 2, y: (t + b - h) / 2, w, h }
}
function ObjectSearch({plan,close,choose}) {
  const [query,setQuery]=useState('')
  const results=React.useMemo(()=>searchObjects(plan,query),[plan,query])
  return <div className="hf-backdrop" onClick={close}>
    <section role="dialog" aria-label="Поиск по больнице" onClick={e=>e.stopPropagation()}>
      <div className="hf-row"><h2>Поиск по больнице</h2><B aria-label="Закрыть поиск" onClick={close}><X size={18}/></B></div>
      <Input autoFocus aria-label="Код или название" placeholder="Код, название, корпус, отделение" value={query} onChange={e=>setQuery(e.target.value)}/>
      <div className="hf-extra hf-search-results">
        {results.map(({object:o,location})=><B key={o.id} onClick={()=>choose(o)}><span>{o.code} · {o.name}</span><small>{location}</small></B>)}
        {query.trim()&&!results.length&&<p>Ничего не найдено</p>}
        {results.length===50&&<small>Показано до 50 результатов — уточните запрос</small>}
      </div>
    </section>
  </div>
}
function OccupancyPanel({data,selected,plan,disabled,change,refresh}) {
  const summary=data?.summary
  const bed=plan.items.find(o=>o.id===selected&&o.kind==='bed')
  const entry=bed && data?.beds && Object.hasOwn(data.beds,bed.id) ? data.beds[bed.id] : null
  const eligible=entry?.eligible && bedRoom(plan,bed)?.id===entry.roomId
  return <details className="hf-occupancy" data-occupancy-revision={data?.revision} data-draft-revision={data?.draftRevision}>
    <summary>Койки · {summary?.total ?? '—'}</summary>
    <div className="hf-extra">
      <small>Занятость сохранённого плана</small>
      {summary ? <>
        <strong>{summary.percentTenths==null?'—':(summary.percentTenths/10).toLocaleString('ru-RU',{maximumFractionDigits:1})+' %'}</strong>
        <span>Занято: {summary.occupied} · Свободно: {summary.free}</span>
        <span>Закрыто: {summary.closed} · Неизвестно: {summary.unknown}</span>
        <small>Доступный фонд: {summary.capacity}</small>
      </> : <p>Нет актуальных данных</p>}
      {entry?.episode && <span data-episode={entry.episode.id}>Пациент: {entry.episode.id} · {displayName(entry.episode)}</span>}
      {bed && <label>Статус · {bed.code}
        <Select disabled={disabled||!eligible||!!entry?.episode} value={eligible?entry.status:'unknown'} onChange={e=>change(bed.id,e.target.value)}>
          {Object.entries(bedStatuses).map(([k,v])=><option key={k} value={k} disabled={entry?.status==='occupied'&&k!=='occupied'&&k!=='free'}>{v}</option>)}
        </Select>
        {!eligible&&<small>Сначала сохраните размещение койки в палате.</small>}
        {entry?.episode&&<small>Койку занимает эпизод: переведите или выпишите его в «Персонал и пациенты».</small>}
      </label>}
      <B disabled={disabled} onClick={refresh}>Обновить занятость</B>
    </div>
  </details>
}
function App({ api, invoke }) {
  const [level, setLevel] = useState(1)
  const [building, setBuilding] = useState(mainBuilding)
  const [plan, setPlan] = useState(preset(true)),
    [doc, setDoc] = useState({}),
    [shift, mode] = useState(false),
    [chooser, show] = useState(false),
    [tool, pick] = useState('select'),
    [selected, select] = useState(''),
    [ghost, setGhost] = useState(null),
    [snap, toggle] = useState(true),
    [issues, errors] = useState([]),
    [repair, setRepair] = useState(null),
    [msg, notice] = useState(''),
    [inspect, display] = useState(true),
    [speed, rate] = useState(0),
    [pending, setPending] = useState(false),
    [offline, lost] = useState(false),
    [role, as] = useState('tester'),
    [log, setLog] = useState([]),
    [chosenTask, selectTask] = useState(''),
    [latency, setLatency] = useState(0),
    [raster, setRaster] = useState(null),
    [calibration, setCalibration] = useState(null),
    [calibrationDistance, setCalibrationDistance] = useState('10'),
    [searchOpen,setSearchOpen]=useState(false),
    [occupancy,setOccupancy]=useState(null),
    [historyOpen,setHistoryOpen]=useState(false),
    [registryOpen,setRegistryOpen]=useState(false),
    [devicesOpen,setDevicesOpen]=useState(false),
    [workOpen,setWorkOpen]=useState(false),
    [flowOpen,setFlowOpen]=useState(false),
    [historyDayOpen,setHistoryDayOpen]=useState(false),
    [commandCenterOpen,setCommandCenterOpen]=useState(false),
    [stockOpen,setStockOpen]=useState(false),
    [modulesOpen,setModulesOpen]=useState(false),
    [siteMode,setSiteMode]=useState(false),
    [siteSelected,selectSite]=useState(''),
    [siteView,setSiteView]=useState(null),
    [siteDrag,setSiteDrag]=useState(null)
  const ghostRef = useRef(null)
  // Several InputFlow events can arrive in one batch; read the latest ghost, not the last render's.
  function preview(next) {
    ghostRef.current = next
    setGhost(next)
  }
  const svg = useRef(),
    drag = useRef(),
    past = useRef([]),
    future = useRef([]),
    clipboard = useRef(),
    angle = useRef(0),
    busy = useRef(false),
    live = useRef({}),
    draftRevision = useRef(0),
    draftBase = useRef(null),
    timer = useRef(),
    last = useRef(),
    board = useRef(),
    context = useRef(),
    upload = useRef(),
    occupancyTicket=useRef(0),
    occupancyCache=useRef(null),
    occupancyInFlight=useRef(false)
  const [size, resize] = useState([1200, 740]),
    [view, pan] = useState(null)
  const state = shift ? doc.state : null,
    openTasks = Object.values(state?.tasks || {}).filter((t) => t.stage !== 'closed'),
    task = openTasks.find((t) => t.id === chosenTask) || openTasks[0],
    whole = state?.plan || plan,
    buildingList = buildings(whole),
    departmentList = departments(whole,building),
    levels = floorLevels(whole,building),
    multi = levels.length > 1,
    active = floorOf(whole, level,building),
    underlay = !shift ? findUnderlay(plan,building,level) : null,
    ratio = size[0] / size[1],
    base = fit(underlay ? {...active,items:[...active.items,{x:underlay.x,y:underlay.y,w:underlay.widthCm,d:heightCm(underlay)}]} : active, ratio)
  const cam = view ? { ...view, h: view.w / ratio } : base
  const unit = cam.w / size[0],
    obj = active.items.find((o) => o.id === selected),
    error = ghost ? position(ghost, plan.items) : ''
  context.current = {plan,building,level,shift}
  const siteOpen = siteMode && !shift
  const siteData = useSiteSummary(api, plan, siteOpen)
  async function refreshOccupancy() {
    if(busy.current||occupancyInFlight.current) return
    occupancyInFlight.current=true
    const ticket=++occupancyTicket.current
    const previous=occupancyCache.current
    try {
      const result=await api({action:'occupancy_read',role,...(previous?{
        sinceOccupancyRevision:previous.revision,sinceDraftRevision:previous.draftRevision}:{})})
      if(ticket===occupancyTicket.current && !result.unchanged) {
        occupancyCache.current=result
        setOccupancy(result)
      }
    } catch {
      if(ticket===occupancyTicket.current){occupancyCache.current=null;setOccupancy(null)}
    } finally {occupancyInFlight.current=false}
  }
  useEffect(()=>{
    occupancyCache.current=null
    setOccupancy(null)
    refreshOccupancy()
    const timer=setInterval(refreshOccupancy,500)
    return ()=>{++occupancyTicket.current;clearInterval(timer)}
  },[role])
  async function changeBedStatus(id,status) {
    if(busy.current||!occupancy) return
    busy.current=true
    setPending(true)
    ++occupancyTicket.current
    try {
      const result=await api({action:'occupancy_set',role,id,status,revision:occupancy.draftRevision,
        occupancyRevision:occupancy.revision,commandId:uid()})
      occupancyCache.current=result
      setOccupancy(result)
    } catch(e) {occupancyCache.current=null;setOccupancy(null);flash(e.message)}
    finally {busy.current=false;setPending(false)}
  }
  const assetId = underlay?.assetId
  useEffect(()=>{
    let current=true
    setRaster(null)
    if(assetId) readRaster(api,underlay).then(data=>{
      if(current) setRaster({assetId,data})
    }).catch(e=>{if(current) flash(e.message)})
    return ()=>{current=false}
  },[assetId])
  async function importUnderlay(file) {
    if (!file || busy.current) return
    const before=context.current
    busy.current=true
    setPending(true)
    try {
      const decoded=await importRaster(file)
      const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
      const ref=await storeRaster(params=>api({...params,role}),id,decoded)
      const now=context.current
      if(now.plan!==before.plan || now.building!==before.building || now.level!==before.level || now.shift) throw Error('План изменился — повторите импорт')
      if(ref.widthCm<1) throw Error('Недопустимые пропорции')
      changeMetadata(setUnderlay(plan,building,level,ref))
      pan(null)
      flash('Подложка импортирована · укажите масштаб')
    } catch(e) {flash(e.message)}
    finally {busy.current=false;setPending(false)}
  }
  function updateUnderlay(patch) {
    if (!underlay) return false
    return changeMetadata(setUnderlay(plan,building,level,{...underlay,...patch}))
  }
  function calibrationClick(e) {
    const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.current.getScreenCTM().inverse())
    const point=inverse(p.x,p.y)
    if(point[0]<underlay.x || point[1]<underlay.y || point[0]>underlay.x+underlay.widthCm || point[1]>underlay.y+heightCm(underlay)) {
      flash('Укажите точку внутри подложки');return
    }
    if(!calibration.points.length) {setCalibration({...calibration,points:[point]});return}
    const next=calibrate(underlay,calibration.points[0],point,calibration.distance)
    if(!next){flash('Не удалось откалибровать · выберите другие точки');setCalibration({...calibration,points:[]});return}
    changeMetadata(setUnderlay(plan,building,level,next))
    pan(null)
    flash('Масштаб подложки установлен')
  }
  function flash(message) {
    notice(message)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => notice(''), 4200)
  }
  async function request(params) {
    const t = performance.now()
    const reply = await api(params)
    setLatency(Math.round(performance.now() - t))
    return reply
  }
  function update(d) {
    live.current = d
    setDoc(d)
  }
  async function read(initial = false, reader = role) {
    if (busy.current) return
    busy.current = true
    setPending(true)
    try {
      const d = await request({ action: 'read', role: reader })
      update(d)
      if (initial && d.draft) {
        choose(d.draft.plan,d.draft)
      }
      if (!initial && !d.state) flash('Сначала запустите смену в окне испытателя')
      if (!initial && d.state) {
        as(reader)
        lost(false)
        if (reader !== role) last.current = null
        setLog(journalRows(d.recent))
        if (doc.run !== d.run) {
          selectTask('')
          last.current = null
        }
        clear()
        pick('select')
        mode(true)
        const restored = d.state.plan.items
        if (!buildings(d.state.plan).some(b=>b.id===building)) changeBuilding(mainBuilding)
        else if (!restored.some((o) => o.id === selected && buildingOf(o)===building && (o.level ?? 1) === level)) {
          select('')
          if (!floorLevels(d.state.plan,building).includes(level)) changeLevel(1)
        }
        flash('Смена восстановлена')
      }
    } catch (e) {
      flash(e.message)
    } finally {
      busy.current = false
      setPending(false)
    }
  }
  useEffect(() => {
    read(true, 'coordinator')
    return () => clearTimeout(timer.current)
  }, [])
  useEffect(() => {
    if (!shift) return
    let active = true
    let timer
    async function follow() {
      const base = live.current
      const valid = () => active && !busy.current && live.current === base
      try {
        if (!valid()) return
        const reply = await api({ action: 'read', role, run: base.run, since: base.seq })
        if (!valid()) return
        if (!reply.unchanged && !reply.state) throw Error('Нет смены')
        lost(false)
        if (reply.unchanged) return
        if (reply.run !== base.run) {
          // Do not advance a replacement run on the previous clock.
          rate(0)
          selectTask('')
          select('')
          setBuilding(mainBuilding)
          setLevel(1)
          pan(null)
          last.current = null
          flash('Открыта новая смена №' + reply.run)
        }
        update(reply)
        setLog(journalRows(reply.recent))
      } catch {
        if (valid()) {
          lost(true)
          rate(0)
        }
      } finally {
        if (active) timer = setTimeout(follow, 600)
      }
    }
    timer = setTimeout(follow, 600)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [shift, role, api])
  useLayoutEffect(() => {
    const ro = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect
      if (width && height) resize([width, height])
    })
    ro.observe(board.current)
    let compact
    const layout = new ResizeObserver(([entry]) => {
      const narrow = entry.contentRect.width <= 740
      if (narrow !== compact) display(!narrow)
      compact = narrow
    })
    layout.observe(board.current.closest('.hf'))
    return () => {
      ro.disconnect()
      layout.disconnect()
    }
  }, [])
  useEffect(() => {
    if (shift) return
    let active = true
    const id = setTimeout(
      () =>
        api({ action: 'validate', plan })
          .then((d) => {
            if (active) errors(d.issues)
          })
          .catch((e) => {
            if (active) flash(e.message)
          }),
      100,
    )
    return () => {
      active = false
      clearTimeout(id)
    }
  }, [plan, shift])
  function clear() {
    clearTimeout(timer.current)
    notice('')
    preview(null)
    drag.current = null
    clipboard.current = null
    angle.current = 0
    setCalibration(null)
  }
  function changeLevel(next) {
    setLevel(next)
    activate('select')
    pan(null)
  }
  function changeBuilding(next) {
    setBuilding(next)
    changeLevel(1)
  }
  function choose(p, saved) {
    const source=saved||(p===doc.draft?.plan?doc.draft:null)
    if(source) {
      draftRevision.current=source.revision
      draftBase.current=source.plan
    }
    setBuilding(mainBuilding)
    setLevel(1)
    setPlan(p)
    mode(false)
    show(false)
    select('')
    clear()
    pan(null)
    pick('select')
    past.current = []
    future.current = []
    errors([])
    rate(0)
  }
  function adoptBim(next) {
    if(busy.current || shift || (role!=='tester'&&role!=='coordinator'))return false
    if(!changeMetadata(next))return false
    setBuilding(mainBuilding);setLevel(1);setSiteMode(false);pan(null);show(false);errors([])
    flash('BIM загружен в несохранённый черновик. Назначьте помещения и проверьте план.')
    return true
  }
  function adoptRevision(remote,merged) {
    if (doc.draft && occupiedConflict(doc.draft.plan,merged,occupancy?.beds)) {
      flash('Изменение затрагивает занятую койку')
      return
    }
    update({...live.current,draft:{revision:remote.revision,plan:remote.plan}})
    choose(merged,remote)
    setHistoryOpen(false)
  }
  function edit(items, id, nextPlan = plan) {
    const next={...nextPlan,items}
    if(!allPortalsValid(items)) {flash('Изменение нарушает исходный дверной проход. Сначала удалите проход.');return false}
    if (doc.draft && occupiedConflict(doc.draft.plan,next,occupancy?.beds)) {
      flash('Занятую койку нельзя удалить или перенести в другую палату')
      return false
    }
    if (!view) pan(cam)
    past.current.push(plan)
    if (past.current.length > 100) past.current.shift()
    future.current = []
    setPlan(next)
    select(id || '')
    clear()
    return true
  }
  function rewind(from, to) {
    if (!from.current.length) return
    const restored=from.current.at(-1)
    if(doc.draft && occupiedConflict(doc.draft.plan,restored,occupancy?.beds)) {
      flash('Изменение затрагивает занятую койку')
      return
    }
    to.current.push(plan)
    from.current.pop()
    if (!buildings(restored).some(b=>b.id===building)) changeBuilding(mainBuilding)
    else if (!floorLevels(restored,building).includes(level)) changeLevel(1)
    setPlan(restored)
    select('')
    clear()
  }
  function createFloor(next) {
    const draft = addFloor(plan, next,building)
    if (!draft) return
    edit(draft.items, '', draft)
    changeLevel(next)
  }
  function deleteFloor() {
    const draft = removeFloor(plan, level,building)
    if (!draft) return
    edit(draft.items, '', draft)
    changeLevel(1)
  }
  function changeMetadata(next) {
    if (!next) return false
    return edit(next.items, selected, next)
  }
  function createBuilding() {
    const next = addBuilding(plan)
    if (next && changeMetadata(next.plan)) changeBuilding(next.id)
  }
  function deleteBuilding() {
    if (changeMetadata(removeBuilding(plan,building))) changeBuilding(mainBuilding)
  }
  function commit(o) {
    const why = position(o, plan.items)
    if (why) {
      flash(why)
      return false
    }
    const items = plan.items.some((a) => a.id === o.id)
      ? plan.items.map((a) => (a.id === o.id ? o : a))
      : [...plan.items, o]
    const closed = o.kind === 'wall' && loop(items)
    if (!edit(closed || items, closed ? closed.at(-1).id : o.id)) return false
    if (o.kind !== 'wall' || closed) pick('select')
    return true
  }
  function patch(values) {
    return obj ? commit({ ...obj, ...values }) : false
  }
  function remove() {
    if (obj) edit(plan.items.filter((q) => q.id !== selected))
  }
  function copy() {
    if (!obj) return
    const o = {
      ...obj,
      ...item(obj.kind, obj.x, obj.y, plan.items),
      w: obj.w,
      d: obj.d,
      angle: obj.angle,
      use: obj.use,
    }
    delete o.connector
    delete o.connectorId
    delete o.ifcConnectorId
    delete o.ifcLandingCount
    delete o.passageId
    delete o.portalDepthCm
    delete o.portalRooms
    delete o.portalHeightCm
    delete o.portalWallHeightCm
    delete o.ifcGlobalId
    delete o.ifcOpeningId
    clear()
    clipboard.current = o
    preview(o)
    pick(o.kind)
  }
  function rotate() {
    if (ghost) {
      angle.current = (angle.current + 1) % 4
      const o = { ...ghost, w: ghost.d, d: ghost.w, angle: (ghost.angle + 1) % 4 }
      preview(o)
      if (clipboard.current) clipboard.current = o
    } else if (obj) patch({ angle: (obj.angle + 1) % 4, w: obj.d, d: obj.w })
  }
  function focusObject(o) {
    activate('select')
    setSearchOpen(false)
    display(true)
    setBuilding(buildingOf(o))
    setLevel(o.level??1)
    select(o.id)
    const [x,y]=xy(o.x+o.w/2,o.y+o.d/2)
    const w=Math.max(500,o.w*2,(o.d+220)*ratio)
    pan({x:x-w/2,y:y-w/ratio*.6,w})
  }
  function focusTask(zone) {
    const room = state.plan.items.find((o) => o.kind === 'room' && o.code === zone)
    if (!room) return
    const floor = room.level ?? 1
    const [x, y] = xy(room.x + room.w / 2, room.y + room.d / 2)
    select(room.id)
    if (
      building !== buildingOf(room) || level !== floor ||
      x < cam.x ||
      x > cam.x + cam.w ||
      y < cam.y ||
      y > cam.y + cam.h ||
      Math.min(room.w, room.d * 0.68) / unit < 80
    ) {
      const w = Math.max(room.w * 1.7, (room.d * 0.68 + 250) * ratio)
      setBuilding(buildingOf(room))
      setLevel(floor)
      pan({ x: x - w / 2, y: y - (w / ratio) * 0.6, w })
    }
  }
  function focus({ id, tool }) {
    const placement = tool && Object.hasOwn(names, tool)
    activate(placement ? tool : 'select')
    if (placement) setRepair({ tool })
    const o = plan.items.find((q) => q.id === id)
    if (!o) return
    setBuilding(buildingOf(o))
    setLevel(o.level ?? 1)
    if (!placement) select(id)
    const [x, y] = xy(o.x + o.w / 2, o.y + o.d / 2)
    pan({ ...cam, x: x - cam.w / 2, y: y - cam.h / 2 })
  }
  function zoom(f, x = cam.x + cam.w / 2, y = cam.y + cam.h / 2) {
    const w = Math.max(260, Math.min(10000, cam.w * f))
    pan({ x: x - ((x - cam.x) * w) / cam.w, y: y - ((y - cam.y) * w) / cam.w, w })
  }
  function point(e) {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.current.getScreenCTM().inverse())
    const [a, b] = inverse(p.x, p.y)
    const fix = (v, key, dim) => {
      if (!snap) return Math.round(v)
      let nearest = Math.round(v / 25) * 25
      for (const q of active.items.filter((q) => q.kind === 'room' || q.kind === 'wall'))
        for (const corner of [q[key], q[key] + q[dim]]) if (Math.abs(corner - v) < 10) nearest = corner
      return nearest
    }
    return { x: fix(a, 'x', 'w') || 0, y: fix(b, 'y', 'd') || 0, a: p.x, b: p.y }
  }
  function start(e) {
    e.preventDefault()
    if (e.button === 2) {
      if (!shift) activate('select')
      return
    }
    if (calibration && !shift && e.button===0 && underlay) {
      calibrationClick(e)
      return
    }
    if (svg.current.hasPointerCapture && e.isTrusted) svg.current.setPointerCapture(e.pointerId)
    if (e.button === 1) {
      drag.current = { pan: true, sx: e.clientX, sy: e.clientY, cam }
      return
    }
    const p = point(e),
      hit = e.target.closest('[data-id]')?.dataset.id,
      edge = e.target.closest('[data-edge]')?.dataset.edge
    if (shift) {
      select(hit || '')
      display(true)
      return
    }
    if (tool === 'select') {
      select(hit || '')
      const o = plan.items.find((o) => o.id === hit)
      if (o) drag.current = { p, o, edge, origin: e.clientX, top: e.clientY }
    } else if ((tool === 'room' || tool === 'wall') && !clipboard.current) drag.current = { p }
    else {
      move(e)
      drag.current = { place: true }
    }
  }
  function move(e) {
    const g = drag.current
    if (g?.pan) {
      pan({ ...g.cam, x: g.cam.x - (e.clientX - g.sx) * unit, y: g.cam.y - (e.clientY - g.sy) * unit })
      return
    }
    if (shift || calibration) return
    const { x, y } = point(e)
    if (g?.o) {
      if (Math.abs(e.clientX - g.origin) + Math.abs(e.clientY - g.top) < 4) return
      const { o, p, edge } = g,
        dx = x - p.x,
        dy = y - p.y
      let next = { ...o, x: o.x + dx, y: o.y + dy }
      if (edge !== undefined && o.kind === 'room') {
        next = {
          ...o,
          ...[{ y: o.y + dy, d: o.d - dy }, { w: o.w + dx }, { d: o.d + dy }, { x: o.x + dx, w: o.w - dx }][
            edge
          ],
        }
      } else if (o.kind === 'door' || o.kind === 'window' || o.kind === 'entrance')
        next = nearestWall(o, active.items, x, y)
      preview(next)
    } else if (tool !== 'select') {
      let q = clipboard.current || item(tool, x, y, plan.items, {...(multi || level !== 1 ? {level} : {}), ...(building!==mainBuilding?{building}:{})})
      if (!clipboard.current && (tool === 'room' || tool === 'wall')) {
        if (!g?.p) return
        const a = g.p
        let w = Math.abs(x - a.x),
          d = Math.abs(y - a.y)
        if (tool === 'wall') {
          if (w >= d) d = 0
          else w = 0
        }
        preview({ ...q, x: w ? Math.min(x, a.x) : a.x, y: d ? Math.min(y, a.y) : a.y, w, d })
      } else if (tool === 'door' || tool === 'window' || tool === 'entrance')
        preview(nearestWall(q, active.items, x, y))
      else {
        if (!clipboard.current && angle.current % 2) q = { ...q, w: q.d, d: q.w }
        preview({
          ...q,
          x: x - Math.round(q.w / 2),
          y: y - Math.round(q.d / 2),
          angle: clipboard.current ? q.angle : angle.current,
        })
      }
    }
  }
  function up() {
    const g = drag.current
    drag.current = null
    const current = ghostRef.current
    if (!g || g.pan || !current) return
    if ((line(current) ? Math.max(current.w, current.d) : Math.min(current.w, current.d)) <= 0) {
      preview(null)
      return
    }
    const why = position(current, plan.items)
    if (why) {
      flash(why)
      if (!g.place) preview(null)
      return
    }
    commit(current)
  }
  function activate(k) {
    clear()
    select('')
    pick(k)
  }
  // Physical input goes through the engine's 2D panel InputFlow (studio.panelInput): the
  // board only forwards device samples; select, drag, pan, zoom, rotate, delete, cancel,
  // undo and redo arrive as resolved events and drive the same editor functions.
  function pointerAt(x, y) {
    const r = board.current.getBoundingClientRect()
    const clientX = r.left + x, clientY = r.top + y
    const target = document.elementFromPoint(clientX, clientY) || board.current
    return { clientX, clientY, button: 0, target, isTrusted: false, pointerId: 0, preventDefault() {} }
  }
  const siteSvg = useRef(), siteDragRef = useRef(null)
  function siteEvents(events) {
    const svgEl = siteSvg.current
    if (!svgEl) return
    const toSite = (e) => {
      const at = pointerAt(e.x, e.y)
      const p = new DOMPoint(at.clientX, at.clientY).matrixTransform(svgEl.getScreenCTM().inverse())
      return { ...at, sx: p.x, sy: p.y, hit: at.target.closest?.('[data-site-id]')?.dataset.siteId || '' }
    }
    const box = siteView || siteBounds(plan, siteData.site)
    let view = box
    for (const e of events) {
      if (e.kind === 'pan') {
        const scale = view.w / (svgEl.clientWidth || 1)
        view = { ...view, x: view.x - (e.dx || 0) * scale, y: view.y - (e.dy || 0) * scale }
      } else if (e.kind === 'zoom') {
        const p = toSite(e), f = (e.amount || 0) > 0 ? 1.12 : 1 / 1.12
        const w = Math.max(1000, Math.min(400000, view.w * f)), d = view.d * (w / view.w)
        view = { x: p.sx - (p.sx - view.x) * (w / view.w), y: p.sy - (p.sy - view.y) * (w / view.w), w, d }
      } else if (e.kind === 'select') selectSite(toSite(e).hit)
      else if (e.kind === 'dragStart') {
        const p = toSite(e)
        siteDragRef.current = p.hit ? { id: p.hit, sx: p.sx, sy: p.sy, dx: 0, dy: 0 } : null
        if (p.hit) selectSite(p.hit)
      } else if (e.kind === 'drag' && siteDragRef.current) {
        const p = toSite(e), g = siteDragRef.current
        siteDragRef.current = { ...g, dx: p.sx - g.sx, dy: p.sy - g.sy }
      } else if (e.kind === 'dragEnd' && siteDragRef.current) {
        const p = toSite(e), g = siteDragRef.current
        siteDragRef.current = null
        const next = dropSiteItem(plan, g.id, p.sx - g.sx, p.sy - g.sy)
        if (next) changeMetadata(next)
      } else if (e.kind === 'dragCancel' || e.kind === 'cancel') siteDragRef.current = null
      else if (e.kind === 'rotate' && buildings(plan).some((b) => b.id === siteSelected)) changeMetadata(rotateBuilding(plan, siteSelected))
      else if (e.kind === 'delete') {
        for (const list of ['helipads', 'parking', 'gates', 'dropoffs'])
          if ((plan.site?.[list] || []).some((o) => o.id === siteSelected)) { changeMetadata(removeSiteItem(plan, list, siteSelected)); selectSite('') }
      } else if (e.kind === 'undo') rewind(past, future)
      else if (e.kind === 'redo') rewind(future, past)
    }
    if (view !== box) setSiteView(view)
    setSiteDrag(siteDragRef.current && { ...siteDragRef.current })
  }
  function panelEvents(events) {
    if (siteOpen) return siteEvents(events)
    let dx = 0, dy = 0, zoomSteps = 0, zoomAt = null
    for (const e of events) {
      const at = pointerAt(e.x, e.y)
      if (e.kind === 'pan') { dx += e.dx || 0; dy += e.dy || 0; continue }
      if (e.kind === 'zoom') { zoomSteps += Math.sign(e.amount || 0); zoomAt = at; continue }
      if (e.kind === 'hover') { if (!drag.current) move(at) }
      else if (e.kind === 'dragStart') start(at)
      else if (e.kind === 'drag') move(at)
      else if (e.kind === 'dragEnd') { move(at); up() }
      else if (e.kind === 'dragCancel') { drag.current = null; preview(null) }
      else if (e.kind === 'select') {
        start(at)
        if (drag.current?.place) move(at)
        up()
      } else if (e.kind === 'cancel') {
        setSearchOpen(false)
        setHistoryOpen(false)
        show(false)
        if (!shift) activate('select')
      } else if (shift || historyOpen || searchOpen || chooser) continue
      else if (e.kind === 'rotate') rotate()
      else if (e.kind === 'delete') remove()
      else if (e.kind === 'undo') rewind(past, future)
      else if (e.kind === 'redo') rewind(future, past)
    }
    if (dx || dy) pan({ ...cam, x: cam.x - dx * unit, y: cam.y - dy * unit })
    if (zoomSteps && zoomAt) {
      const p = point(zoomAt)
      zoom(Math.pow(zoomSteps > 0 ? 1.12 : 1 / 1.12, Math.abs(zoomSteps)), p.a, p.b)
    }
  }
  const panelHandler = useRef(panelEvents)
  panelHandler.current = panelEvents
  useEffect(() => {
    if (!invoke || !board.current) return
    const input = createPanelInput(invoke, {
      panel: 'hospital-sdk',
      viewport: siteOpen ? 'site' : 'plan',
      onEvents: (events) => panelHandler.current(events),
      onError: (error) => console.warn('Hospital plan input', error),
    })
    return input.attach(board.current)
  }, [invoke, siteOpen])
  async function save(action) {
    if (busy.current) return
    busy.current = true
    setPending(true)
    try {
      if (action === 'start') {
        const data = await api({ action: 'validate', plan })
        if (data.issues.length) {
          errors(data.issues)
          display(true)
          flash(data.issues[0].message)
          return
        }
      }
      const next = await request({ action, role, plan, revision: draftRevision.current })
      update(next)
      if (action !== 'template') {
        draftRevision.current=next.draft.revision
        draftBase.current=next.draft.plan
      }
      if (action === 'start') {
        lost(false)
        pan(cam)
        mode(true)
        rate(0)
        clear()
        setLog([])
        selectTask('')
        last.current = null
        pick('select')
      } else flash(action === 'save' ? 'Черновик сохранён' : 'Шаблон сохранён')
    } catch (e) {
      if (!shift && e.message.includes('Draft changed')) setHistoryOpen(true)
      flash(e.message)
    } finally {
      busy.current = false
      setPending(false)
    }
  }
  async function run(actions) {
    if (busy.current || offline || live.current.run !== doc.run) return
    busy.current = true
    setPending(true)
    try {
      for (const cmd of [].concat(actions)) {
        const d = live.current,
          s = d.state
        let c = { ...cmd }
        if (cmd.type) {
          const { type, id, value, late, repeat } = cmd
          const event = repeat
            ? last.current
            : {
                schema: 1,
                source: 'demo',
                siteId: 'demo',
                entity: 'device',
                eventId: uid(),
                id,
                type,
                value,
                version: (s.versions[id + '/' + type] || 0) + 1,
                occurredAt: new Date(Date.UTC(2026, 0, 1, 0, 0, Math.max(0, s.tick - (late || 0))))
                  .toISOString()
                  .replace('.000Z', 'Z'),
              }
          if (!event) continue
          c = { action: 'event', event }
        } else c.commandId = uid()
        const next = await request({ ...c, run: d.run, seq: d.seq, role })
        update(next)
        if (c.event?.id === 'Band' && c.event.type === 'device.button' && !next.duplicate) {
          last.current = c.event
          const ticket = Object.values(next.state.tasks).find(
            (t) => t.stage !== 'closed' && t.episode === next.state.devices.Band.owner,
          )
          if (ticket) selectTask(ticket.id)
        }
        const note = next.duplicate ? 'Повтор · без изменений' : cmd.note || cmd.type || cmd.action
        setLog((l) => [[next.state.tick, note], ...l].slice(0, 10))
        if (next.history) flash('Повтор совпал · ' + next.history.length + ' событий')
      }
    } catch (e) {
      flash(e.message)
      rate(0)
    } finally {
      busy.current = false
      setPending(false)
    }
  }
  useEffect(() => {
    if (!shift || !speed) return
    const t = setInterval(() => run({ action: 'step', seconds: speed, note: 'Ход смены' }), 1000)
    return () => clearInterval(t)
  }, [speed, shift, role, doc.run, offline])
  async function changeRole(r) {
    if (busy.current) return
    busy.current = true
    setPending(true)
    rate(0)
    try {
      const next = await request({ action: 'read', role: r })
      update(next)
      as(r)
      lost(false)
      last.current = null
      setLog(journalRows(next.recent))
    } catch (e) {
      flash(e.message)
    } finally {
      busy.current = false
      setPending(false)
    }
  }
  const events = {}
  return (
    <section
      className="clinical-workspace hf"
      aria-busy={pending}
      data-mac-window={!!window.webkit?.messageHandlers?.aiverse || undefined}
    >
      {/* Keep one paint server across preset mounts. WebKit discards duplicate SVG resources. */}
      <svg width="0" height="0" aria-hidden="true" style={{ position: 'absolute' }}>
        <Defs />
      </svg>
      <header className="hf-bar">
        <strong>Hospital SDK</strong>
        <div className="hf-tabs">
          <B
            aria-pressed={!shift}
            onClick={() => {
              if (shift) {
                clear()
                if (!buildings(plan).some(b=>b.id===building)) changeBuilding(mainBuilding)
                else if (!floorLevels(plan,building).includes(level)) changeLevel(1)
              }
              mode(false)
              rate(0)
            }}
          >
            <Hammer />
            Строить
          </B>
          <B disabled={pending} aria-pressed={shift} onClick={() => !shift && save('start')}>
            <Activity />
            Смена
          </B>
        </div>
        <div className="hf-row hf-actions">
          {!shift ? (
            <>
              <B aria-label="Отменить" disabled={!past.current.length} onClick={() => rewind(past, future)}>
                <Undo2 />
              </B>
              <B
                aria-label="Повторить"
                disabled={!future.current.length}
                onClick={() => rewind(future, past)}
              >
                <Redo2 />
              </B>
              <B aria-label="Открыть проект" onClick={() => show(true)}>
                <FolderOpen />
              </B>
              <B className="hf-primary" disabled={pending} onClick={() => save('save')}>
                Сохранить
              </B>
            </>
          ) : (
            <span role="status" className={offline ? 'hf-offline' : 'hf-online'}>
              {offline ? 'Нет связи · данные устарели' : '● Автономно'}
            </span>
          )}
          {!shift && canOpenCommandCenter(role) && <B disabled={pending} aria-label="Command Center" title="Hospital Command Center" onClick={()=>{activate('select');setCommandCenterOpen(true)}}><LayoutGrid /> Обзор</B>}
          <B aria-label="Поиск по больнице" onClick={()=>{activate('select');setSearchOpen(true)}}><Search /></B>
          <B aria-label="Инспектор" aria-expanded={inspect} onClick={() => display(!inspect)}>
            <PanelRight />
          </B>
        </div>
      </header>
      <div className={'hf-main ' + (inspect ? '' : 'hf-wide')}>
        <div className="hf-board" ref={board}>
          {siteOpen ? <SiteView plan={plan} summary={siteData.site} selected={siteSelected} issues={siteData.issues.filter(e=>e.site)}
            svgRef={siteSvg} view={siteView} dragging={siteDrag} /> : <Scene
            plan={active}
            ghost={ghost}
            error={error}
            selected={selected}
            cam={cam}
            unit={unit}
            svgRef={svg}
            events={events}
            issues={shift ? [] : issues}
            state={state}
            walk={
              role === 'tester' && state?.devices.Badge.walk?.level === level && buildingOf(state.devices.Badge.walk)===building
                ? state.devices.Badge.walk
                : null
            }
            task={task}
            underlay={underlay}
            raster={raster?.assetId===assetId ? raster?.data : null}
            calibrationPoints={calibration?.points || []}
          />}
          <div className="hf-zoom">
            {!shift && <B aria-pressed={siteOpen} onClick={() => { activate('select'); setSiteMode(!siteMode) }}>Территория</B>}
            {siteOpen && <B onClick={() => setSiteView(null)} title="Уместить территорию">Вся территория <Focus size={15} /></B>}
            {!siteOpen && <>
            <B onClick={() => pan(null)} title="Уместить этаж">
              {multi ? 'Весь этаж' : 'Этаж 1'} <Focus size={15} />
            </B>
            {buildingList.length>1 && (
              <Select aria-label="Корпус" className="hf-floor-select" value={building} onChange={e=>changeBuilding(e.target.value)}>
                {buildingList.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}
              </Select>
            )}
            {multi && (levels.length === 2 && levels[0] === 0 && levels[1] === 1 ? (
              <>
                <B aria-pressed={level === 1} onClick={() => changeLevel(1)}>
                  Основной
                </B>
                <B aria-pressed={level === 0} onClick={() => changeLevel(0)}>
                  Нижний
                </B>
              </>
            ) : (
              <Select aria-label="Этаж" className="hf-floor-select" value={level} onChange={e => changeLevel(Number(e.target.value))}>
                {levels.map(n => <option key={n} value={n}>{floorLabel(n)}</option>)}
              </Select>
            ))}
            {active.items
              .filter((o) => o.kind === 'entrance')
              .map((o) => (
                <B
                  key={o.id}
                  onClick={() => {
                    const [x, y] = xy(o.x + o.w / 2, o.y + o.d / 2)
                    const w = Math.min(2350, 1750 * ratio)
                    pan({ x: x - w / 2, y: y - (w / ratio) * 0.78, w, h: w / ratio })
                    activate('select')
                    select(o.id)
                  }}
                >
                  {o.name}
                </B>
              ))}
            <B aria-label="Уменьшить" onClick={() => zoom(1.2)}>
              <Minus />
            </B>
            <B aria-label="Увеличить" onClick={() => zoom(1 / 1.2)}>
              <Plus />
            </B>
            {!shift && (
              <B aria-label="Выбрать" aria-pressed={tool === 'select'} onClick={() => activate('select')}>
                <MousePointer2 />
              </B>
            )}
            </>}
          </div>
          {(error || msg) && <PlanNote error={error} message={msg} />}
          {historyOpen && !shift && <Revisions api={api} role={role} local={plan} base={draftBase.current}
            baseRevision={draftRevision.current} close={()=>setHistoryOpen(false)} adopt={adoptRevision}/>}
          {registryOpen && !shift && <Registry api={api} role={role} plan={whole} close={()=>setRegistryOpen(false)}
            changed={refreshOccupancy}/>}
          {modulesOpen && !shift && <Modules api={api} role={role} plan={whole} close={()=>setModulesOpen(false)}/>}
          {stockOpen && !shift && <Stock api={api} invoke={invoke} role={role} close={()=>setStockOpen(false)}/>}
          {historyDayOpen && !shift && <History api={api} role={role} close={()=>setHistoryDayOpen(false)}/>}
          {commandCenterOpen && !shift && canOpenCommandCenter(role) && <CommandCenter key={role} api={api} role={role} close={()=>setCommandCenterOpen(false)} openHistory={()=>{setCommandCenterOpen(false);setHistoryDayOpen(true)}}/>}
          {flowOpen && !shift && <Flow api={api} role={role} plan={whole} close={()=>setFlowOpen(false)}/>}
          {workOpen && !shift && <Work api={api} role={role} plan={whole} close={()=>{setWorkOpen(false);refreshOccupancy()}}/>}
          {devicesOpen && !shift && <Devices api={api} role={role} plan={whole} close={()=>setDevicesOpen(false)}/>}
          {searchOpen && <ObjectSearch plan={whole} close={()=>setSearchOpen(false)} choose={focusObject}/>}
          {chooser && <Presets close={() => show(false)} choose={choose} doc={doc} api={api} role={role} adoptBim={adoptBim} />}
        </div>
        {inspect && (
          <aside className="medical-fields">
            {siteOpen ? <SiteInspector plan={plan} summary={siteData.site} issues={siteData.issues} selected={siteSelected}
              select={selectSite} change={changeMetadata} api={api} role={role} pending={pending} flash={flash}
              openBuilding={id=>{setSiteMode(false);changeBuilding(id)}} /> : <>
            {!shift&&<NativeScene api={api} role={role} building={building} level={level} plan={plan}
              saved={draftBase.current} revision={draftRevision.current} selected={selected}/>}
            <OccupancyPanel data={occupancy} selected={selected} plan={whole} disabled={pending||offline||role==='observer'} change={changeBedStatus} refresh={refreshOccupancy}/>
            {state ? (
              <fieldset className="hf-command-group" disabled={pending || offline}>
                <Monitor
                  {...{
                    state,
                    selected,
                    focusTask,
                    role,
                    changeRole,
                    run,
                    log,
                    latency,
                    doc,
                    task,
                    selectTask,
                  }}
                />
              </fieldset>
            ) : (
              <>
                <Inspector
                  floorName={multi ? floorLabel(level) : 'Этаж 1'}
                  {...{
                    obj,
                    ghost,
                    departmentList,
                    snap,
                    toggle: () => toggle(!snap),
                    patch,
                    remove,
                    rotate,
                    copy,
                    issues,
                    focus,
                  }}
                />
                {!ghost && (
                  <div className="hf-extra">
                    <h3>Подложка этажа</h3>
                    <input type="file" accept="image/png,image/jpeg,.png,.jpg,.jpeg" ref={upload} hidden onChange={e=>{
                      const file=e.target.files?.[0]
                      e.target.value=''
                      importUnderlay(file)
                    }} />
                    <B disabled={pending} onClick={()=>upload.current?.click()}>{underlay?'Заменить подложку PNG / JPEG':'Импорт PNG / JPEG'}</B>
                    {underlay && <>
                      <small>{underlay.pixelWidth} × {underlay.pixelHeight} · {underlay.calibrated?'Масштаб задан':'Без калибровки'}</small>
                      <label>Прозрачность
                        <input type="range" min="0" max="100" value={underlay.opacity} onChange={e=>updateUnderlay({opacity:Number(e.target.value)})}/>
                      </label>
                      <label>Расстояние между точками, м
                        <Input value={calibrationDistance} onChange={e=>setCalibrationDistance(e.target.value)} />
                      </label>
                      <B disabled={pending || !raster || underlay.opacity===0} onClick={()=>{
                        const distance=Number(calibrationDistance.replace(',','.'))*100
                        if(!Number.isFinite(distance) || distance<10 || distance>100000){flash('Введите расстояние от 0,1 до 1000 м');return}
                        activate('select')
                        setCalibration({distance,points:[]})
                        flash('Выберите две точки на чертеже')
                      }}>{calibration? (calibration.points.length?'Укажите вторую точку':'Укажите первую точку'):'Калибровать по двум точкам'}</B>
                      {calibration && <B onClick={()=>setCalibration(null)}>Отменить калибровку</B>}
                      <B disabled={pending} onClick={()=>{changeMetadata(setUnderlay(plan,building,level,null));pan(null)}}>Удалить подложку</B>
                    </>}
                    <h3>Корпус и отделения</h3>
                    <Field title="Название корпуса" val={buildingList.find(b=>b.id===building)?.name} change={name=>changeMetadata(renameBuilding(plan,building,name))} />
                    <B disabled={pending || buildingList.length>=16} onClick={createBuilding}>Добавить корпус</B>
                    {building!==mainBuilding && <B disabled={pending || !removeBuilding(plan,building)} onClick={deleteBuilding}>Удалить пустой корпус</B>}
                    <B disabled={pending} onClick={()=>{activate('select');selectSite(building);setSiteMode(true)}}>Корпус на территории</B>
                    {departmentList.map(d=><React.Fragment key={d.id}>
                      <Field title={'Отделение '+d.id} val={d.name} change={name=>changeMetadata(renameDepartment(plan,d.id,name))} />
                      <B disabled={pending || !removeDepartment(plan,d.id)} onClick={()=>changeMetadata(removeDepartment(plan,d.id))}>Удалить {d.id}</B>
                    </React.Fragment>)}
                    <B disabled={pending || (plan.departments||[]).length>=128} onClick={()=>changeMetadata(addDepartment(plan,building))}>Добавить отделение</B>
                    <B disabled={pending || levels.includes(0)} onClick={() => createFloor(0)}>
                      Добавить нижний этаж
                    </B>
                    <B disabled={pending || Math.max(...levels) >= maxLevel} onClick={() => createFloor(Math.max(...levels) + 1)}>
                      Добавить этаж
                    </B>
                    {level !== 1 && <B disabled={pending || active.items.length > 0} onClick={deleteFloor}>
                      Удалить пустой этаж
                    </B>}
                    <B disabled={pending} onClick={()=>{activate('select');setHistoryOpen(true)}}>Ревизии и публикация</B>
                    <B disabled={pending} onClick={()=>{activate('select');setRegistryOpen(true)}}>Персонал и пациенты</B>
                    <B disabled={pending} onClick={()=>{activate('select');setDevicesOpen(true)}}>Устройства</B>
                    <B disabled={pending} onClick={()=>{activate('select');setWorkOpen(true)}}>Задачи и смены</B>
                    <B disabled={pending} onClick={()=>{activate('select');setFlowOpen(true)}}>Маршруты и резервы</B>
                    <B disabled={pending} onClick={()=>{activate('select');setHistoryDayOpen(true)}}>История и прогноз</B>
                    <B disabled={pending} onClick={()=>{activate('select');setStockOpen(true)}}>Склад и очередь</B>
                    <B disabled={pending} onClick={()=>{activate('select');setModulesOpen(true)}}>Модули больницы</B>
                    <B disabled={pending} onClick={() => save('template')}>
                      Сохранить как шаблон
                    </B>
                    <B disabled={pending} onClick={() => read(false, 'coordinator')}>
                      Войти координатором
                    </B>
                    {doc.state && (
                      <B disabled={pending} onClick={() => read(false)}>
                        Вернуться к смене №{doc.run}
                      </B>
                    )}
                  </div>
                )}
              </>
            )}
            </>}
          </aside>
        )}
      </div>
      {state ? (
        <fieldset className="hf-command-group" disabled={pending || offline}>
          <Controls
            {...{ state, task, speed, rate, run, role, reset: () => save('start'), repeat: !!last.current }}
          />
        </fieldset>
      ) : siteOpen ? null : (
        <Library repair={repair} tool={tool} activate={activate} openPresets={() => show(true)} />
      )}
    </section>
  )
}
export function mount(node, invoke) {
  const root = createRoot(node)
  let path
  return {
    update(props) {
      if (path === props.projectPath) return
      path = props.projectPath
      const expectedProject = path
      const api = async (params) =>
        (await invoke('studio.op', { op: 'hospital_foundation', params, expectedProject })).result
      root.render(<App key={path} api={api} invoke={invoke} />)
    },
    dispose() {
      root.unmount()
    },
  }
}
