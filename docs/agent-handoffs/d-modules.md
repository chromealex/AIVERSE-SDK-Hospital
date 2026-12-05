# Hospital SDK · D01–D09 and W3–W8 · stage handoff

Branch `feature/d-modules` (on `feature/h07-stock`). Paths are repository-relative. Status: **implemented; acceptance tests written and passing locally.**

Local evidence comes from a Linux container, with the engine pin AIVERSE `integrate/hospital-dev-dec05` 1514932cd built
by `build.py --native-only` and a local stand-in for the Medical SDK module.
- `tests/modules.py` passes: D01–D09 per the plan table, plus W3, W4, W6, W7 and W8.
- The Python regression passes: acceptance, multilevel, campus, site, hospitals, underlay, occupancy, revisions,
  scene_status, freshness, crossing, follow, registry, devices, device_bridge, work, work100, load100, flow, history,
  stock, project, sync_scene, test_preview_package and signs.
- Not run here, because they need a Studio build: `tests/mcp.py`, `tests/site_scene.py`, panel smokes and the Mac gate.

Fix found by the tests (W6): a staff entry into a room that has a dispenser now counts even when that dispenser was
never pressed. Before, such entries were silently left out.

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

## Next

1. Panel smoke for «Модули больницы».
2. Mac job for this branch (to be added to the batch after `61 h07`).
3. Engine: Studio panel voice CTests (Stage 67). Re-record DeviceLink evidence after the MCP ops (075c25f9c).

## Not possible without outside input

- H08 bench (2–3 wristbands, a gateway, beacons): needed for the Minew profile capture, BLE positioning on real
  hardware and the watch app on a device.
- H09 institution admission: needed before any real person data. Until then, synthetic data only.

## Site outlines and the Cooper pitch campus (same branch)

- **Site outlines.** A building's site outline is now the set of its room rectangles, not their bounding box. The
  checks in `src/Site.h` use it for:
  - building–building overlap;
  - pad safety;
  - parking;
  - roads;
  - passages;
  - the approach-slope sampling.

  `panel/site.js` `outline()` and `panel/Site.jsx` draw the outline itself. Each label sits inside the outline, and
  helipads are drawn after buildings, so a roof pad is visible. Diagonal and L-shaped buildings no longer show as
  boxes or clash with their neighbours.
- **Cooper pitch campus.** `tools/pitch/cooper_campus.py` writes `examples/pitch/cooper-camden.json`, the Cooper
  University Hospital campus in Camden, NJ, for the sales deck. It contains:
  - 9 buildings;
  - a rooftop helipad;
  - an ambulance bay and an emergency entrance;
  - garage hallway, streets and gates.

  Outlines and streets come from OpenStreetMap (© OpenStreetMap contributors, ODbL), rasterised into 4 m rooms.
  Floor counts, the ED entrance and the Tower A outline are assumptions.
- **Tests.** `tests/site_outline.py` passes locally. site, campus, multilevel, hospitals, acceptance, flow, modules,
  `site.mjs` and the site panel smoke still pass.

## Cutaway campus for the pitch (same branch, d23d467)

- `tools/site_scene.py --level N` exports a cutaway: floor N of every building, the floors below muted
  (structural parts only), nothing above, no terrain, roads or helipads. A dark drafting surface with a 5 m grid
  sits just above the engine ground, so no grass shows. `tests/site_scene.py` checks the cutaway.
- New plan item kind `car` (SDK validation, panel catalogue, furniture kit). The Cooper garage decks get parked
  cars (979 on levels 1–2).
- `tools/model.py` builds floors with more than 40 items in bulk (a 71-item floor took over 20 minutes before).
- Tests run locally after the change: site_scene, site_outline (Cooper 0 site issues), acceptance, hospitals,
  campus, site and all `.mjs` tests.
- Mac captures: the shots6 run worked (12 frames). The shots7 run (garage cars, no grass) did not start: the
  committed `cooper-capture.command` lost its execute bit, and the device shell could not start to restore it.

Next: run shots7 on the Mac, then build the deck from those frames. Engine follow-up for the render owner:
virtual shadow maps, or at least the far sun cascade in the game player (now only in renderbench).
