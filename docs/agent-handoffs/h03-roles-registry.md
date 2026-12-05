# H03 · roles, isolation, directories and placement · 2026-12-05

Branch `feature/h03-roles` on `feature/panel-input` 0cefd0d. Functional development with deferred visual acceptance
(owner permission of H02); this is not acceptance. Acceptance IDs: A6, B3–B4, B7.

## Model

One synthetic document `registry` in the existing project store (`.hospital-demo/foundation.sqlite`):
staff (`S<n>`) and episodes (`E<n>`) keyed by external ID, `imports` (import ID → canonical payload), placement
commands, and an append-only journal that stores IDs and departments, never names.

## Operations (`hospital_foundation`)

- `registry_import {importId, staff[], episodes[]}` — coordinator or tester. Same surname, different external ID →
  different records. Repeated import ID with equal content → `duplicate`, no revision change; other content →
  «Import ID conflict». A later import updates records in place (same internal ID). Departments must exist in the
  saved plan.
- `placement_set {placement: admit | transfer | release, episodeId, bed, fromBed?, revision, registryRevision,
  commandId}` — writes the registry and the occupancy store in one transaction. Transfer must name the episode in
  the source bed; release discharges. A bed that holds an episode cannot be freed or closed through
  `occupancy_set`, and an RTLS band movement never touches it. Idempotent by command ID.
- `registry_read` (with `sinceRegistryRevision` conditional polling), `registry_history {beforeSeq, limit}`,
  `registry_export`, `registry_revoke {targetStaffId, registryRevision}`; `occupancy_read` shows each bed's
  episode only to roles that see its department.
- Roles: coordinator and tester see everything; `nurse` with `staffId` sees and writes only her department (access
  checked before any state check); `observer` sees all departments with masked names («M.») and writes nothing.
  Revoked staff are refused on the next request.

## Studio

«Персонал и пациенты» on the plan toolbar: view as a role (nurse by staff member), import a JSON directory,
episodes by department with admit / transfer / release to free beds, staff list, journal. The bed inspector shows
the episode in the selected bed and blocks status edits of a placed bed.

## Evidence (Linux container, plugin built with `build.py` against AIVERSE 67b1e5d, local stand-in for the Medical
SDK route check; not the Mac gate)

- `python3 tests/registry.py <profile>`: B3 import, B4 placement (including shift band movement and a 10 minute
  step), A6/B7 roles across read, polling, history, export, occupancy, masked observer, revoke, persistence and the
  occupied-bed layout guard — passed.
- Regression: site, campus, acceptance (trace unchanged), multilevel, hospitals, occupancy, revisions, crossing
  (unchanged), follow, freshness, scene_status, underlay — passed; `node --test tests/*.mjs` 36/36 (5 new in
  `tests/registry.mjs`).
- `tests/registry_panel.jsx` render smoke (coordinator, masked observer, department nurse, empty) and the full
  `build.py` panel bundle — passed.
- Not run: Mac job (add `registry` to the SDK suite and `tests/registry_panel.jsx` to the smoke), Studio captures.

## Captures needed

1. Coordinator: import, two «Brook Ada» with different IDs, two «Marlow» episodes.
2. Admit, transfer to another department, release; bed inspector with the episode.
3. Nurse D1 view (only D1), nurse D2 view; observer with masked names; revoked nurse refused.
4. Journal after a transfer out of D1 as seen by the D1 nurse (source bed only).

## Next

Mac job with `tests/registry.py`; then H04 (assignments, mobile actions, shift handover, transfers that create one
cleaning task, cleaning). Owner wishes W1–W3 and agent proposals W4–W10 are recorded in docs/hospital-sdk-plan.md.
