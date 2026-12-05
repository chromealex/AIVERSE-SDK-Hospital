# H01 + H02 + native preview · integration into main · 2026-12-05

By owner instruction the stage branches were merged into main without waiting for per-stage visual acceptance. This is not visual acceptance of H01 or H02.

Order on main (linear history, no force): `feature/foundation` (024e3ad) → packaging `db6a5aa` → `feature/h02-layout` (H02.1–10) → `feature/native-preview-integration` (17 commits, AGENTS.md keeps both the deferred-acceptance rule and the InputFlow rule) → `c8d932b` relocatable macOS install name.

## Native checks on macOS arm64

Host: AIVERSE `925d08138` (feature/studio-plugin-dependencies, see engine.lock.json). Medical SDK 1.5.3 (ZIP SHA-256 `83bee788…e59a`) installed into a fresh disposable profile. Build with `python3 build.py "$ENGINE" "$AIVERSE_STUDIO_PLUGIN_HOME"`.

- Passed on `c8d932b`: acceptance (trace SHA-256 `ca38d012…e206`, same as the H01 record), multilevel, campus, hospitals (Valley 71 rooms / 75 links, Ocean B 37 / 36), underlay, occupancy (73.7 %), revisions, scene_status, freshness, crossing (SHA-256 `10b1d373…78ff`), follow, load100 smoke (10 s, 10/s, service p95 3.3 ms, observer p95 246 ms), project, and every `node --test tests/*.mjs`.
- `tests/plan_shadows.py` passed in Linux; on the Mac it needs Pillow, which is not installed there.
- Not run: `tests/mcp.py` (needs a built aiversemcp), `tests/studio.jsx` and every Studio/Metal capture, the 30-minute load100 gate, Windows and Linux native.

## Preview package 0.1.0

`tools/package.py build` produced `HospitalSDK-macOS-arm64.zip`, 2 029 697 bytes, SHA-256 `ede1f6fd9bc798ac729aea31151342f4f93dc835fd9d784ebb5eabbf7ce9066d`. The archive passed the path-privacy check (the first build failed on the absolute LC_ID_DYLIB, fixed in `c8d932b`). From a clean profile: install refused without Medical SDK, installed after it, acceptance passed against the installed copy, removal left no files.

## Open

- Owner visual acceptance of H01 (frames F1–F4, 01–07) and the H02 Studio checks.
- Native preview needs the engine work on AIVERSE `feature/studio-preview-sessions`; it is development staging only.
- Re-pin engine.lock.json to AIVERSE main once the dependent plugin host is squashed there.
