// Independent, preview-only check of the narrow IFC stepped-solid contract.
const TOL=.001
const near=(a,b)=>Math.abs(a-b)<=TOL
const vector=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite)
const edge=e=>Array.isArray(e)&&e.length===2&&e.every(p=>vector(p,3))
const same=(a,b)=>a.every((v,i)=>near(v,b[i]))
const inside=(e,b)=>e.every(p=>p[0]>=b[0]-TOL&&p[0]<=b[2]+TOL&&p[1]>=b[1]-TOL&&p[1]<=b[3]+TOL&&near(p[2],b[4]))
function matches(ring,expected){
  for(const order of [ring,[...ring].reverse()])for(let i=0;i<order.length;i++)
    if(expected.every((p,j)=>same(p,order[(i+j)%order.length])))return true
  return false
}
function validate(g,d,low,high){
  const n=d.risers,h=d.riserHeightM,t=d.treadLengthM
  if(!g||g.source!=='ifc-stepped-profile-extrusion'||!Number.isInteger(n)||n<1||n>256||d.treads!==n||
    ![h,t].every(v=>Number.isFinite(v)&&v>2*TOL&&v<=2)||!Array.isArray(g.profileM)||g.profileM.length!==2*n+2||
    !g.profileM.every(p=>vector(p,3))||!vector(g.extrusionM,3)||!edge(g.lowerEdgeM)||!edge(g.upperEdgeM)||
    !vector(low,6)||!vector(high,6)||![low,high].every(b=>b[0]<b[2]&&b[1]<b[3]&&b[4]<b[5])||
    !Number.isFinite(g.widthM)||!Number.isFinite(g.runM)||!near(g.runM,n*t))return null
  const p=g.profileM,e=g.extrusionM
  for(const axis of [0,1]){
    const cross=1-axis,w=e[cross],c=p[0][cross]
    if(Math.abs(w)<=TOL||Math.abs(w)>50||Math.abs(e[axis])>TOL||Math.abs(e[2])>TOL||!near(Math.abs(w),g.widthM)||p.some(q=>!near(q[cross],c)))continue
    for(const sign of [1,-1]){
      const start=Math.min(...p.map(q=>q[axis]*sign))*sign,z=Math.min(...p.map(q=>q[2]))
      const expected=[[0,0]]
      for(let i=0;i<n;i++)expected.push([i*t,(i+1)*h],[(i+1)*t,(i+1)*h])
      expected.push([n*t,0])
      const ring=p.map(q=>[(q[axis]-start)*sign,q[2]-z])
      if(!matches(ring,expected))continue
      const makeEdge=(a,b)=>{const u=[0,0,b];u[axis]=a;u[cross]=c;const v=[...u];v[cross]+=w;return [u,v]}
      const bottom=makeEdge(start,z),top=makeEdge(start+sign*n*t,z+n*h)
      if(!bottom.every((v,i)=>same(v,g.lowerEdgeM[i]))||!top.every((v,i)=>same(v,g.upperEdgeM[i]))||!inside(bottom,low)||!inside(top,high))continue
      return {widthM:Math.abs(w),runM:n*t,riseM:n*h,axis:axis===0?'X':'Y',sign,profile: ring}
    }
  }
  return null
}
export function inspectStairGeometry(records,dimensionEvidence,items,spaces){
  const dims=new Map(dimensionEvidence.map(d=>[d.id,d])),raw=new Map(spaces.map(s=>[s.id,s.bounds])),groups=new Map()
  for(const o of items)if(o.ifcConnectorId){const a=groups.get(o.ifcConnectorId)??[];a.push(o);groups.set(o.ifcConnectorId,a)}
  const evidence=[],diagnostics=[]
  for(const r of [...records].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0)){
    if(r.stairGeometry===undefined||!groups.has(r.id))continue
    const d=dims.get(r.id),g=[...groups.get(r.id)].sort((a,b)=>a.level-b.level)
    const result=d&&g.length===2?validate(r.stairGeometry,d,raw.get(g[0].ifcGlobalId),raw.get(g[1].ifcGlobalId)):null
    if(result)evidence.push({id:r.id,...result})
    else diagnostics.push({id:r.id,reason:'Геометрия лестничного марша IFC не согласуется с исходными площадками или размерами'})
  }
  return {evidence,diagnostics}
}
