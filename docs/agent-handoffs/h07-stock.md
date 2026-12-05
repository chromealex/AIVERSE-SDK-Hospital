# H07 · stock, queue, guest path, voice actions · 2026-12-05

Branch `feature/h07-stock` on `feature/h06-history` bb50556 (engine pin AIVERSE `integrate/hospital-dev-dec05`,
development only). Functional development with deferred visual acceptance; not acceptance. IDs C11, microphone
failure, repeated write-off.

## Change

- `src/Stock.h`, document `stock`: items with quantity and minimum; `stock_use` idempotent by command ID; one open
  replenishment request per item until `stock_receive`; queues with ticket codes (`queue_join`, `queue_call`,
  `queue_board` — codes only); two-phase voice actions (`voice_propose` with `micAvailable`, `voice_confirm`,
  `voice_cancel`; only `stock_use` intents for now).
- `src/Site.h` router filter gets the edge endpoints; `src/Flow.h` `guest_route` = visitor flow that never passes
  through patient wards or rooms listed by `flow_guest_restrict` (it may start or end there).
- Studio «Склад и очередь». Voice: the device's own dictation fills a text field (ordinary text editing); the panel
  parses «списать 2 GLV-M» / «use 2 GLV-M» and asks for confirmation. Capturing the microphone inside Studio is NOT
  implemented yet. The engine side exists since InputFlow Stage 66 (AIVERSE `feature/inputflow-voice-dec05`:
  `Device::Voice`, `VoiceGrammar`, `VoiceInput`); the panel switches to it after Stage 67 (Studio Web voice transport
  and a native macOS recognizer) — then «списать N <item>» becomes a Voice-bound Action that still opens the same
  confirmation.

## Evidence (Linux container, local Medical SDK stand-in; not the Mac gate)

`tests/stock.py`: one request across several write-offs, repeated write-off ignored and a conflicting one refused,
new request only after receipt; guest path avoids the shorter route through the ward, restricted rooms and
staff-only doors; anonymized board; cancel and missing microphone keep the state, a confirmed write-off happens once
even when delivered twice. Full regression, node 45/45, `tests/stock_panel.jsx` smoke, panel bundle.

## Next

Mac job 61. H08 needs the bench (2–3 wristbands, gateways). H09 needs the institution's admission. D01–D09 and
owner wishes W1–W10 per docs/hospital-sdk-plan.md.
