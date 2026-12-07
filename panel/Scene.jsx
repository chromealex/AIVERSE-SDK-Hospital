import React from 'react'
import {hasPortal,portalStrip,portalFaceCuts,validPortal} from './portalGeometry.js'
import { boundary, line, solid, metres, names, placementBox, doorwayLight, roomLayers } from './plan'
import { heightCm } from './underlay.js'
import art from './art'
import shadows from './shadows'

export function xy(x, y, z = 0) {
  return [0.9915 * x + 0.1305 * y, 0.679 * y - 0.0894 * x - 0.73 * z]
}
export function inverse(X, Y) {
  const x = (0.679 * X - 0.1305 * Y) / 0.6849,
    y = (0.0894 * X + 0.9915 * Y) / 0.6849
  return [x, y]
}
const pts = (arr) => arr.map((v) => xy(...v).join(',')).join(' ')
const corners = ({ x, y, w, d }, h = 0) => [
  [x, y, h],
  [x + w, y, h],
  [x + w, y + d, h],
  [x, y + d, h],
]
const footprint = (o, h = 0) => pts(corners(o, h))
const matrix = 'matrix(.9915 -.0894 .1305 .679 0 0)'
const spans = {
  stand: 140,
  sanitary: 235,
  scanner: 425,
  mri: 510,
  xray: 455,
  couch: 285,
  labbench: 420,
  dispensary: 430,
  treadmill: 320,
  galley: 400,
  utility: 400,
  sofa: 300,
  visitor: 188,
  berry: 188,
  dining: 194,
  coffee: 165,
  stool: 164,
  swivel: 190,
  workdesk: 250,
  meeting: 390,
  cafe: 465,

  therapy: 290,
  reception: 660,
  entrance: 360,
  bed: 320,
  chair: 235,
  desk: 660,
  table: 200,
  iv: 360,
  hub: 48,
  cabinet: 390,
  wheelchair: 240,
  plant: 270,
}
const colors = {
  stone: ['#b1a394', '#d5c9bb', '#b8ada1'],
  floor: ['#e6dcd1', '#cfc4bc', '#b7a89c'],
  sky: ['#bfdae6', '#f1f0d1', '#95ac79'],
  side: ['#887c73', '#c3b9ad', '#ab9f94'],
  teal: ['#22efd7', '#158c82', '#115055'],
  door: ['#d3ddbf', '#a6af96', '#838d78'],
}
export function Defs() {
  return (
    <defs>
      {Object.entries(colors).map(([id, c]) => (
        <linearGradient key={id} id={'h' + id} x1="0" y1="0" x2={id === 'side' ? 1 : 0.28} y2="1">
          {c.map((v, i) => (
            <stop key={v} offset={i / 2} stopColor={v} />
          ))}
        </linearGradient>
      ))}
      <pattern id="hactive" width="50" height="50" patternUnits="userSpaceOnUse">
        <path d="M50 0H0V50" fill="none" stroke="#9afff6" strokeWidth="1.65" opacity=".75" />
      </pattern>
      <pattern id="hsmall" width="50" height="50" patternUnits="userSpaceOnUse">
        <path d="M50 0H0V50" fill="none" stroke="#4f8098" strokeWidth="1.15" opacity=".52" />
      </pattern>
      <pattern id="hbig" width="250" height="250" patternUnits="userSpaceOnUse">
        <rect width="250" height="250" fill="url(#hsmall)" />
        <path d="M250 0H0V250" fill="none" stroke="#52849c" strokeWidth="1.4" opacity=".52" />
      </pattern>
      <pattern id="hwood" width="150" height="75" patternUnits="userSpaceOnUse">
        <rect width="150" height="75" fill="#b3704a" />
        {[0, 1, 2, 3].map((i) => (
          <g key={i} transform={'translate(0 ' + i * 18.75 + ')'}>
            <rect
              width="150"
              height="18.75"
              opacity=".13"
              fill={['#f4dbb4', '#84432a', '#b6866f', '#fff2cf'][i]}
            />
            <path
              d={'M0 0h150 M' + (13 + i * 37) + ' 0v18.75'}
              stroke="#784930"
              opacity=".6"
              strokeWidth=".9"
            />
            <path
              d="M0 6q35 2 75 0t75 0 M0 12h150"
              fill="none"
              stroke="#e4b790"
              opacity=".4"
              strokeWidth=".8"
            />
          </g>
        ))}
      </pattern>
      <pattern id="hcarpet" width="60" height="60" patternUnits="userSpaceOnUse">
        <rect width="60" height="60" fill="#998e83" />
        {Array.from({ length: 10 }, (_, i) => (
          <path
            key={i}
            d={`M${i * 3} 0v30 M${30 + i * 3} 30v30 M0 ${30 + i * 3}h30 M30 ${i * 3}h30`}
            stroke={i % 3 ? '#726760' : '#c5b9a4'}
            opacity=".48"
            strokeWidth="1.3"
          />
        ))}
      </pattern>
      <pattern id="htile" width="75" height="75" patternUnits="userSpaceOnUse">
        <path d="M75 0H0V75" fill="none" stroke="#988f80" strokeWidth="1.3" opacity=".29" />
      </pattern>
      <linearGradient id="hcounter" x1="0" y1="0" x2="0" y2="1">
        <stop stopColor="#ffe8b5" stopOpacity=".88" />
        <stop offset="1" stopColor="#ffda94" stopOpacity="0" />
      </linearGradient>
      <linearGradient id="hspill" x1="0" y1="0" x2="0" y2="1">
        <stop stopColor="#fff8e8" stopOpacity=".85" />
        <stop offset=".4" stopColor="#f1f6ff" stopOpacity=".54" />
        <stop offset="1" stopColor="#e8edff" stopOpacity="0" />
      </linearGradient>
      <radialGradient id="hreading">
        <stop stopColor="#fff8db" stopOpacity=".95" />
        <stop offset=".5" stopColor="#ffe3b6" stopOpacity=".44" />
        <stop offset="1" stopColor="#ffdaa1" stopOpacity="0" />
      </radialGradient>
      <linearGradient id="hsunbeam" x1="0" y1="0" x2="0" y2="1">
        <stop stopColor="#ffefc4" stopOpacity=".46" />
        <stop offset="1" stopColor="#fff6d8" stopOpacity="0" />
      </linearGradient>
      <linearGradient id="hsunpatch" x1="0" y1="0" x2="0" y2="1">
        <stop stopColor="#fffbed" stopOpacity=".18" />
        <stop offset=".62" stopColor="#fffdf2" stopOpacity=".53" />
        <stop offset="1" stopColor="#fff2cf" stopOpacity=".12" />
      </linearGradient>
      <filter id="hpolish" x="-20%" y="-30%" width="140%" height="160%">
        <feGaussianBlur stdDeviation="2.3 4.2" />
      </filter>
      <filter id="hblur" x="-50%" y="-80%" width="200%" height="280%">
        <feGaussianBlur stdDeviation="6" />
      </filter>
      <filter id="hglow" x="-100%" y="-600%" width="300%" height="1300%">
        <feGaussianBlur stdDeviation="11" />
      </filter>
      <filter id="hdrops" x="-60%" y="-60%" width="220%" height="240%">
        <feDropShadow dx="-4" dy="6" stdDeviation="5" floodColor="#36291f" floodOpacity=".32" />
      </filter>
    </defs>
  )
}
function Wall({ o, h = 126, rear = h, ghost = false }) {
  const { x, y, w, d } = o,
    X = x + w,
    Y = y + d,
    capY = d ? Y : y,
    dx = d ? 13 : 0,
    dy = w ? -13 : 0
  const face = (z) => [
      [x, y, z === h ? rear : z],
      [X, Y, z],
    ],
    poly = (a, b) => (
      <polygon
        points={pts([...face(a), ...face(b).reverse()])}
        fill={
          a
            ? '#989e8a'
            : ghost
              ? 'url(#hteal)'
              : o.accent === 'teal'
                ? '#54696a'
                : o.accent === 'ochre'
                  ? '#ba9e6e'
                  : d
                    ? 'url(#hside)'
                    : 'url(#hstone)'
        }
      />
    )
  return (
    <g>
      {poly(0, h)}
      {!ghost && h > 40 && poly(1, 16)}
      <polygon
        points={pts([
          [x, y, rear],
          [X, Y, h],
          [X + dx, Y + dy, h],
          [x + dx, y + dy, rear],
        ])}
        fill={ghost ? '#47fff0' : '#ebe4dc'}
        stroke={ghost ? '#52f7e5' : '#c2b6ad'}
        strokeWidth="1"
      />
      <polygon
        points={pts([
          [x, capY, 0],
          [x + dx, capY + dy, 0],
          [x + dx, capY + dy, h],
          [x, capY, h],
        ])}
        fill={ghost ? '#14ada5' : '#ad9f93'}
      />
    </g>
  )
}
function Opening({ o, h, seated = false }) {
  const { x, y, w, d, kind } = o
  const length = w || d
  const entrance = kind === 'entrance'
  const turn = d ? (entrance && o.angle === 3 ? 3 : 1) : entrance && o.angle === 2 ? 2 : 0
  const [span, nominal] = entrance ? [360, 220] : kind === 'window' ? [330, 180] : [260, 110]
  // Wall footprints extend towards +x or -y. Seat the centre of each
  // frame on that same axis. Stretch only along the projected wall.
  const [cx, cy] = xy(x + w / 2 + (d ? 6.5 : 0), y + d / 2 - (w ? 6.5 : 0))
  const scale = length / nominal
  const [u, v] = d ? [0.1305, 0.679] : [0.9915, -0.0894]
  const stretch = (scale - 1) / (u * u + v * v)
  const along = [1 + stretch * u * u, stretch * u * v, stretch * u * v, 1 + stretch * v * v]
  return (
    <g>
      {kind === 'window' && !seated && <Wall o={o} h={h} />}
      {kind === 'door' && (
        <polygon
          points={footprint(w ? { x, y: y - 14, w, d: 17 } : { x: x - 2, y, w: 17, d })}
          fill="#c6bcae"
        />
      )}
      <g transform={`translate(${cx} ${cy}) matrix(${along.join(' ')} 0 0)`}>
        <image
          href={art[kind + turn]}
          x={-span / 2}
          y={-span / 2}
          width={span}
          height={span}
          pointerEvents="none"
        />
      </g>
      {entrance && (
        <path
          d={'M' + xy(x, y).join(' ') + 'L' + xy(x + w, y + d).join(' ')}
          stroke="#70f6de"
          strokeWidth="10"
        />
      )}
      <polygon
        points={pts([
          [x, y],
          [x + w, y + d],
          [x + w, y + d, h],
          [x, y, h],
        ])}
        fill="transparent"
      />
    </g>
  )
}
function side(r, edge) {
  const { x, y, w, d } = r
  return { ...[
    { x, y, w, d: 0 },
    { x: x + w, y, w: 0, d },
    { x, y: y + d, w, d: 0 },
    { x, y, w: 0, d },
  ][edge], level:r.level, building:r.building }
}
function perimeter(r, edge, items) {
  const s = side(r, edge),
    a = s.w ? 'x' : 'y',
    b = s.w ? 'w' : 'd',
    end = s[a] + s[b],
    back = edge === 0,
    baseHeight = back ? 196 : edge === 2 ? (r.use === 'hall' ? 32 : 130) : 146
  const cuts = portalFaceCuts(items)
    .filter(
      (q) =>
        ['window', 'door', 'entrance'].includes(q.kind) &&
        boundary(r, q) &&
        q[b] &&
        q[s.w ? 'y' : 'x'] === s[s.w ? 'y' : 'x'],
    )
    .sort((p, q) => p[a] - q[a])
  const h = cuts.reduce(
    (height, o) => Math.max(height, o.kind === 'window' ? 196 : o.kind === 'entrance' ? 172 : 130),
    baseHeight,
  )
  // Render each shared wall once, including a corridor spanning multiple wards.
  const cutaway = s.d && r.use === 'ward' && !cuts.length && r.d >= 270
  const covered = items
    .filter(
      (q) =>
        q.kind === 'room' &&
        q !== r &&
        ((edge === 0 && q.y + q.d === s.y) || (edge === 3 && q.x + q.w === s.x)),
    )
    .map((q) => ({ start: Math.max(s[a], q[a]), end: Math.min(end, q[a] + q[b]) }))
    .filter((q) => q.end > q.start)
  let at = s[a]
  const parts = []
  const segments = [
    ...covered,
    ...cuts.filter((q) => q.kind !== 'window').map((q) => ({ start: q[a], end: q[a] + q[b], opening: q })),
    { start: end, end },
  ].sort((u, v) => u.start - v.start)
  for (const q of segments) {
    if (q.start > at) {
      // The top projects towards +x and -y. Bridge the outside of the
      // north-east joint, keeping the opening coordinates unchanged.
      const extra =
        edge === 0 &&
        q.start === end &&
        !items.some((o) => o.kind === 'room' && o !== r && o.x === end && o.y === s.y)
          ? 13
          : 0
      parts.push(
        <Wall
          key={'w' + at}
          o={{ ...s, accent: s.d ? r.accent : null, [a]: at, [b]: q.start - at + extra }}
          h={cutaway && at === s[a] && q.start === end ? 130 : h}
          rear={cutaway && at === s[a] && q.start === end ? 196 : h}
        />,
      )
    }
    if (q.opening && !q.opening.portalFarCut && !covered.some((c) => c.start <= q.start && c.end >= q.end))
      parts.push(
        <g key={q.opening.id} data-id={q.opening.id}>
          <Opening o={q.opening} h={h} />
        </g>,
      )
    at = Math.max(at, q.end)
  }
  return (
    <g data-id={r.id} data-edge={edge} key={edge}>
      {parts}
      {/* A continuous backing keeps subpixel coverage under the window trim. */}
      {cuts
        .filter((q) => q.kind === 'window')
        .map((q) => (
          <g key={q.id} data-id={q.id}>
            <Opening o={q} h={h} seated />
          </g>
        ))}
    </g>
  )
}
// Architectural plan only. The exported scene uses the engine's PRISMA passes.
function openingAxis(room, o) {
  // Local +Y points into the receiving room, including at side openings.
  const dir = o.w ? (o.y === room.y ? 1 : -1) : o.x === room.x ? 1 : -1
  const axis = o.w ? 'matrix(1 0 0 ' + dir + ' 0 0)' : 'matrix(0 1 ' + dir + ' 0 0 0)'
  return matrix + ' translate(' + o.x + ' ' + o.y + ') ' + axis
}
function FloorLight({ room, items, objects, doors }) {
  const id = React.useId().replace(/:/g, '')
  const windows = items.filter((o) => o.kind === 'window' && boundary(room, o))
  const casters = objects.filter((o) => insideRoom(room, o))
  const reflected = casters.filter((o) => o.kind !== 'hub')
  return (
    <g pointerEvents="none" data-floor-light={room.id}>
      <clipPath id={id}>
        <polygon points={footprint(room)} />
      </clipPath>
      <g clipPath={'url(#' + id + ')'}>
        {doors?.map((o) => {
          const width = o.w || o.d
          const depth = Math.min(o.w ? room.d : room.w, width * 1.65)
          return (
            <g key={o.id} data-spill={o.id} transform={openingAxis(room, o)}>
              <path
                d={`M5 0H${width - 5}l-8 ${depth}H-14Z`}
                fill="url(#hspill)"
                opacity={room.finish === 'carpet' ? 0.35 : 0.86}
                filter="url(#hblur)"
              />
            </g>
          )
        })}
        {room.finish !== 'carpet' && (
          <>
            <rect
              transform={matrix}
              x={room.x + room.w - 10}
              y={room.y}
              width={20}
              height={room.d}
              fill="#574439"
              opacity=".25"
              filter="url(#hblur)"
            />
            {windows.map((o) => {
              const length = o.w || o.d
              const depth = Math.min(o.w ? room.d : room.w, 420)
              return (
                <g
                  key={o.id}
                  transform={openingAxis(room, o)}
                  data-daylight={o.id}
                >
                  <g transform="skewX(-14)" filter="url(#hblur)">
                    <rect width={length} height={depth} fill="url(#hsunbeam)" />
                    {[0, 1, 2].map((i) => (
                      <rect
                        key={i}
                        x={(i * length) / 3 + 3}
                        y={depth * 0.32}
                        width={Math.max(1, length / 3 - 7)}
                        height={depth * 0.62}
                        fill="url(#hsunpatch)"
                      />
                    ))}
                  </g>
                  <g transform="skewX(-7)" filter="url(#hpolish)" data-window-reflection={o.id}>
                    {[0, 1, 2].map((i) => (
                      <g key={i}>
                        {[0, 1].map((j) => (
                          <rect
                            key={j}
                            x={(i * length) / 3 + 4}
                            y={depth * (0.49 + j * 0.19)}
                            width={Math.max(1, length / 3 - 8)}
                            height={depth * 0.17}
                            fill="#fffcf9"
                            opacity={j ? 0.53 : 0.65}
                          />
                        ))}
                      </g>
                    ))}
                  </g>
                </g>
              )
            })}
            <g opacity=".2" filter="url(#hpolish)">
              {reflected.map((o) => {
                const [x, y] = xy(o.x + o.w / 2, o.y + o.d / 2)
                const span = spans[o.kind]
                return (
                  <image
                    key={o.id}
                    data-reflection={o.id}
                    href={art[o.kind + o.angle] || art[o.kind + '0']}
                    transform={'translate(' + x + ' ' + (y + o.d * 0.32) + ') scale(1 -.56)'}
                    x={-span / 2}
                    y={-span / 2}
                    width={span}
                    height={span}
                  />
                )
              })}
            </g>
          </>
        )}
        {casters.map((o) => {
          const sprite = shadows[o.kind + o.angle] || shadows[o.kind + '0']
          if (!sprite) return null
          const [href, dx, dy, width, height] = sprite
          const [x, y] = xy(o.x + o.w / 2, o.y + o.d / 2)
          return (
            <image
              key={o.id}
              data-shadow={o.id}
              href={href}
              x={x + dx}
              y={y + dy}
              width={width}
              height={height}
            />
          )
        })}
        {casters.filter((o) => o.kind === 'desk' || o.kind === 'reception').map((o) => (
          <CounterLight key={o.id} o={o} />
        ))}
      </g>
    </g>
  )
}

