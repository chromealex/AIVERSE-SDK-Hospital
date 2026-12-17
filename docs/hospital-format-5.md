# Hospital SDK for AIVERSE 5

Use the engine revision from `engine.lock.json`. The plugin still exports
`aiverseStudioV1` and `aiverseBindV1` over the supported `aiverse-studio-1` ABI.
Project format and native plugin ABI are separate contracts. The experimental
lift adapter under `native/` retains its independent lock.

## Opening a project

Open `examples/Foundation/Foundation.aiverse` in the 5.x editor. The example
already carries format 5. For an older project, back it up and inspect
`aiversebuild --migrate --dry-run` before applying the standard project
migration. Do not edit SQLite documents to change the project format.
The migration does not convert 4.x engine saves or replays.

## What survives a transaction

One engine World holds the active campus revision. Building, storey and
plan-item entities use generation-checked links. Road components retain
the geometry produced by AIVERSE roads. Validation and route queries
share the same floor graph and site report.

Each work, occupancy or device operation opens its own World from the transaction's
schema-1 input. A device dispatch that creates tasks uses that same World.
Component rows own the extensible fields and external IDs. The indices
hold entity handles only. Insertion order survives a round trip, including
IDs such as T9 and T10. Revisions, command deduplication, journal caps,
access checks and the SQLite commit boundary stay in place. Analytics
consume serialized snapshots. No entity handle is persisted.

The plan owns bed locations and ward membership. An occupancy row stores
the live status of each bed with a recorded state. Missing rows mean unknown.
Placement, transfer, cleaning and layout reconciliation use these same rows,
which share the work World during a work command. A revision and the full set
of statuses are committed in the existing SQLite transaction. Existing
documents need no data migration. History and reporting read snapshots.

The work clock advances on `work_step` only. A device timestamp is an
observation. It cannot advance a shift. Supply `timeMs` when replaying
input. For legacy packets without it, the plugin stamps receipt time once
at the boundary. DeviceLink remains the owner of signal interpretation.

## Focused check on macOS

Run from the Hospital root with the pinned engine at `$ENGINE` and a
disposable external `$BUILD_ROOT`. Use synthetic inputs only.

```sh
set -eu
mkdir -p "$BUILD_ROOT"
case_dir="$(mktemp -d "$BUILD_ROOT/e91.XXXXXX")"
c++ -std=c++20 -O1 -Wl,-dead_strip -iquote . -I"$ENGINE" -I"$ENGINE/libraries/include" \
    tests/ecs_e91.cpp "$ENGINE/apps/editor/core/ProjectFile.cpp" \
    "$ENGINE/tools/migrate/ProjectMigrate.cpp" "$ENGINE/engine/data/JsonCompose.cpp" \
    "$ENGINE/engine/data/Json.cpp" "$ENGINE/engine/core/Fixed.cpp" \
    "$ENGINE/engine/core/FixedMath.cpp" "$ENGINE/engine/roads/RoadNet.cpp" \
    "$ENGINE/engine/roads/RoadNetworkData.cpp" "$ENGINE/engine/roads/RoadTypes.cpp" \
    "$ENGINE/engine/pack/Sha256.cpp" -o "$case_dir/e91"
"$case_dir/e91" "$case_dir"
```

The check opens Foundation using the editor reader and previews its
migration. It exercises legacy upgrade and future-format refusal only
on disposable files. It also checks component ownership, entity recycling,
ordering, timer replay, snapshot restoration and missing Medical SDK refusal.
For end-to-end testing, use the built Hospital module in an isolated
profile with Medical SDK 1.5.3. See the [verification record](agent-handoffs/hospital-e91.md).

Run `python3 tests/ecs_e91_compat.py "$OLD_PROFILE" "$TEST_PROFILE"` with
a verified 0.2.0 baseline and the rebuilt module in separate profiles.
The test writes only to a new disposable synthetic project and checks
reopen in both directions, idempotency and rollback.
