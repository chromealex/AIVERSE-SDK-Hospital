import React, { useState } from 'react'
import { StudioButton as B, StudioSelect as Select, StudioInput as Input } from 'studio-ui'
import { Play, Pause, StepForward, RotateCcw, Bell, Radio } from 'lucide-react'

const stages = {
  registered: 'Зарегистрирован',
  delivered: 'Доставлен · ждёт принятия',
  accepted: 'Принят',
  arrived: 'На месте · открыт',
  closed: 'Завершён вручную',
}
const time = (t) => String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(t % 60).padStart(2, '0')
const event = (id, type, value, note) => ({ id, type, value, note })
const health = (id, online, battery = 100) =>
  event(id, 'device.health', { battery, online }, id + (online ? ' · в сети' : ' · отключён'))
const step = (seconds) => ({ action: 'step', seconds, note: '+' + seconds + ' с' })
const status = {
  confirmed: 'Подтверждено',
  unknown: 'Неизвестно',
  aging: 'Нет новых данных',
  uncertain: 'Зона уточняется',
  hidden: 'Вне смены',
}
export function journalRows(recent = []) {
  return recent.map((e) => {
    const label = {
      step: '+' + e.seconds + ' с',
      move: e.id + ' → ' + e.zone,
      route: 'Маршрут ' + e.id,
      bind: 'Выдача ' + e.id,
      revoke: 'Отзыв ' + e.id,
      sample: 'Сигнал ' + e.id,
      close: 'Завершено вручную · ' + e.taskId,
      meeting: 'Встреча · ' + e.zone,
      duty: e.enabled ? 'Начало дежурства' : 'Конец дежурства',
      'device.health': e.id + (e.online ? ' · в сети' : ' · отключён'),
      'device.receipt': 'Доставка ' + e.taskId,
      'device.button': e.taskId ? 'Принятие ' + e.taskId : 'Нажатие ' + e.id,
      'rtls.zone': e.late ? 'Поздний пакет' : e.id + ' · ' + e.zone,
    }
    return [e.tick, label[e.type || e.action] || e.action]
  })
}
export function Controls({ state: s, task: t, speed, rate, run, role, reset, repeat }) {
  const hubs = Object.keys(s.devices).filter((id) => s.devices[id].kind === 'Hub')
  const offline = hubs.every((id) => !s.devices[id].online)
  const zone = s.devices.Badge.truth
  const action = (a, note) => run({ action: a, taskId: t?.id, note })
  const enter = { action: 'move', id: 'Badge', zone: s.ward, note: 'Бейдж → ' + s.ward }
  return (
    <footer className="hf-controls">
      <div className="hf-row">
        <strong>{time(s.tick)}</strong>
        {role === 'tester' && (
          <>
            <B aria-label={speed ? 'Пауза' : 'Пуск'} onClick={() => rate(speed ? 0 : 1)}>
              {speed ? <Pause /> : <Play />}
            </B>
            <B
              aria-label="Шаг"
              onClick={() => {
                rate(0)
                run(step(1))
              }}
            >
              <StepForward />
            </B>
            {[1, 5, 20].map((k) => (
              <B key={k} aria-pressed={speed === k} onClick={() => rate(k)}>
                {k}×
              </B>
            ))}
            <B title="Начать новый прогон" aria-label="Сброс" onClick={reset}>
              <RotateCcw />
            </B>
            <B onClick={() => run(step(5))}>+5 с</B>
            <B onClick={() => run(step(19))}>+19 с</B>
            <B onClick={() => run(hubs.map((id) => health(id, offline)))}>
              {offline ? 'Включить шлюзы' : 'Отключить шлюзы'}
            </B>
          </>
        )}
      </div>
      <div className="hf-row">
        {t && Object.values(s.tasks).filter((q) => q.stage !== 'closed').length > 1 && (
          <strong>
            {t.id} · {t.zone}
          </strong>
        )}
        {role === 'tester' && (
          <>
            <B
              className="hf-primary"
              onClick={() =>
                run(
                  event(
                    'Band',
                    'device.button',
                    { pressId: crypto.randomUUID?.() || String(Date.now()) },
                    'Нажатие Band',
                  ),
                )
              }
            >
              <Bell />
              Вызов
            </B>
            <B disabled={!repeat} onClick={() => run({ type: 'device.button', repeat: true })}>
              Повтор пакета
            </B>
            {t?.stage === 'registered' && (
              <B onClick={() => run(event('Badge', 'device.receipt', { taskId: t.id }, 'Доставка ' + t.id))}>
                Доставить
              </B>
            )}
            {t?.stage === 'delivered' && (
              <B
                onClick={() =>
                  run(event('Badge', 'device.button', { taskId: t.id, action: 'accept' }, 'Принятие ' + t.id))
                }
              >
                Принять с Badge
              </B>
            )}
            {zone !== s.ward && <B onClick={() => run(enter)}>В палату</B>}
            {zone && (
              <B
                onClick={() =>
                  run({
                    ...event(
                      'Badge',
                      'rtls.zone',
                      { zone, hub: hubs.find((id) => s.devices[id].owner === zone) },
                      'Поздний пакет',
                    ),
                    late: 25,
                  })
                }
              >
                Старый пакет
              </B>
            )}
            <B onClick={() => run({ action: 'sample', id: 'Badge', note: 'Сигнал Badge' })}>Сигнал</B>
          </>
        )}
        {t?.stage === 'arrived' && (
          <B className="hf-primary" onClick={() => action('close', 'Завершено вручную')}>
            Завершить
          </B>
        )}
        {!t && <small>Нет открытых вызовов</small>}
      </div>
    </footer>
  )
}
export function Monitor({
  state: s,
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
}) {
  const [id, device] = useState('Badge'),
    d = s.devices[id]
  const room = s.plan.items.find((o) => o.id === selected && o.kind === 'room')
  const tasks = Object.values(s.tasks).sort((a, b) => Number(b.id.slice(1)) - Number(a.id.slice(1)))
  const [owner, bind] = useState('staff-02')
  const receivers = Object.entries(s.devices).filter(([, o]) => o.kind === 'Hub')
  const stamp = s.devices.Badge
  return (
    <>
      <div className="hf-row">
        <h2>Смена №{doc.run}</h2>
        <small>
          № {doc.seq} · {latency} мс
        </small>
      </div>
      <Select aria-label="Режим" value={role} onChange={(e) => changeRole(e.target.value)}>
        <option value="tester">Испытатель</option>
        <option value="coordinator">Координатор</option>
      </Select>
      {room && (
        <section>
          <h3>
            {room.name} · {room.code}
          </h3>
          <p>
            {Object.entries(s.devices)
              .filter(([, v]) => v.current === room.code)
              .map(([key]) => key)
              .join(' · ') || 'Нет подтверждённых устройств'}
          </p>
        </section>
      )}
      <h3>Вызовы · {tasks.filter((t) => t.stage !== 'closed').length}</h3>
      {!tasks.length && <p>Ожидание нажатия Band</p>}
      {tasks.map((t) => (
        <section key={t.id} data-task={t.id} className={'hf-task ' + t.stage}>
          <B
            aria-pressed={task?.id === t.id}
            onClick={() => {
              if (t.stage !== 'closed') selectTask(t.id)
              focusTask(t.zone)
            }}
          >
            <span>
              {t.id} · {t.zone}
            </span>
            <span>Нажатий · {t.count}</span>
          </B>
          <strong>{stages[t.stage]}</strong>
          {tasks.length > 1 && <small>{t.episode}</small>}
          <small>{t.staff || 'Исполнитель не назначен'}</small>
          <small>
            {[
              ['created', 'Создан'],
              ['delivered', 'Доставлен'],
              ['accepted', 'Принят'],
              ['arrived', 'Прибытие'],
              ['closed', 'Закрыт'],
            ]
              .filter(([k]) => safetime(t[k]))
              .map(([k, v]) => v + ' ' + time(t[k]))
              .join(' · ')}
          </small>
          {t.meeting && <p>Встреча · {t.meeting}</p>}
          {t.stage !== 'closed' && !stamp.current && (
            <B
              onClick={() =>
                run({ action: 'meeting', taskId: t.id, zone: s.hall, note: 'Встреча в коридоре' })
              }
            >
              Встреча в коридоре
            </B>
          )}
        </section>
      ))}
      {role === 'tester' && stamp.walk && (
        <section className="hf-signal hf-walk">
          <h3>Модель · Badge</h3>
          <strong>
            {stamp.truth} · {stamp.walk.elapsed} из 20 с
          </strong>
          <small>
            {stamp.walk.start.zone} → {stamp.walk.end.zone} → {stamp.walk.start.zone}
          </small>
          <small>
            X {stamp.walk.point.x} см · Y {stamp.walk.point.y} см
          </small>
        </section>
      )}
      <section className="hf-signal">
        <h3>
          <Radio size={16} /> Badge · {status[stamp.status]}
        </h3>
        {task?.staff && (
          <small>
            {task.id} · {task.staff === stamp.owner ? 'Бейдж исполнителя' : 'Бейдж исполнителя не привязан'}
          </small>
        )}
        {stamp.zone && (
          <span>
            {stamp.current ? 'Зона' : 'Последняя зона'} · {stamp.zone} в {time(stamp.last)}
          </span>
        )}
        {receivers.length > 5 ? (
          <details>
            <summary>
              Шлюзы · {receivers.filter(([, o]) => o.online).length} из {receivers.length} на связи
            </summary>
            <small>{receivers.map(([id, o]) => id + (o.online ? ' ✓' : ' ×')).join('　')}</small>
          </details>
        ) : (
          <small>Шлюзы · {receivers.map(([id, o]) => id + (o.online ? ' ✓' : ' ×')).join('　')}</small>
        )}
        {Object.keys(s.gaps).length > 0 && <small>Запрошен снимок · {Object.keys(s.gaps).join(', ')}</small>}
      </section>
      {role === 'tester' && (
        <>
          <section className="hf-journal">
            <h3>Журнал смены</h3>
            {log.map(([tick, m], i) => (
              <div key={i}>
                <time>{time(tick)}</time>
                {m}
              </div>
            ))}
            <B onClick={() => run({ action: 'replay', note: 'Повтор подтверждён' })}>Проверить повтор</B>
          </section>
          <details>
            <summary>Эмулятор устройств</summary>
            <div className="hf-fields">
              <Select
                value={id}
                onChange={(e) => {
                  device(e.target.value)
                  bind(
                    e.target.value === 'Badge'
                      ? 'staff-02'
                      : e.target.value === 'Band'
                        ? 'episode-205'
                        : 'item-01',
                  )
                }}
              >
                {Object.keys(s.devices).map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </Select>
              <small>
                {d.owner || 'Не выдано'} · {d.battery}% · {d.online ? 'На связи' : 'Отключено'} ·{' '}
                {time(d.sent)}
              </small>
              <small>
                Истина · {d.truth || '—'}　 Оценка · {d.current || '—'}　 Поток · {d.stream}
              </small>
              <B onClick={() => run(health(id, !d.online))}>{d.online ? 'Отключить' : 'Подключить'}</B>
              <B onClick={() => run(health(id, true, d.battery === 100 ? 5 : 100))}>
                {d.battery === 100 ? 'Разрядить до 5%' : 'Зарядить'}
              </B>
              {d.kind !== 'Hub' && (
                <>
                  <Input aria-label="Код привязки" value={owner} onChange={(e) => bind(e.target.value)} />
                  <B onClick={() => run({ action: 'bind', id, owner, ttl: 28800, note: 'Выдача ' + id })}>
                    Выдать / заменить
                  </B>
                  <B onClick={() => run({ action: 'revoke', id, note: 'Отзыв ' + id })}>Отозвать</B>
                  {d.route?.length > 0 && <small>Маршрут · {d.route.join(' → ')}</small>}
                  {s.links
                    .filter((e) => [e.from, e.to].includes(d.truth))
                    .map((e) => {
                      const zone = e.from === d.truth ? e.to : e.from
                      return (
                        <div className="hf-extra" key={e.door || [e.kind,e.connectorId || e.passageId || '',e.from,e.to].join(':')}>
                          <B onClick={() => run({ action: 'move', id, zone, note: id + ' → ' + zone })}>
                            Перейти · {zone}
                          </B>
                          <B
                            title={e.door || e.kind}
                            onClick={() =>
                              run({
                                action: 'route',
                                id,
                                path: [zone, d.truth],
                                ...(id === 'Badge' && e.door ? { door: e.door } : {}),
                                note: 'Маршрут ' + id,
                              })
                            }
                          >
                            Туда и обратно · {zone}
                          </B>
                        </div>
                      )
                    })}
                </>
              )}
              <B onClick={() => run({ action: 'duty', enabled: !s.onDuty, note: 'Статус сотрудника' })}>
                {s.onDuty ? 'Сотрудник вне смены' : 'Начать дежурство'}
              </B>
            </div>
          </details>
        </>
      )}
    </>
  )
}
function safetime(t) {
  return Number.isFinite(t)
}
