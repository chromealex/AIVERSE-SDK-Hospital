import { buildingOf, mainBuilding, sameFloor } from './plan.js'

export const chunkSize = 98304
export const maxChunks = 32
export const maxEncoded = chunkSize * maxChunks
export const maxPixels = 4096
export const heightCm = ref => ref.widthCm * ref.pixelHeight / ref.pixelWidth
export const findUnderlay = (plan, building, level) =>
  (plan.underlays || []).find(o => buildingOf(o) === building && o.level === level)
export function setUnderlay(plan, building, level, ref) {
  const others = (plan.underlays || []).filter(o => !sameFloor(o, {building,level}))
  return {...plan,underlays:ref ? [...others,{...ref,level,...(building===mainBuilding?{}:{building})}] : others}
}
// Two unsnapped world points on the current image; retain the first anchor.
export function calibrate(ref, a, b, distanceCm) {
  if (![...a,...b,distanceCm].every(Number.isFinite) || distanceCm < 10 || distanceCm > 100000) return null
  const contains = ([x,y]) => x >= ref.x && y >= ref.y && x <= ref.x+ref.widthCm && y <= ref.y+heightCm(ref)
  if (!contains(a) || !contains(b)) return null
  const span = Math.hypot(b[0]-a[0], b[1]-a[1])
  if (span < 1) return null
  const widthCm = Math.round(ref.widthCm * distanceCm / span)
  if (widthCm < 10 || widthCm > 100000) return null
  const scale = widthCm/ref.widthCm
  const x = Math.round(a[0]-(a[0]-ref.x)*scale), y = Math.round(a[1]-(a[1]-ref.y)*scale)
  if (Math.abs(x)>100000 || Math.abs(y)>100000 || widthCm*ref.pixelHeight/ref.pixelWidth > 100000) return null
  return {...ref,x,y,widthCm,calibrated:true}
}
export async function importRaster(file) {
  if (!file || file.size > 32*1024*1024) throw Error('Файл больше 32 МиБ')
  const signature = new Uint8Array(await file.slice(0,8).arrayBuffer())
  const png = [137,80,78,71,13,10,26,10].every((v,i)=>signature[i]===v)
  const jpeg = signature[0]===255 && signature[1]===216 && signature[2]===255
  if (!png && !jpeg) throw Error('Выберите PNG или JPEG. PDF сначала преобразуйте в PNG.')
  const url=URL.createObjectURL(file)
  try {
    const img=new Image()
    await new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=()=>reject(Error('Не удалось прочитать изображение'));img.src=url})
    if (!img.naturalWidth || !img.naturalHeight || img.naturalWidth*img.naturalHeight>64*1024*1024) throw Error('Недопустимый размер изображения')
    const canvas=document.createElement('canvas'), scale=Math.min(1,maxPixels/Math.max(img.naturalWidth,img.naturalHeight))
    canvas.width=Math.max(1,Math.round(img.naturalWidth*scale))
    canvas.height=Math.max(1,Math.round(img.naturalHeight*scale))
    const ctx=canvas.getContext('2d')
    if (!ctx) throw Error('Canvas недоступен')
    ctx.fillStyle='#fff'
    ctx.fillRect(0,0,canvas.width,canvas.height)
    ctx.drawImage(img,0,0,canvas.width,canvas.height)
    let data=png ? canvas.toDataURL('image/png') : canvas.toDataURL('image/jpeg',.92)
    if (data.length>maxEncoded) for (const q of [.9,.75,.55]) {
      data=canvas.toDataURL('image/jpeg',q)
      if (data.length<=maxEncoded) break
    }
    const match=/^data:(image\/(?:png|jpeg));base64,([A-Za-z0-9+/]+={0,2})$/.exec(data)
    if (!match || match[2].length>maxEncoded) throw Error('Слишком подробный чертёж — уменьшите изображение')
    const chunks=[]
    for(let i=0;i<match[2].length;i+=chunkSize) chunks.push(match[2].slice(i,i+chunkSize))
    return {mime:match[1],chunks,pixelWidth:canvas.width,pixelHeight:canvas.height}
  } finally {URL.revokeObjectURL(url)}
}
export async function storeRaster(api, assetId, raster) {
  const {mime,chunks,pixelWidth,pixelHeight}=raster
  for (let index=0;index<chunks.length;index++)
    await api({action:'underlay_put',assetId,mime,pixelWidth,pixelHeight,count:chunks.length,index,data:chunks[index]})
  return {assetId,pixelWidth,pixelHeight,x:0,y:0,widthCm:Math.min(2000,Math.floor(100000*pixelWidth/pixelHeight)),opacity:55,calibrated:false}
}
export async function readRaster(api, ref) {
  const first=await api({action:'underlay_get',assetId:ref.assetId,index:0})
  if (!['image/png','image/jpeg'].includes(first.mime) || !Number.isInteger(first.count) || first.count<1 || first.count>maxChunks ||
    first.pixelWidth!==ref.pixelWidth || first.pixelHeight!==ref.pixelHeight) throw Error('Некорректная подложка')
  const chunks=[first.data]
  for(let index=1;index<first.count;index++) {
    const next=await api({action:'underlay_get',assetId:ref.assetId,index})
    chunks.push(next.data)
  }
  const data=chunks.join('')
  if(data.length>maxEncoded || !/^[A-Za-z0-9+/]+={0,2}$/.test(data)) throw Error('Некорректное изображение')
  return 'data:'+first.mime+';base64,'+data
}
