# Hospital SDK · E9.1 · 2026-12-17

Branch `codex/hospital-ecs-e91` from Hospital 3baf4284bafdb6cf9520f82b8bd10225f4862166.
Engine 08bcf4323df35bcc79960bf6eb946b77d1edd8e0. Use the existing engine
World for campus and floor geometry, tasks, shifts, mobile clients and
device assignments. Preserve schema 1 documents, stable IDs, ordering and
SQLite transactions. Move Foundation to project format 5 and exercise the
engine reader, native plugin and deterministic synthetic scenarios. Keep
the independent experimental native lift lock and adjacent SDKs untouched.
Owner acceptance, release packaging and full platform runs stay separate.

## Implementation and verification

Code 922813875d83d6f106139052a8296bf8d78eed75 on `codex/hospital-ecs-e91`.
The engine checkout used for testing was 5dadf96e5cf1f9b16f52d879270448b88d39c27e.
Compared the engine core, data, roads, SHA implementation, migration,
StudioPlugin.h, project reader and device and process headers to the
pinned main revision above with `git diff --quiet`. They matched.
No engine, Simulation SDK, Medical SDK or experimental lift edits.

- `src/Plan.h`, `Site.h`, `Shift.h`, `Analysis.h` and `Plugin.cpp` use the
  entity graph for a single layout revision. Components hold campuses,
  buildings, storeys, items, connections in the floor graph, junctions
  and road geometry. Validation, navigation and arrival share the graph.
- `src/HospitalRecords.h`, `Work.h`, `Devices.h` and `Plugin.cpp` restore
  entity rows and the work clock for one transaction. Schema-1 documents
  remain the persistence and reporting boundary. The original slot and
  device IDs, ordering and JSON extension fields are preserved. SOS
  dispatch shares a World across both ledgers. The gateway supplies a
  timestamp at admission if a legacy packet omitted it.
- `engine.lock.json`, `examples/Foundation/Foundation.aiverse`,
  `docs/features/foundation.json`, `docs/hospital-format-5.md` and
  `build.py` cover compatibility. The first link exposed missing road
  network symbols. Added the engine's RoadNetworkData.cpp translation unit.
  Studio ABI unchanged.

### Focused checks on Apple Silicon

- Verified the locked Simulation headers. Ran
  `python3 build.py "$ENGINE" "$OUTPUT" --native-only --simulation-sdk "$SIMULATION_SDK"`.
  Module signature and path scan passed. For isolated tests used the
  verified Hospital 0.2.0 panel assets and Medical 1.5.3 package from
  the engine catalog. Updated the local candidate module digest only.
  No package was installed in a user profile.
- `tests/ecs_e91.cpp` passed twice, including after the code commit.
  Used the command in the compatibility guide with cached engine objects
  and one compiler at a time. Use `-iquote .` because `-I.` can shadow
  the standard version header on a case-insensitive filesystem.
  Foundation opens as format 5 and has an empty migration plan. Dry-run,
  upgrade, reopen, unknown key retention, idempotency, format 6 rejection,
  ECS references, stale generations, timers and missing provider refusal passed.
- `python3 tests/ecs_e91_compat.py "$OLD_PROFILE" "$TEST_PROFILE"` passed
  across the released and candidate modules in both directions. Twelve
  tasks retained insertion order. The device update, repeated command and
  conflict rollback preserved the expected documents.
- Ran `python3 tests/<name>.py "$TEST_PROFILE"` sequentially, 17/17 passed
  with `ENGINE` set for the shipped device profiles. The initial devices
  attempt without it could not find those fixtures. The final set was
  work, devices, campus, site, site_outline, multilevel, registry, crossing, process_scenario, process_layout, history, flow, occupancy, stock, command_center, scenario_reports, acceptance.
- `python3 tests/work100.py "$TEST_PROFILE"` passed on the SDK's default
  disposable project storage. The worst work-operation p95 was 8.15 ms,
  limit 250 ms, 100 synthetic admissions, 25 nurses, five shifts, 300 tasks.
  An earlier attempt with temporary project storage forced onto the shared
  build disk was interrupted during admission and has no timing result.
  A separate five-write SQLite probe (32 KiB per transaction) measured
  medians of 0.33 ms on default temporary storage and 679 ms on the
  shared volume. Build products and caches stayed on the build volume.
- `git diff --check main HEAD` passed. No CI, full engine build, Studio
  GUI captures, panel rebuild, installer lifecycle, GPU/device or other
  platform runs. Owner acceptance remains open. Next verify in Studio
  with the pinned engine and synthetic Foundation project before packaging.
