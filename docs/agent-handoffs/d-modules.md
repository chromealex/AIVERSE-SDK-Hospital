# Hospital SDK · D01–D09 and W3–W8 · stage handoff

Branch `feature/d-modules` (on `feature/h07-stock`). Paths are repository-relative. Status: **implemented, not yet
tested.** The owner asked for every function first and the tests afterwards. Only one check has been run so far:
the native plugin compiles against the engine pin. The pin is AIVERSE `integrate/hospital-dev-dec05` 1514932cd (Linux
container, `build.py --native-only`, no warnings). No acceptance test from the plan table has run, and the Mac gate
has not run either.

## What exists

| ID | Module | Operations (`hospital_foundation` action) |
|---|---|---|
| D01 · W3 · W8 | `src/Schedule.h` | `schedule_staff_set`, `schedule_demand_set`, `schedule_generate` (qualifications, vacations, no day slot after a night slot; past task speed from H04 only as a tie-breaker), `schedule_approve` (rejects a stale draft), `schedule_read`, `fatigue_read` |
| D02 | `src/Services.h` | `equipment_import` (repeat keeps one passport, tag replace), `equipment_repair` (idempotent), overdue inspection → item never offered by H05 reservations (`_blocked`) |
| D03 | `src/Services.h` | `kitchen_diet_set`, `kitchen_generate` (from confirmed placements only), `kitchen_reconcile` |
| D04 | `src/Devices.h` | climate readings via DeviceLink; humidity > 100 % rejected; gap shown; one request after the excess lasts the set minutes; `device_climate_rule`, `device_climate_close`, `climate_read`; readings stay with the zone they were taken in |
| D05 | `src/Services.h` | `laundry_receive`, `laundry_send`, `laundry_return`, `laundry_issue` (last item to one requester) |
| D06 | `src/Family.h` | `relative_grant` (per-field permissions, access code), `relative_revoke`, `relative_view`, `relative_notifications`, `relative_diagnostics` (no personal data); role `relative` sees only its episode |
| D07 | `src/Analysis.h` | `compare_variant_save`, `compare_variant_close`, `compare_routes` (walked distance by trips; unreachable trips counted apart; the router now returns `distanceCm`) |
| D08 | `src/Analysis.h` | `training_scenario_save` (versions), `training_attempt` (missed acceptances; failed gateway writes nothing outside the training document), `training_read` |
| D09 | `src/Services.h` | `finance_rate_set`, `finance_summary` (known part without a rate; repeat repair keeps the total); role `finance`; no access without a role |
| W4 | `src/Work.h`, `src/Plugin.cpp` | wearable SOS/fall → task to the nearest free on-duty staff member by walking route (flow `staff`); `work_false_alarm` |
| W6 | `src/Devices.h` | dispenser device kind; room entry without a dispenser use → `hygiene_read` |
| W7 | `src/Analysis.h` | `contacts_trace` from the room presence log (overlap minutes) |
| W1 | `apps/watch/` | Apple Watch companion: heart rate (HealthKit workout), SOS, fall detection, POST to the bridge `app` profile. Source only: not built, not run on a watch |

Panel: «Модули больницы» (`panel/Modules.jsx`) with tabs for schedule, equipment, kitchen, laundry, finance,
relatives, analysis and reports. The H07 voice actions now use InputFlow Stage 67 `createPanelVoice` (AIVERSE
`feature/inputflow-voice-studio-dec05`).

## Next: tests (in this order)

1. `tests/modules.py` — one case per row of the plan table «Проверки D01–D09» plus W4, W6, W7, W8.
2. Full regression `tests/*.py`. `distanceCm` is a new field in the route output; check that `tests/site.py` and
   `tests/flow.py` still pass.
3. Panel smoke for «Модули больницы».
4. Mac job for this branch (to be added to the batch after `61 h07`).
5. Engine: Studio panel voice CTests (Stage 67). Re-record DeviceLink evidence after the MCP ops (075c25f9c).

## Not possible without outside input

- H08 bench (2–3 wristbands, a gateway, beacons): needed for the Minew profile capture, BLE positioning on real
  hardware and the watch app on a device.
- H09 institution admission: needed before any real person data. Until then, synthetic data only.
