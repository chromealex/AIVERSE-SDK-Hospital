# Devices · stage 1 · registry over DeviceLink · 2026-12-05

Branch `feature/devices` on `feature/h03-roles` e082327. `engine.lock.json` pins AIVERSE
`integrate/hospital-dev-dec05` aedbdda2 (development only: `feature/hospital-engine-dec05` + `feature/devicelink-dec05`,
no code of its own). Re-pin to main after MAIN squashes both engine branches.

## Change

- `src/Devices.h`: document `devices` (profiles, devices, discovered, persisted ZoneTracker, alerts, journal of IDs);
  ingest through `aiverse::lib::devices::ProfileSet`; receivers placed in plan rooms are zones; badge/band/watch/tag
  presence, battery (percent or mV), room environment, vitals, SOS/fall/low-battery alerts; role-filtered view (H03).
- `src/Plugin.cpp`: `device_*` operations, schema; `build.py` adds `-I engine/libraries/include`.
- `tools/device_bridge.py`: HTTP (token in path, loopback by default), MQTT (optional paho), capture replay,
  profile install.
- Panel «Устройства»: devices, discovered, alerts, profiles (merge upload); `panel/devices.js` helpers.
- Docs `docs/devices.md`.

## Evidence (Linux container, plugin built with build.py against eng integration aedbdda2, local Medical stand-in;
not the Mac gate)

`tests/devices.py`, `tests/device_bridge.py`, registry, site, campus, acceptance, multilevel, hospitals, occupancy,
revisions, crossing, follow, freshness, scene_status, underlay, project, site_scene, sync_scene,
test_preview_package, signs — passed; `node --test tests/*.mjs` 40/40; `tests/devices_panel.jsx` and
`tests/registry_panel.jsx` render smoke; full `build.py` bundle.

## Next

Mac job 57; real gateway capture on the H08 bench to finish the Minew profile; link zone changes to shift events
after H04; Apple Watch companion app (W1).