function Landing({ room: r }) {
  const lift = r.connector === 'lift'
  const [x, y] = xy(r.x + r.w / 2, r.y + (lift ? 55 : r.d / 2))
  const span = lift ? 380 : 490
  if(r.ifcConnectorId)return <g pointerEvents="none" data-ifc-connector={r.ifcConnectorId} transform={`translate(${x} ${y})`}><rect x={-70} y={-28} width={140} height={56} rx={8} fill="#25475c" stroke="#9abed0"/><text textAnchor="middle" y={5} fontSize={18} fill="white">{lift?'Лифт IFC':'Лестница IFC'}</text></g>
  return (
    <image
      pointerEvents="none"
      href={lift ? art.lift0 : r.w > r.d ? art.stairs1 : art.stairs0}
      x={x - span / 2}
      y={y - span / 2}
      width={span}
      height={span}
    />
  )
}
function CounterLight({ o }) {
  const x = o.x + o.w / 2, y = o.y + o.d / 2
  return (
    <g data-counter-light={o.id} transform={matrix + ` translate(${x} ${y}) rotate(${o.angle * 90})`}>
      <rect x="-194" y="91" width="388" height="34" rx="12" fill="url(#hcounter)" filter="url(#hblur)" />
    </g>
  )
}
function Furniture({ o }) {
  const box = placementBox(o)
  const [cx, cy] = xy(o.x + o.w / 2, o.y + o.d / 2),
    span = spans[o.kind]
  return (
    <g data-id={o.id}>
      <image
        x={cx - span / 2}
        y={cy - span / 2}
        width={span}
        height={span}
        href={art[o.kind + o.angle] || art[o.kind + '0']}
        pointerEvents="none"
      />
      <rect transform={matrix} x={box.x} y={box.y} width={box.w} height={box.d} fill="transparent" />
    </g>
  )
}
function Fittings({ r, items }) {
  const [px, py] = xy(r.x + r.w - 10, r.y + 133, 106)
  const hasFrame =
    r.d >= 270 &&
    !items.some(
      (q) =>
        ['window', 'door', 'entrance'].includes(q.kind) &&
        !q.w &&
        q.x === r.x + r.w &&
        q.y < r.y + 176 &&
        q.y + q.d > r.y + 90,
    )
  const [x, y] = xy(r.x + r.w * 0.38, r.y)
  return (
    <g pointerEvents="none">
      {hasFrame && <image href={art.picture0} x={px - 100} y={py - 100} width="200" height="200" />}
      <ellipse data-reading-light={r.id} cx={x} cy={y - 105} rx="104" ry="36" fill="url(#hreading)" />
      <image href={art.rail0} x={x - 105} y={y - 187} width="210" height="210" filter="url(#hdrops)" />
      <g transform={`translate(${x} ${y - 105}) rotate(-5)`}>
        <rect x="-48" y="-5" width="96" height="10" fill="#fff5ca" filter="url(#hglow)" />
        <rect x="-44" y="-1.8" width="88" height="3.6" rx="1.8" fill="#fffef4" />
      </g>
    </g>
  )
}
function outline(o, raised) {
  return corners(o).map(([x, y], i) => xy(x, y, raised ? (i < 2 ? 110 : 32) : 0))
}
function Dims({ o, unit, raised }) {
  const corners2 = outline(o, raised)
  if (o.w && o.d && Math.min(o.w, o.d * 0.68) < 62 * unit) {
    return (
      <Badge
        x={o.x + o.w / 2}
        y={o.y + o.d + 36 * unit}
        label={metres(o.w) + ' × ' + metres(o.d)}
        unit={unit}
      />
    )
  }
  function mark(a, b, dist, value) {
    const dx = b[0] - a[0],
      dy = b[1] - a[1],
      l = Math.hypot(dx, dy)
    if (!l) return null
    const angle = (Math.atan2(dy, dx) * 180) / Math.PI
    return (
      <g
        transform={'translate(' + a.join(' ') + ') rotate(' + angle + ') translate(0 ' + dist * unit + ')'}
        stroke="white"
        strokeWidth={1.6 * unit}
      >
        <path d={'M0 0H' + l + ' M0 -8V8 M' + l + ' -8v16'} />
        <path fill="white" d={'M0 0l10 -4v8Z M' + l + ' 0l-10 -4v8Z'} />
        <g transform={'translate(' + l / 2 + ' 0) rotate(' + -angle + ') scale(' + unit + ')'}>
          <rect data-plan-label="" x="-35" y="-14" width="70" height="28" rx="6" fill="#0f2434" stroke="none" />
          <text fill="white" stroke="none" fontSize="16" fontWeight="600" textAnchor="middle" y="6">
            {metres(value)}
          </text>
        </g>
      </g>
    )
  }
  return (
    <g pointerEvents="none">
      {mark(corners2[3], corners2[2], 26, o.w)}
      {mark(corners2[0], corners2[3], 26, o.d)}
      {corners2.map(([x, y], i) => (
        <rect
          key={i}
          x={x - unit * 5}
          y={y - unit * 5}
          width={10 * unit}
          height={10 * unit}
          fill="white"
          stroke="#32e7da"
        />
      ))}
    </g>
  )
}
function Badge({ x, y, label, alert = false, unit }) {
  const [a, b] = xy(x, y)
  return (
    <g transform={'translate(' + a + ' ' + b + ') scale(' + unit + ')'} pointerEvents="none">
      <rect
        data-plan-label=""
        x={-label.length * 3.8 - 10}
        y="-13"
        width={label.length * 7.6 + 20}
        height="26"
        fill={alert ? '#a14930' : '#113a40'}
        stroke={alert ? '#ffbe88' : '#54dacc'}
        rx="6"
      />
      <text textAnchor="middle" fontWeight="600" fontSize="12" y="4" fill="white">
        {label}
      </text>
    </g>
  )
}
function Crossing({ walk, unit }) {
  const project = (p) => xy(p.x, p.y)
  const route = [walk.start, walk.fromFace, walk.gate, walk.toFace, walk.end].filter(Boolean)
    .map(project)
    .map((p) => p.join(','))
    .join(' ')
  const point = project(walk.point)
  return (
    <g
      pointerEvents="none"
      data-walk={walk.door}
      data-elapsed={walk.elapsed}
      aria-label="Траектория модели Badge"
    >
      <polyline points={route} fill="none" stroke="#2e2449" strokeWidth={6 * unit} strokeLinecap="round" />
      <polyline
        points={route}
        fill="none"
        stroke="#e6dbff"
        strokeWidth={3 * unit}
        strokeDasharray={8 * unit + ' ' + 4 * unit}
      />
      {[walk.start, walk.end].map((p) => (
        <circle
          key={p.zone}
          cx={project(p)[0]}
          cy={project(p)[1]}
          r={5 * unit}
          fill="#f5f1ff"
          stroke="#503482"
          strokeWidth={2 * unit}
        />
      ))}
      <g transform={'translate(' + point.join(' ') + ') scale(' + unit + ')'}>
        <circle r="15" fill="#7042b8" stroke="white" strokeWidth="2.5" />
        <circle cy="-4" r="4" fill="#fff" />
        <path d="M-7 7Q-7 0 0 0T7 7Z" fill="#fff" />
      </g>
    </g>
  )
}
export function Scene({
  plan,
  ghost,
  error,
  selected,
  cam,
  unit = 1,
  events = {},
  svgRef,
  issues = [],
  state,
  walk,
  task,
  underlay,
  raster,
  calibrationPoints = [],
  mini = false,
}) {
  const items = plan.items,
    rooms = items.filter((o) => o.kind === 'room'),
    objects = items.filter(solid),
    sel = items.find((o) => o.id === selected)
  const spills = React.useMemo(() => (mini ? null : doorwayLight(items)), [items, mini])
  const invalidSelection = sel && issues.some((e) => e.id === sel.id)
  const vb = cam.x + ' ' + cam.y + ' ' + cam.w + ' ' + cam.h
  return (
    <svg className="hf-scene" ref={svgRef} viewBox={vb} {...events} aria-label="План этажа">
      <g transform={matrix}>
        <rect x="-12000" y="-12000" width="24000" height="24000" fill="url(#hbig)" />
      </g>
      {rooms.map((r) => (
        <g key={r.id} data-id={r.id} transform={matrix}>
          <rect x={r.x} y={r.y} width={r.w} height={r.d} fill="url(#hfloor)" />
          <rect
            x={r.x}
            y={r.y}
            width={r.w}
            height={r.d}
            fill={
              r.finish === 'wood' ? 'url(#hwood)' : r.finish === 'carpet' ? 'url(#hcarpet)' : 'url(#htile)'
            }
            stroke="#948776"
            strokeWidth="3"
          />
          <path
            d={'M' + (r.x + 4) + ' ' + (r.y + r.d) + 'v-' + (r.d - 5) + 'h' + (r.w - 8)}
            stroke="#695a49"
            strokeWidth="22"
            opacity=".23"
            fill="none"
            filter="url(#hblur)"
          />
          {r.use === 'hall' && (
            <path
              d={'M' + r.x + ' ' + (r.y + 96) + 'h' + r.w + 'M' + r.x + ' ' + (r.y + r.d - 60) + 'h' + r.w}
              stroke="#909e8c"
              opacity=".68"
              strokeWidth="23"
            />
          )}
        </g>
      ))}
      {items.filter(o=>hasPortal(o)&&validPortal(o,rooms)).map(o=>{
        const p=portalStrip(o)
        return <g key={'portal-'+o.id} data-id={o.id} transform={matrix}><rect x={p.x} y={p.y} width={p.w} height={p.d} fill="#c6bcae" stroke="#948776" strokeWidth="1"/></g>
      })}
      {!mini && underlay && raster && (
        <g transform={matrix} pointerEvents="none">
          <image data-underlay={underlay.assetId} href={raster} x={underlay.x} y={underlay.y}
            width={underlay.widthCm} height={heightCm(underlay)} opacity={underlay.opacity/100} preserveAspectRatio="none" />
          {calibrationPoints.map(([x,y],i)=><circle key={i} cx={x} cy={y} r={Math.max(6,unit*6)} fill="#29d3c5" stroke="#fff" strokeWidth={Math.max(1,unit*2)}/>)}
        </g>
      )}
      {!mini && rooms.map((r) => (
        <FloorLight key={r.id} room={r} items={items} objects={objects} doors={spills.get(r)} />
      ))}
      {roomLayers(rooms).map((r) => (
        <g key={r.id} data-room-layer={r.id}>
          {[0, 3, 1].map((edge) => {
            const s = side(r, edge)
            if (
              rooms.some(
                (q) => q !== r && boundary(q, s) && ((edge === 0 && q.y < r.y) || (edge === 3 && q.x < r.x)),
              )
            )
              return null
            return perimeter(r, edge, items)
          })}
          {r.use === 'ward' && !r.sideBed && r.w >= 370 && <Fittings r={r} items={items} />}
          {r.connector && <Landing room={r} />}
          {objects
            .filter((o) => insideRoom(r, o))
            .sort((a, b) => a.y + a.d - b.y - b.d)
            .map((o) => (
              <Furniture o={o} key={o.id} />
            ))}
          {perimeter(r, 2, items)}
          {r.use === 'ward' && !r.sideBed && r.w >= 370 && (
            <g
              transform={'translate(' + xy(r.x + r.w * 0.48, r.y + r.d).join(' ') + ') skewY(-5)'}
              pointerEvents="none"
            >
              <rect x="-32" y="-75" width="64" height="34" rx="4" fill="#e9dfd1" filter="url(#hdrops)" />
              <text textAnchor="middle" fontWeight="700" fontSize="22" y="-51" fill="#213d38">
                {r.code.replace(/^R/, '')}
              </text>
            </g>
          )}
        </g>
      ))}
      {objects
        .filter((o) => !rooms.some((r) => insideRoom(r, o)))
        .map((o) => (
          <Furniture o={o} key={o.id} />
        ))}
      {items
        .filter((o) => o.kind === 'wall')
        .map((o) => (
          <g key={o.id} data-id={o.id}>
            <Wall o={o} />
          </g>
        ))}
      {items
        .filter((o) => issues.some((e) => e.id === o.id))
        .map((o) => (
          <polygon
            key={o.id}
            points={footprint(placementBox(o))}
            fill="#fc6b451f"
            stroke="#d14729"
            strokeWidth={3 * unit}
            pointerEvents="none"
          />
        ))}
      {!mini &&
        !state &&
        rooms
          .filter((r) => r.label && r.w / unit > r.label.length * 7 + 16 && r.d / unit > 48)
          .map((r) => <Badge key={r.id} label={r.label} unit={unit} x={r.x + r.w / 2} y={r.y + r.d * 0.6} />)}
      {!mini &&
        items
          .filter((o) => o.kind === 'entrance' && (state || selected !== o.id))
          .map((o) => (
            <Badge
              key={o.id}
              label={o.name}
              unit={unit}
              x={o.x + o.w / 2 + (o.d ? (o.angle === 3 ? 1 : -1) * 70 * unit : 0)}
              y={o.y + o.d / 2 + (o.w ? 40 * unit : 0)}
            />
          ))}
      {state &&
        rooms.map((r) => {
          const labels = Object.entries(state.devices)
            .filter(([, o]) => o.current === r.code && o.kind !== 'Hub')
            .map(([id]) => id)
          const active = task?.zone === r.code
          return (
            <g key={r.id} data-id={r.id}>
              <polygon
                points={footprint(r)}
                fill={active ? '#ffad502e' : labels.length ? '#00cab718' : 'transparent'}
                stroke={active ? '#f78c45' : '#168b82'}
                strokeWidth={3 * unit}
              />
              {(active || labels.length || r.w / unit > r.name.length * 8 + 20) && (
                <Badge
                  x={r.x + r.w / 2}
                  y={r.y + r.d * 0.6}
                  label={r.name + (active ? ' · ' + task.id : '')}
                  unit={unit}
                  alert={active}
                />
              )}
              {labels.length > 0 && (
                <Badge
                  x={r.x + r.w / 2}
                  y={r.y + r.d * 0.6 + 45 * unit}
                  alert={
                    !!task?.staff && task.staff === state.devices.Badge.owner && labels.includes('Badge')
                  }
                  label={labels.join(' · ')}
                  unit={unit}
                />
              )}
            </g>
          )
        })}
      {state &&
        objects
          .filter((o) => o.kind === 'hub' && unit < 2.4)
          .map((o) => (
            <Badge
              key={o.id}
              unit={unit}
              x={o.x + 24}
              y={o.y}
              label={o.code}
              alert={!state.devices[o.code]?.online}
            />
          ))}
      {walk && <Crossing walk={walk} unit={unit} />}
      {sel && !ghost && !mini && (
        <g pointerEvents="none">
          <polygon
            points={footprint(placementBox(sel))}
            fill={invalidSelection ? '#fc6b451f' : '#12e3d916'}
            stroke={invalidSelection ? '#ff7954' : '#12d7c9'}
            strokeWidth={3 * unit}
          />
          {!state && <Dims o={placementBox(sel)} unit={unit} />}
        </g>
      )}
      {ghost && (
        <g pointerEvents="none">
          {ghost.kind === 'wall' ? (
            <Wall o={ghost} ghost />
          ) : solid(ghost) ? (
            <g opacity=".72">
              <Furniture o={ghost} />
            </g>
          ) : ghost.kind === 'room' ? (
            <g opacity=".82">
              {[0, 3, 1, 2].map((i) => (
                <Wall key={i} o={side(ghost, i)} h={i === 0 ? 110 : 32} ghost />
              ))}
            </g>
          ) : (
            <Opening o={ghost} h={130} />
          )}
          <polygon
            points={outline(placementBox(ghost), ghost.kind === 'room')
              .map((p) => p.join(','))
              .join(' ')}
            fill={error ? '#ff643961' : '#26edcc61'}
            stroke={error ? '#ff6545' : '#4fffee'}
            strokeWidth={3 * unit}
          />
          {ghost.kind === 'room' && (
            <rect
              transform={matrix}
              x={ghost.x}
              y={ghost.y}
              width={Math.max(0, ghost.w)}
              height={Math.max(0, ghost.d)}
              fill="url(#hactive)"
            />
          )}
          <Dims o={placementBox(ghost)} unit={unit} raised={ghost.kind === 'room'} />
        </g>
      )}
    </svg>
  )
}
function insideRoom(r, o) {
  return (
    o.x + o.w / 2 >= r.x && o.x + o.w / 2 < r.x + r.w && o.y + o.d / 2 >= r.y && o.y + o.d / 2 < r.y + r.d
  )
}
export function Thumb({ kind }) {
  const span = spans[kind]
  if (span)
    return (
      <img
        alt=""
        src={art[kind + (kind === 'bed' || kind === 'chair' ? '1' : '0')]}
        style={{ width: (kind === 'desk' ? 128 : 119) + '%', height: (kind === 'desk' ? 158 : 138) + '%' }}
      />
    )
  const o = { x: 0, y: 0, w: 155, d: 0, kind }
  return (
    <svg viewBox="-20 -170 205 245">
      {kind === 'wall' ? (
        <Wall o={o} h={200} />
      ) : kind === 'room' ? (
        <g transform="translate(0,-90)">
          <polygon points={footprint({ ...o, d: 160 })} fill="#cec5ba" />
          {[0, 1, 3, 2].map((i) => (
            <Wall key={i} o={side({ ...o, d: 160 }, i)} h={i === 0 ? 85 : 53} />
          ))}
        </g>
      ) : (
        <Opening o={o} h={210} />
      )}
    </svg>
  )
}
