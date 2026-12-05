# H06 · history, branching, metrics and synthetic forecast · 2026-12-05

Branch `feature/h06-history` on `feature/h05-flow` 7b71341 (engine pin AIVERSE `integrate/hospital-dev-dec05`,
development only). Functional development with deferred visual acceptance; not acceptance. IDs A4–A5, C8, C12.

## Change

- `src/History.h`, document `history`: anonymized snapshots (bed statuses, task counts by kind and status, people per
  room from device presence — no names, staff or episode IDs) at every 5-minute boundary the work clock crosses,
  plus `history_mark` before a window; `history_list`, `history_at` (snapshot at or before a time).
- `metrics_read {fromMs, toMs}`: offers, answered, median minutes to acceptance, unanswered share (tenths of %).
- `forecast_run {cleaningMs, repeats, seed, jitterMs, discharges, arrivals}`: a branch model of bed flow (cleaning
  after discharge, first-ready bed per arrival, seeded earlier-only jitter), baseline vs variant per repeat; a read —
  nothing is written to the working documents or journals.
- Studio «История и прогноз».

## Evidence (Linux container, local Medical SDK stand-in; not the Mac gate)

`tests/history.py`: C12 waits 1/3/8 min + one miss → median 3 min, 25 %; A4 289 anonymized interval snapshots over
24 h plus the window mark, anonymization checked against names and IDs; A5 10 points, slowest 5.6 ms (limit 2 s);
C8 cleaning 30 → 15 min gives −15 min mean wait in all 10 repeats with varying baselines, working state unchanged.
Full regression, node 43/43, `tests/history_panel.jsx` smoke, panel bundle.

## Limits

The forecast is a deliberately small synthetic bed-flow model (cleaning and arrivals), not a validated hospital
simulator. History stores at most 600 snapshots (just over two days at 5 minutes).

## Next

Mac job 60; H07 (stock, queue, guest path, voice actions).
