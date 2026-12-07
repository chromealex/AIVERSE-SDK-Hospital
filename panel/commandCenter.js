export const overviewRoles = ['coordinator','tester']
export function canOpenCommandCenter(role) { return overviewRoles.includes(role) }
export const bedStates = [
  ['occupied','Занято'],['free','Свободно'],['closed','Закрыто'],['unknown','Неизвестно']
]
export function occupancyPercent(beds) {
  if (!beds || beds.unknown !== 0 || !Number.isSafeInteger(beds.capacity) || beds.capacity <= 0 ||
      !Number.isSafeInteger(beds.percentTenths) || beds.percentTenths<0 || beds.percentTenths>1000) return null
  return beds.percentTenths/10
}
export function bedSegments(beds) {
  if (!beds || !Number.isSafeInteger(beds.total) || beds.total<=0) return []
  if (bedStates.some(([key])=>!Number.isSafeInteger(beds[key]) || beds[key]<0) ||
      bedStates.reduce((sum,[key])=>sum+beds[key],0)!==beds.total) return []
  return bedStates.map(([key,label])=>({key,label,count:beds[key],percent:100*beds[key]/beds.total}))
}
export function attentionItems(snapshot) {
  if (!snapshot) return []
  const checks=[
    ['unknownBeds','Койки без подтверждённого статуса',snapshot.beds?.unknown],
    ['escalated','Открытые эскалированные задачи',snapshot.escalatedOpenTasks],
    ['queues','Ожидающие в очередях',snapshot.waiting],
    ['stock','Позиций ниже минимума',snapshot.lowStockItems],
    ['equipment','Оборудование с просроченной проверкой',snapshot.overdueEquipment],
    ['connectors','Закрытые переходы',snapshot.closedConnectors],
    ['rates','Завершённые задачи без тарифа',snapshot.finance?.tasksWithoutRate]
  ]
  return checks.filter(([, ,count])=>Number.isSafeInteger(count)&&count>0).map(([id,label,count])=>({id,label,count}))
}
export function commandCenterRequest(role,windowMinutes) {
  if (!canOpenCommandCenter(role)) throw new Error('Coordinator required')
  if (windowMinutes === '' || !Number.isSafeInteger(Number(windowMinutes)) || Number(windowMinutes)<1 || Number(windowMinutes)>10080)
    throw new Error('Интервал от 1 до 10080 минут')
  return {action:'command_center_read',role,source:'demo',windowMinutes:Number(windowMinutes)}
}
export function snapshotIsCurrent(snapshot,requestedWindow) {
  return !!snapshot && snapshot.requestedWindowMinutes===Number(requestedWindow)
}
