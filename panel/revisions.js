// Plans are JSON values. Compare object keys canonically but preserve array order.
function canonical(value) {
  if(Array.isArray(value)) return value.map(canonical)
  if(value && typeof value==='object') return Object.fromEntries(Object.keys(value).sort().filter(k=>value[k]!==undefined).map(k=>[k,canonical(value[k])]))
  return value
}
export const equalPlan=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b))
const byId=plan=>new Map((plan?.items||[]).map(o=>[o.id,o]))
export function comparePlans(before,after) {
  const a=byId(before),b=byId(after),rows=[]
  for(const id of new Set([...a.keys(),...b.keys()])) {
    const x=a.get(id),y=b.get(id)
    if(!equalPlan(x,y)) rows.push({id,code:y?.code||x?.code||id,kind:!x?'added':!y?'removed':'changed',
      fields:x&&y?[...new Set([...Object.keys(x),...Object.keys(y)])].filter(k=>!equalPlan(x[k],y[k])):[]})
  }
  for(const key of new Set([...Object.keys(before||{}),...Object.keys(after||{})]))
    if(key!=='items'&&!equalPlan(before?.[key],after?.[key])) rows.push({id:'metadata:'+key,code:key,kind:'changed',fields:[key]})
  if(!equalPlan((before?.items||[]).filter(o=>b.has(o.id)).map(o=>o.id),(after?.items||[]).filter(o=>a.has(o.id)).map(o=>o.id)))
    rows.push({id:'metadata:order',code:'Порядок объектов',kind:'changed',fields:['order']})
  return rows
}
// Deliberately conservative: a whole object or metadata collection is one
// merge unit. Concurrent edits to the same unit require an explicit choice.
export function mergePlans(base,local,remote,choices={}) {
  if(!base||!local||!remote) return {plan:null,conflicts:[{key:'base',label:'Нет общей сохранённой ревизии'}]}
  const conflicts=[]
  function choose(key,label,b,l,r) {
    if(equalPlan(l,r)) return l
    if(equalPlan(l,b)) return r
    if(equalPlan(r,b)) return l
    if(choices[key]==='local') return l
    if(choices[key]==='remote') return r
    conflicts.push({key,label,local:l,remote:r})
    return r
  }
  const a=byId(base),l=byId(local),r=byId(remote),resolved=new Map()
  for(const id of new Set([...r.keys(),...l.keys(),...a.keys()])) {
    const value=choose('item:'+id,l.get(id)?.code||r.get(id)?.code||id,a.get(id),l.get(id),r.get(id))
    if(value!==undefined) resolved.set(id,value)
  }
  const shared=new Set([...a.keys()].filter(id=>l.has(id)&&r.has(id)&&resolved.has(id)))
  const order=p=>(p.items||[]).map(o=>o.id).filter(id=>shared.has(id))
  const chosenOrder=choose('order','Порядок объектов',order(base),order(local),order(remote))
  // Retain remote ordering and insert local-only additions at the end.
  // If the local side reordered shared objects, replace their slots.
  const ids=[...resolved.keys()]
  let i=0
  const items=ids.map(id=>resolved.get(shared.has(id)?chosenOrder[i++]:id))
  const merged={items}
  for(const k of new Set([...Object.keys(base),...Object.keys(local),...Object.keys(remote)])) {
    if(k==='items') continue
    const v=choose('field:'+k,k,base[k],local[k],remote[k])
    if(v!==undefined) Object.defineProperty(merged,k,{value:v,enumerable:true,writable:true,configurable:true})
  }
  return {plan:conflicts.length?null:merged,conflicts}
}
