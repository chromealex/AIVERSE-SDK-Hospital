# Hospital SDK · session handoff · 2026-12-05

Self-contained state for the next Hospital SDK session. Paths are repository-relative. Nothing here is owner
acceptance; H01/H02 visual acceptance is still deferred by the owner's permission to continue functional work.

## Branches

### AIVERSE-SDK-Hospital

| Branch | Tip | Contents | Verified |
|---|---|---|---|
| `main` | e095625 | H01, H02, native preview (bf23ae0) + README «Preview 0.1.0» commit | Release v0.1.0 exists (see Publishing) |
| `release/0.1.0-readme` | e095625 | Same commit, already fast-forwarded to main | — |
| `feature/engine-pin-dec05` | e71ac08 | `engine.lock.json` → AIVERSE main e300f16be (contains the dependent plugin host 578227190 and Studio preview sessions f0a6254e9); docs/foundation.md and docs/native-preview-integration.md no longer point at feature branches | Mac job 43 (see below): every native SDK test passed, only `tests/mcp.py` failed |
| `feature/campus-site` | 2e7e64d | On e71ac08: campus site (aa7f10d), MCP test diagnostics (8a0303d), English texture signage (2e7e64d) | Local only, Mac job 45 pending (it tested aa7f10d) |
| `feature/panel-input` | this commit | On 2e7e64d: plan and site editing through the engine's `studio.panelInput` (8f9d222); `engine.lock.json` pins AIVERSE `feature/hospital-engine-dec05` d21154ba1 for development; this handoff and docs/agent-handoffs/h02-campus-site.md | Local only, Mac job 47 pending |

Merge order into SDK main (linear, never force): `feature/engine-pin-dec05` once the pin is confirmed (resolve the
`tests/mcp.py` item first), then `feature/campus-site`, then `feature/panel-input` after MAIN squashes the engine
branch into AIVERSE main and `engine.lock.json` is re-pinned to that main commit.

### AIVERSE

`feature/hospital-engine-dec05` d21154ba1, two stage commits on main ec1ebe518. It adds a generic InputFlow for 2D
Studio Web panels (not Hospital-specific):

- `apps/studio-native/StudioPanelInput.h`: one canonical InputFlow per panel viewport, context `PanelControls`.
  Events: select, dragStart, drag, dragEnd, dragCancel, pan, zoom, hover, rotate, delete, cancel, undo, redo.
  Rebindable keyboard mapping IDs 101–104 (R, Delete, Backspace, Escape). Undo and Redo (105–107) use a Command
  chord (Ctrl or Cmd) and are not rebindable yet.
- `apps/studio-native/StudioPanelInputHost.h`: owners per (WebView, panel, viewport), LRU cap 64, unfocused sender
  cancels, DOM key codes, profile fan-out.
- `StudioHost.cpp/.h`: `studio.panelInput` in `handleMessage` (needs sender and focus); `studio.panelInput.get/set`;
  user profile `studio-panel-input.json` in the user data directory.
- `apps/studio-web/src/ui/panelInput.ts` (`createPanelInput`, transport only) and typed methods in `types.ts`.
- CTest `studio_panel_input` (`apps/studio-native/tests/StudioPanelInputTests.cpp`).
- Feature manifest `docs/features/studio-panel-input.json` (check_feature: 0 errors, checks NOT RUN), roadmap entry
  (inputflow, in-progress), feature policy, docs/enhanced-input.md section, aiverse-input skill, handoffs
  `docs/agent-handoffs/studio-panel-input-stage1.md`, `-stage2.md`, InputFlow stage log.

Squash expectation: MAIN squashes it into AIVERSE main after Mac job 46 passes and the merged-tree quick gate;
then re-pin the SDK and merge `feature/panel-input`. Checked so far only by a syntax-only C++ compile of the test
and strict `tsc` of the transport.

### AIVERSE-PACKAGES

`main` c40a7e8: «Publish Hospital SDK preview 0.1.0», rebased on 5e0c9c0 (plugin logos kept, status released).
`tools/catalog.py check` 43 packages 0 errors, `tools/test_catalog.py` ok, index.json identical to the generator.

## Owner requirements received today

