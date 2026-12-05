# H03 · Registry, placements and roles · stage handoff

Branch `feature/h03-registry` (on `feature/panel-input`). Synthetic data only. Not owner acceptance.

## What it adds

- `src/Registry.h` (included by `src/Plugin.cpp` after the document store helpers):
  - `registry_import {importId, records[]}` — coordinator or tester. Records `{kind: staff|episode, externalId,
    name, departmentId, role (staff: nurse|coordinator)}`. Internal IDs `S-<externalId>` / `E-<externalId>`, so two
    people with the same surname stay distinct. The same `importId` with identical records is a duplicate (no
    revision change); with other records it is `Import ID conflict`. Departments must exist in the saved plan.
  - `placement_admit {episodeId, bed}`, `placement_transfer {episodeId, from, to}`, `placement_release
    {episodeId, bed}` — each with `revision` (draft), `occupancyRevision` (CAS) and `commandId` (idempotent; same ID
    with other content is a conflict). Placements are stored inside the occupancy document (`placements`: bed →
    episode), so the bed status and the episode change in one write. A transfer must name the episode that is in the
    source bed. `occupancy_set` refuses to free, close or blank a bed that holds a registered episode.
  - Device positions never touch this store: a Band leaving the room frees no bed.
  - Roles: coordinator/tester see everything; observer sees everything with names masked (`•••`, no externalId);
    `nurse` needs `staffId` of a staff record with role nurse and is scoped to that department (by the department of
    each bed's room; an unplaced episode belongs to its admitting department). The nurse role is refused for every
    non-registry operation.
  - The same filter on `registry_read` (with conditional polling by `sinceRegistryRevision`,
    `sinceOccupancyRevision`, `sinceDraftRevision`), `registry_history` (journal entries carry IDs and departments
    only, never names; import counts reduced to visible departments), `registry_export`
    (`hospital-registry-export-1`) and the placement commands.
  - Known limit: an `unchanged` polling reply exposes the global revision numbers (not content) to a nurse.
- Panel: `panel/registry.js` (pure helpers), `panel/Registry.jsx` («Регистр и размещение»: view as coordinator /
  observer / department nurse, import, admit / transfer / release, journal, filtered export, 2 s conditional polling).
- Tests: `tests/registry.py` (native: A6, B3, B4, B7, persistence, occupied bed protection on save),
  `tests/registry.mjs`, `tests/registry_panel.jsx` (render smoke).
- MCP schema of `hospital_foundation`: new actions and properties, role enum includes `nurse`.

## Evidence

Local container (no native build here): `node --test tests/*.mjs` 34/34; esbuild render smokes
`tests/site_panel.jsx` and `tests/registry_panel.jsx`; full panel bundle; `g++ -std=c++20 -fsyntax-only` of
`src/Plugin.cpp` against the pinned engine. `tests/registry.py` has NOT run natively yet — Mac job 48.

## Next

Read job 48; fix until `tests/registry.py` passes natively; Studio captures of the dialog in the three views. Then
H04 (assignments, handover, transfers with one cleaning task after the receiver confirms).
