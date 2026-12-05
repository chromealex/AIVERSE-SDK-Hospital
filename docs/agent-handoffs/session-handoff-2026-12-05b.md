# Hospital SDK · session handoff · 2026-12-05 (second session)

Paths are repository-relative. Nothing here is owner acceptance. All local evidence is from a Linux container with a
local stand-in for the Medical SDK route check; the Mac gate has not run for any of these branches yet.

## Branch chain (each on the previous)

| Repo | Branch | Tip | Content |
|---|---|---|---|
| Hospital | `feature/campus-site` | 837c8eb | campus fixes (bay along road, site_arrival source, hop-by-hop shift walk) |
| Hospital | `feature/panel-input` | 0cefd0d | + merge of campus fixes, pin AIVERSE `feature/hospital-engine-dec05` 67b1e5d |
| Hospital | `feature/h03-roles` | e082327 | H03 roles, registry, placement; owner wishes W1–W10; device decision |
| Hospital | `feature/devices` | c55353a | device registry over DeviceLink, bridge, «Устройства»; pin `integrate/hospital-dev-dec05` |
| Hospital | `feature/h04-work` | 2d9ad0f | H04 tasks, shifts, handover, transfers, cleaning, W2 board, 100-bed load |
| Hospital | `feature/h05-flow` | 7b71341 | H05 closures, flow rules, reservations, device C6 checks |
| Hospital | `feature/h06-history` | bb50556 | H06 anonymized history, metrics, forecast |
| Hospital | `feature/h07-stock` | (this) | H07 stock, queue, guest path, voice actions |
| AIVERSE | `feature/hospital-engine-dec05` | 67b1e5d | studio.panelInput + typecheck fix (main merged) |
| AIVERSE | `feature/devicelink-dec05` | 75c52b8 | DeviceLink library (frames, profiles, readings mode, zones, snapshot) |
| AIVERSE | `integrate/hospital-dev-dec05` | aedbdda | development pin = the two engine branches merged, no own code |

Merge order into Hospital main (linear): engine-pin-dec05 → campus-site → panel-input → h03-roles → devices → h04-work
→ h05-flow → h06-history → h07-stock, each after its Mac job passes. Before devices merges, MAIN squashes both AIVERSE branches into main and
every SDK branch from devices on is re-pinned to that main commit (drop the integration pin).

## Mac jobs

`hospital-batch-52.command` on the build volume (owner launches): 56 DeviceLink library test, 52 engine panel input
(tsc, CTests with -DAIVERSE_BUILD_TESTS=ON, Studio build), 53 campus-site, 54 panel-input, 55 h03-roles,
57 devices, 58 h04-work, 59 h05-flow, 60 h06-history, 61 h07-stock (job numbers 60/61 coexist with other agents'
logs of the same number; the names differ). Logs: `aiverse-buildq/out/<job>.log` with `RESULT: <rc>`. Job 45/47 findings:
tests/site.py defects (fixed), CMake cache source mismatch (fixed in the batch), Medical-only `tests/mcp.py` registry
failure — cause still to be read from job 53 output (ed46959 prints the host status and stderr).

## Open

- `tests/mcp.py` Medical-only registry (job 53 log).
- Regenerate examples/Foundation, Valley-Studio.zip and catalogue thumbnails without modelled Russian signs (bpy).
- Studio captures for campus, H03, devices, H04, H05 (lists in the stage handoffs).
- H08 (bench: 2–3 wristbands, gateways), H09 (institution admission), D01–D09 (dependencies now met for D01–D08;
  D09 needs D02 and D05), owner wishes W1–W10 (docs/hospital-sdk-plan.md).
- In-Studio microphone capture for voice actions needs an engine InputFlow voice source first.
- Minew profile needs one captured gateway upload. Apple Watch companion app (W1).
- Packages preview 0.2.0 after the merges; release notes for the owner.