1. Several buildings (корпуса) on one site: create, duplicate, rename, delete, place and rotate; own floors and
   layouts; connections; per-building editing; routing and flows across buildings; save/load/revisions; native
   export of all buildings.
2. Helipads on a roof or the ground: clear approach/departure zone, size and load class, no obstruction, link to the
   building (roof lift core; ground route to the emergency entrance), helicopter arrival as a scenario entry with
   transfer times. Clearances are configurable project parameters, never regulation claims.
3. Access roads and parking: roads from the public road with one-way/two-way lanes, turning radius from a vehicle
   profile, ambulance access road with a drop-off bay and canopy, staff/visitor/ambulance parking with accessible
   spaces and capacity, validation, ambulance arrival → handover, parking occupancy. Reuse the engine's road network.
4. Signs are textures, not geometry, and all scene text is English.
5. InputFlow for 2D panels (engine), migrate the build-mode SVG editor off raw DOM handlers, drag placement on the
   site.

Implementation of 1–3 is described in docs/agent-handoffs/h02-campus-site.md (model, operations, Studio, export,
captures list). Summary:

- Native: `src/Site.h` (validation, campus router, arrivals), `src/Plan.h` hooks (`siteShape`, `siteIssues`; plans
  without site data produce identical links and issues, so old runs replay unchanged), `src/Plugin.cpp` ops
  `site_route`, `site_arrival`, `parking_read`, `parking_set`, `validate` site summary; `build.py` links
  `engine/roads/RoadNet.cpp`, `RoadTypes.cpp`, `engine/core/FixedMath.cpp` (no second road system).
- Panel: `panel/site.js` (pure edits and geometry), `panel/Site.jsx` (display-only drawing + inspector),
  «Территория» in `panel/index.jsx`; `panel/plan.js` rename keeps building fields (bug fix).
- Export: `tools/site_scene.py` composes all floors of placed buildings with the engine roadNetwork.
- Example: `examples/campus.json` from `tools/campus_example.py`.
- Signage (4): `tools/signs.py` (atlas layout, English check, Pillow raster with the engine UI font, GLB UV
  retarget); `tools/furniture.py` desk and `tools/model.py` plaque/entrance use `HospitalSign:<key>` quads;
  `tools/project.py` maps them into `content/hospital-signs.png` once per project; the site export merges all
  floors into one site atlas.
- InputFlow (5): engine branch above; SDK `feature/panel-input`.

## Tests

Local (Linux container, no C++ build allowed): `node --test tests/*.mjs` 31/31; `python3 tests/site_scene.py`;
`ENGINE=<AIVERSE checkout> python3 tests/signs.py`; panel bundle with esbuild and `tests/site_panel.jsx` render smoke
(React server render with `tests/stub-studio-ui.jsx`); `-fsyntax-only` of `src/Plugin.cpp`.

New native test: `tests/site.py` (campus validity, 19+3 explained conflicts, configurable approach profile, legacy
plan unchanged, cross-building routes against an independent oracle, roof/ground helicopter and ambulance arrivals,
save/reopen, three revisions, restore, publish, parking idempotency and capacity, shift across buildings). It has not
run natively yet; expect to iterate on it from the job 45/47 logs.

## Mac jobs (pending at handoff)

- 45 `sdk-hospital-campus`: `feature/campus-site` aa7f10d against e300f16be; plugin build, full native suite
  including `tests/site.py`, `tests/site_scene.py --headless` (engine loads the composed campus map), panel smoke
  with Studio Web's esbuild/React, `tests/mcp.py`, ctest studio_plugin_manager.
- 46 `hospital-engine-panelinput`: AIVERSE `feature/hospital-engine-dec05` tip; Studio Web `tsc --noEmit`, CTest
  `studio_panel_input` and `studio_preview_input`, `aiverse_studio` build.
- 47 `sdk-hospital-input`: `feature/panel-input` against the engine branch tip (job stops if engine.lock.json does
  not match the fetched tip); full suite plus `tests/signs.py`, site, headless site map, panel smoke; probes Blender,
  bpy and Pillow on the Mac.

Logs appear as `<job>.log` in the coordinator's done folder with a last line `RESULT: <rc>`.

### Job 43 and the `tests/mcp.py` diagnosis

