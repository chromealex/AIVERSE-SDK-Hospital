# Hospital Command Center — H14

Open **Обзор** in the Hospital SDK toolbar (construction mode, coordinator/tester). This is a synthetic operational snapshot, not an authenticated or production clinical system.

## API

`command_center_read {role, source?: "demo", windowMinutes?: 1..10080}` (default 1440). Explicit coordinator/tester role required. Requires a saved project with initialized database; a missing project is rejected without creating storage. Read-only SQLite handle and a single read transaction capture draft, published revision, occupancy, registry, work, stock, flow, services and history. No journal/state modifications. No real patient/staff identifiers, task titles, stock names, device IDs or closure reasons in response. Department IDs/names and queue point codes are operational labels, not anonymization guarantees for real data.

Schema 1: synthetic flag; nowMs and window [fromMs,toMsExclusive); requestedWindowMinutes; revisions and sourcePresent; aggregate bed summary; department rows (including unassigned), staff and staff in nonclosed shifts (deduplicated, revoked excluded), active episodes, open/escalated tasks (escalated means previously escalated and still open), queue waiting counts, below-minimum stock positions/open requests, closed connector records, reserved/issued items, overdue inspection count; existing H06 response metrics and D09 known task/repair costs with unrated counts. SourcePresent flags distinguish absent documents from empty records; missing bed status is unknown. Occupancy percentage is undefined with unknown statuses or no nonclosed capacity. History retains up to 48 latest unique recorded time points in window; H06 snapshots lack geometry revision and must not be interpreted as a continuous time series or current departmental history. Finance is partial synthetic cost in cents (existing D09 display USD), not total budget, revenue or profit.

Working occupancy follows the saved draft; spatial scenarios use published layout. Both revisions are visible; unsaved UI edits are excluded. Explicit refresh (no live polling). What-If tab reuses ProcessScenario and its optimizer/holdout; H06 history/forecast opens the existing panel. Results are not persisted or applied. No room suitability/traffic inference, no medical advice. Existing synthetic roles are not authentication.

## Verification

Run `node --test tests/command_center.mjs`, bundle `tests/command_center_panel.jsx` using the existing Studio Web esbuild/stub setup (see tests/site_panel.jsx), and `python3 tests/command_center.py "$AIVERSE_STUDIO_PLUGIN_HOME"` with verified built Hospital and Medical profiles. Full native/Studio/Mac and regressions remain required before release.
