# H05 · routes, reserves, flow separation and issue · 2026-12-05

Branch `feature/h05-flow` on `feature/h04-work` 2d9ad0f (engine pin AIVERSE `integrate/hospital-dev-dec05` aedbdda2,
development only). Functional development with deferred visual acceptance; not acceptance. Acceptance IDs C4–C6.

## Change

- `src/Site.h`: the campus router takes an optional connector filter (no behaviour change without it).
- `src/Flow.h`, document `flow`: closures of connectors (lift/stairs shafts, doors, campus passages), flow rules
  (patient, staff, visitor, infectious, clean, dirty, supply), reservations of movable plan items with issue,
  return and cancel; commands idempotent by ID; journal of IDs.
- Operations: `flow_read`, `flow_route {from, to, mode, flow?, plan?}`, `flow_close`, `flow_open`, `flow_rule_set`,
  `flow_reserve {itemId, holderType, holderId, fromMs, toMs, acceptAlternative}`, `flow_issue`, `flow_return`,
  `flow_cancel`. Nurses reserve and issue for their department; observers read without holder IDs.
- `src/Devices.h` (C6 device side): an assignment records `sinceMs`; packets measured earlier are not applied to
  the new owner (`blockedOldOwner`); `acceptDemo:false` (pilot) refuses `device_ingest` with origin `demo`, bench
  hardware declares origin `bench`.
- Studio «Маршруты и резервы»: route calculator with mode and flow, connector closures and flow rules,
  reservations with issue/return.

## Evidence (Linux container, local Medical SDK stand-in; not the Mac gate)

`tests/flow.py`: C4 lift closure 90 → 150 s with an independent door-leg oracle, C5 trolley never on stairs,
staff-only lift excluded from patient routes, C6 one wheelchair and an alternative (no overlap → same chair free
later, no alternative left → refusal), issue/return, previous-owner packets blocked, demo refused in pilot,
persistence. Full regression suite, node 43/43, `tests/flow_panel.jsx` render smoke, full panel bundle.

## Next

Mac job 59. H06 (history, branching, metrics and synthetic shift forecast) and H07 (stock, queue, guest path, voice)
can proceed in parallel per the plan.