Job 43 (pin e71ac08 against e300f16be): acceptance (trace ca38d012…e206 unchanged), multilevel, campus, hospitals,
underlay, occupancy, revisions, scene_status, freshness, crossing (10b1d373…78ff unchanged), follow, load100 smoke,
project, sync_scene, preview package, all node tests and ctest studio_plugin_manager passed. `tests/mcp.py` failed
(it had never run before): with only Medical SDK 1.5.3 in the profile, `aiversemcp` at e300f16be did not list
`anatomy_atlas_preview`. The host prints the reason only on stderr («Medical SDK disabled: …» in
`apps/editor/core/StudioPlugin.cpp`, which requires exactly the operations medical_viewer_preview and
anatomy_atlas_preview); 8a0303d makes the test print it. Next: read that line in job 45/47, then fix the cause
(package, contract or test) before merging the pin.

## Open items

- Regenerate `examples/Foundation`, `examples/Valley-Studio.zip` and `panel/art` catalogue thumbnails with the bpy
  pipeline so they lose the modelled Russian signs; needs Blender/bpy with Pillow (job 47 probes the Mac). Then re-run
  `tests/project.py` (its entity counts will change with the new sign parts) and update docs screenshots.
- Studio captures for MAIN: the list in docs/agent-handoffs/h02-campus-site.md (campus view, conflicts, drag and
  rotate via panel input, duplicate/delete building, arrivals and parking, native site project, sign close-ups).
- Packages preview 0.2.0 after the campus and H03 stages land.
- H03 (roles, isolation, directories, placement; acceptance A6, B3–B4, B7), planned design: a registry document of
  synthetic staff and episodes imported by external ID (two same-surname people stay distinct; re-import
  idempotent; same importId with other content is a conflict); placements of episodes in beds coupled to the
  occupancy store in one transaction (band movement never frees a bed; transfer must name the episode in the source
  bed; explicit release on discharge); roles coordinator, department-scoped nurse (by staffId and room
  departmentId), observer with masked names, tester; the same filter on read, conditional polling, history, export
  and journals. Native test with synthetic data, panel section, Mac job, handoff. Then H04 onward per
  docs/hospital-sdk-plan.md.
- No Studio settings UI yet for the four rebindable panel keys (`studio.panelInput.set` exists).

## Publishing

Releases in AIVERSE-SDK-Hospital are created by the owner (release creation through the API is refused for agent
sessions). v0.1.0 exists (prerelease, ZIP 2 029 697 bytes, SHA-256 ede1f6fd9bc798ac729aea31151342f4f93dc835fd9d784ebb5eabbf7ce9066d,
plus catalog JSON); the download URL resolves and matches the hash. Pushing to AIVERSE-PACKAGES main is allowed by
the owner: rebase the package branch on Packages main, keep upstream fields, run `tools/catalog.py check` and
`tools/test_catalog.py`, confirm index.json equals `tools/catalog.py index` output, push as a fast-forward (never
force), verify the download URL and checksum.

## Mac job conventions

- Builds and native tests run only on the owner's Mac. Write `NN-<name>.sh` (bash 3.2) to the coordinator's job
  queue; MAIN launches it; the log returns with `RESULT: <rc>`.
- Push the branch first. Resolve the SHA with `git -C <source repo> fetch origin <branch>` and
  `rev-parse FETCH_HEAD` in that same repository, then check out the SHA in the worktree (`FETCH_HEAD` of another
  worktree is wrong) and `|| exit 2` on checkout.
- Worktrees and build trees only on the external build volume (`$BUILD_VOLUME`) (`aiverse-worktrees/<name>`,
  `AIVERSE-builds/<name>`); never print those absolute paths in public files.
- Default CMake generator (Ninja is not installed); focused targets; `-j 4` per the latest MAIN instruction (older
  jobs used `-j 8`); jobs under about 40 minutes; no installs, no network except git fetch.
- The Mac's python has no Pillow: tests needing it skip or use stubs (`tests/site_scene.py` falls back to a blank
  atlas; `tests/signs.py` reports the raster as NOT RUN; `tests/plan_shadows.py` cannot run there).
- Medical SDK 1.5.3 ZIP (SHA-256 83bee788…e59a) is found on `$BUILD_VOLUME` by hash and installed into a disposable profile;
  Studio Web `node_modules` are linked from an existing build.
