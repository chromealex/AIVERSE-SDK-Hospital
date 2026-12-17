# Hospital E9.1 integration

Stage 1 3ae39f84d2a8a76c8437315c2d58643a0cbbe983 combines the completed
local E9.1 implementation d9626fd with the Studio compatibility line
326a82a. The common base and remote main were 3baf428. The original E9.1
tree was clean with a final handoff and no observed active build. The
road network build conflict was formatting only. Retained the newer
engine lock and the separate native lift API compatibility. No platform
acceptance, packaging approval or external publication is implied.

Next use the shared Hospital transaction World for mutable bed statuses,
preserve existing DB format and validate with synthetic cross-version
checks. Treat bed geometry, eligibility and display codes as layout data.

## Stage 2 5d0edb1fb73833a37dfd10c4a769451b80ded58e

The E9.1 scope now includes the bed state used in placement and work.
src/Occupancy.h restores each recorded status to a component row by stable
item ID. The root ledger owns revision and extension fields. No live JSON
mirror of the states remains. Layout revisions own ward coordinates and
eligibility. There is no independent bed timer. src/Registry.h, src/Work.h
and src/Plugin.cpp share this authority for assignment, cleaning, transfers,
direct changes and replacement of a layout. Snapshot readers keep using
the existing SQLite format. The initial build found a remaining raw lookup
in the protected occupied-to-free transition. It now queries the row.

### Reproduction on Mac ARM64

Used the 5.0 compatibility checkout 326a82a to build the pre-ECS baseline.
Build the candidate from this stage with the same command in its own tree
and a distinct output directory. Verify Simulation SDK headers against
simulation-sdk.lock.json and install the catalog-verified Medical SDK 1.5.3
in each isolated test profile. No user storage or real input is required.

~~~sh
python3 build.py "$ENGINE" "$PROFILE" --simulation-sdk "$SIMULATION_SDK"
codesign --verify "$PROFILE/hospital-sdk/plugin.module"
python3 tests/ecs_e91_compat.py "$BEFORE" "$PROFILE"
for suite in occupancy registry work devices campus site site_outline multilevel crossing process_scenario process_layout history flow stock command_center scenario_reports acceptance work100
do
    ENGINE="$ENGINE" python3 "tests/$suite.py" "$PROFILE" || exit 1
done
~~~

Both the pinned engine 78c8b660945627e04f0d2ea17ec678a91e88b6ba
and integrated Studio engine 0f92c7538a passed the following checks.
For the pinned run the model source came from the pin and the local
Studio toolchain and device profile fixtures came from 0f92c7538a.

- Built the native module and panel. Verified the local signature,
  manifest digests via the test host, and scanned four output files
  for private path prefixes. No matches.
- Compiled and ran tests/ecs_e91.cpp as in docs/hospital-format-5.md.
  The project 5 reader, migration, campus links, work, devices and
  occupancy passed, including component mutation, invalidation of
  removed handles, unknown extensions and rejection before partial writes.
- tests/ecs_e91_compat.py passed baseline to candidate to baseline
  on synthetic SQLite data. Twelve tasks, bed, device, timer, replay,
  command conflict rollback and ordered readback verified.
- All 17 regression scripts above and work100 passed for each build.
  For 100 synthetic admissions, 25 nurses, five shifts and 300 tasks,
  the largest work-operation p95 was 8.55 ms pinned and 7.88 ms integrated.
  These are local samples on disposable project storage.

git diff --check against 326a82a passed. VERSION, build.py, engine.lock.json
and native/ match the Studio compatibility line. No change or new validation
of the experimental lift. No GUI or other-platform acceptance, CI, upload,
SDK release or owner sign-off. The independent registry directories,
scheduling, family, stock and service documents were outside the E9.1
task/device/bed migration. Read-only reporting still consumes snapshots.
Next review the Foundation scenario in Studio with the owner before
packaging. Do not equate this stage with full SDK release readiness.
