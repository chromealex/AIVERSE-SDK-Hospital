import React, {useEffect, useState} from 'react'
import {StudioButton as B, StudioInput as Input, createPanelVoice} from 'studio-ui'
import {parseVoice, low} from './stock.js'

const uid = () => (globalThis.crypto?.randomUUID?.() || String(Date.now()) + Math.random()).slice(0, 64)
// H07: stock with replenishment, anonymized queue board and confirmed voice write-offs.
// Spoken write-offs go through the engine's InputFlow voice (studio.panelInput.voice): the panel registers phrases,
// push-to-talk runs the OS recognizer in the native host, and only a matched InputFlow voice event proposes an action,
// which still needs confirmation. Without a recognizer the text field (device dictation) remains.
export const VOICE_COMMANDS = [{id: 1, name: 'stock_use', patterns: ['списать {qty:number} {item:text}', 'спиши {qty:number} {item:text}',
  'use {qty:number} {item:text}', 'write off {qty:number} {item:text}']}]
export function Stock({api, invoke, role, close, initial}) {
  const [data, setData] = useState(initial?.data ?? null), [board, setBoard] = useState(initial?.board ?? null)
  const [form, setForm] = useState({}), [proposal, setProposal] = useState(initial?.proposal ?? null)
  const [pending, busy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('')
  const full = role === 'coordinator' || role === 'tester', write = role !== 'observer'
  const refresh = async () => { setData(await api({action: 'stock_read', role})); setBoard(await api({action: 'queue_board', role})) }
  async function act(args, ok, after) {
    if (pending) return
    busy(true); setError(''); setNotice('')
    try { const r = await api({...args, role, commandId: uid()}); after?.(r); await refresh(); if (ok) setNotice(typeof ok === 'function' ? ok(r) : ok) }
    catch (e) { setError(e.message) } finally { busy(false) }
  }
  useEffect(() => { if (!initial) refresh().catch(e => setError(e.message)) }, [role])
  const [talk, setTalk] = useState(initial?.talk ?? null), voiceRef = React.useRef(null)
  const dataRef = React.useRef(data)
  dataRef.current = data
  useEffect(() => {
    if (!invoke || initial) return
    const v = createPanelVoice(invoke, {panel: 'hospital-sdk', viewport: 'stock',
      onEvents: events => {
        for (const e of events) if (e.kind === 'voice' && e.name === 'stock_use') {
          const parsed = parseVoice(`use ${e.amount} ${e.slots?.item || ''}`, dataRef.current?.items || [])
          if (parsed) act({action: 'voice_propose', ...parsed}, 'Подтвердите действие', r => setProposal(r.proposal))
          else setError('Позиция «' + (e.slots?.item || '') + '» не найдена')
        }
      },
      onPhase: r => { setTalk(r); if (r.phase === 'done' && r.error) setError('Микрофон: ' + r.error) },
      onError: e => setError(e.message || String(e))})
    voiceRef.current = v
    v.grammar(VOICE_COMMANDS).catch(() => setTalk({supported: false, phase: 'idle', events: []}))
    return () => { v.cancel() }
  }, [invoke])
  const voice = data ? parseVoice(form.voice, data.items) : null
  return <div className="hf-backdrop" onClick={() => !pending && close()}>
    <section role="dialog" aria-label="Склад и очередь" onClick={e => e.stopPropagation()} className="hf-revisions hf-registry hf-stock">
      <div className="hf-row"><h2>Склад и очередь</h2><B disabled={pending} onClick={close}>Закрыть</B></div>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {data && <>
        <h3>Склад</h3>
        <div className="hf-revision-delta">{data.items.map(i => <div key={i.sku} className="hf-registry-row" data-sku={i.sku}>
          <span><strong>{i.name}</strong> · {i.qty} {i.unit} · минимум {i.min}{low(i) && ' · мало'}</span>
          {write && <B disabled={pending || i.qty < 1} onClick={() => act({action: 'stock_use', sku: i.sku, qty: 1}, 'Списано')}>Списать 1</B>}
        </div>)}</div>
        <h3>Пополнение</h3>
        <div className="hf-revision-delta">{data.requests.filter(r => r.status === 'open').map(r => <div key={r.id} className="hf-registry-row" data-request={r.id}>
          <span>{r.id} · {r.sku} · {r.qty}</span>
          {full && <B disabled={pending} onClick={() => act({action: 'stock_receive', requestId: r.id, qty: r.qty}, 'Получено')}>Получить</B>}
        </div>)}{!data.requests.some(r => r.status === 'open') && <p>Запросов нет</p>}</div>
        {full && <div className="hf-row">
          <Input aria-label="Код позиции" placeholder="Код" value={form.sku || ''} onChange={e => setForm({...form, sku: e.target.value})}/>
          <Input aria-label="Название позиции" placeholder="Название" value={form.name || ''} onChange={e => setForm({...form, name: e.target.value})}/>
          <Input aria-label="Количество" type="number" value={form.qty ?? 0} onChange={e => setForm({...form, qty: e.target.value})}/>
          <Input aria-label="Минимум" type="number" value={form.min ?? 0} onChange={e => setForm({...form, min: e.target.value})}/>
          <B disabled={pending || !form.sku || !form.name} onClick={() => act({action: 'stock_set', sku: form.sku.trim(), name: form.name.trim(),
            qty: Number(form.qty || 0), min: Number(form.min || 0)}, 'Позиция сохранена')}>Сохранить позицию</B>
        </div>}
        {write && <>
          <h3>Голосовое действие</h3>
          <small>Нажмите «Говорить» и скажите, например, «списать 2 GLV-M», или продиктуйте фразу в поле. Действие выполняется только после подтверждения.</small>
          {invoke && talk?.supported !== false && <div className="hf-row">
            {['starting', 'listening', 'finishing'].includes(talk?.phase)
              ? <><span role="status">{talk.phase === 'finishing' ? 'Распознаю…' : 'Слушаю…'} {talk.text || ''}</span>
                  <B onClick={() => voiceRef.current?.stop()}>Готово</B><B onClick={() => voiceRef.current?.cancel()}>Отменить</B></>
              : <B disabled={pending} onClick={() => voiceRef.current?.start(navigator.language?.startsWith('ru') ? 'ru' : 'en')}>Говорить</B>}
          </div>}
          <div className="hf-row">
            <Input aria-label="Фраза" value={form.voice || ''} onChange={e => setForm({...form, voice: e.target.value})}/>
            <B disabled={pending || !voice} onClick={() => act({action: 'voice_propose', ...voice}, 'Подтвердите действие', r => setProposal(r.proposal))}>Распознать</B>
          </div>
          {proposal && proposal.status === 'proposed' && <p className="hf-row" data-voice={proposal.id}>Списать {proposal.qty} × {proposal.sku}?
            <B disabled={pending} onClick={() => act({action: 'voice_confirm', voiceId: proposal.id}, 'Списано', r => setProposal(r.proposal))}>Подтвердить</B>
            <B disabled={pending} onClick={() => act({action: 'voice_cancel', voiceId: proposal.id}, 'Отменено, ничего не изменилось', r => setProposal(r.proposal))}>Отменить</B></p>}
        </>}
      </>}
      {board && <>
        <h3>Табло очереди</h3>
        <div className="hf-revision-delta">{board.points.map(p => <div key={p.point} className="hf-registry-row" data-point={p.point}>
          <span><strong>{p.point}</strong> · вызывается {p.calling || '—'}{p.desk && ` · окно ${p.desk}`} · ожидают {p.waiting}</span>
          {write && <B disabled={pending} onClick={() => act({action: 'queue_join', point: p.point}, r => 'Талон ' + r.ticket)}>Талон</B>}
          {write && <B disabled={pending || !p.waiting} onClick={() => act({action: 'queue_call', point: p.point}, r => 'Вызван ' + r.ticket)}>Вызвать</B>}
        </div>)}</div>
        {write && <div className="hf-row">
          <Input aria-label="Пункт очереди" placeholder="Пункт (например, Lab)" value={form.point || ''} onChange={e => setForm({...form, point: e.target.value})}/>
          <B disabled={pending || !form.point} onClick={() => act({action: 'queue_join', point: form.point.trim()}, r => 'Талон ' + r.ticket)}>Новый талон</B>
        </div>}
      </>}
    </section>
  </div>
}
