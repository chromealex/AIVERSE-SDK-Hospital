# H04 · assignments, mobile actions, shift handover, transfers, cleaning · 2026-12-05

Branch `feature/h04-work` on `feature/devices` c55353a (engine pin AIVERSE `integrate/hospital-dev-dec05` aedbdda2,
development only). Functional development with deferred visual acceptance (owner permission of H02); not acceptance.
Acceptance IDs B5–B6, B8, C2, C7; also W2 «кто чем занят».

## Model

`src/Work.h`, document `work` in the project store with its own virtual clock (`work_step`), so every timer replays
exactly. Tasks (care, delivery, custom, transfer, cleaning), shifts, mobile clients, notices, command IDs, journal of
IDs. Writes are one transaction with the H03 registry and the occupancy store.

- B5 `work_offer` to candidates, `work_accept`: first wins, another candidate gets «Task already taken».
- B6 an offered task without acceptance for `escalateMs` (5 min) gives one `unaccepted` notice to the department.
- B8 at shift end − `handoverMs` (15 min) one `handover` notice per leaving nurse with her open tasks;
  `work_handover_accept` by an incoming nurse of the department moves them.
- C2 `work_client {online:false}` or silence longer than `clientTimeoutMs` blocks every write from that `clientId`
  until `work_sync`.
- C7 `work_transfer_request` (sending side) → `work_transfer_confirm` (receiving department only) performs the H03
  placement transfer, closes the source bed and creates exactly one cleaning task; the bed is freed when cleaning is
  done or cancelled; `occupancy_set` cannot reopen a bed under cleaning.
- W2 `work_board`: staff with duty flag, current room (badge presence from «Устройства») and open tasks; active
  patients with bed and band room; H03 role filter (nurse: own department, observer: masked).

## Studio

«Задачи и смены»: view as role, virtual clock +1/+5 min, tasks with offer/accept/start/done/confirm/cancel, create task,
request transfer, «Кто чем занят», notices with handover acceptance, shifts. A blocked write shows «Сверить».

## Evidence (Linux container, build.py against the integration engine, local Medical SDK stand-in; not the Mac gate)

`tests/work.py` (B5, B6, C2, B8, C7, W2, persistence), `tests/work100.py` (100 episodes admitted, 25 nurses on 5
shifts, 300 tasks; worst work operation p95 9.8 ms in this container run), full regression suite, node 43/43,
`tests/work_panel.jsx` render smoke, full panel bundle.

## Captures needed

Two candidates and one winner; the 5-minute notice; handover at −15 min; «Сверить» after a lost connection; transfer
request, confirmation by the receiving nurse, cleaning task and bed states; «Кто чем занят» with rooms from badges.

## Next

Mac job 58; H05 (routes, reserves, flow separation and issue: lift closure 90→150 s, no trolley on stairs, two
competing reservations give one chair and an alternative).
