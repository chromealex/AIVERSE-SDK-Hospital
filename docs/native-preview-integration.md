# Hospital SDK native preview — development integration

This is a read-only H01 Foundation integration slice. It is not a Hospital SDK release, medical workflow implementation, or acceptance of the approved construction design.

- The two panels use the real AIVERSE private renderer through the installed-preview contract. Floor overview is orthographic; detail is an independent perspective camera. Both use the same explicitly approved saved map. Map changes close both sessions and open new ones. Mouse pan/orbit, wheel zoom, frame-bound picking, focus and read-only inspector are presentation only.
- The native host owns project data and authorization. The panel cannot create or edit authored objects, run a shift, change map history, or use Medical native operations. No fictional data is automatically fabricated and no real patient/facility data should be used.
- Candidate host implementation: AIVERSE feature/studio-preview-sessions at ac9c8c72832f5f6cf1fadd6e10e91f03cedd1372. This is a development reference, NOT an engine compatibility pin. Medical dependency remains 1.5.3 baseline in dependencies.json. Actual Medical runtime/dependency resolution is not connected to this preview-only artifact.

## Stage a development artifact

Run from the Hospital repository root:

```sh
python3 tools/stage_preview.py --output "$PREVIEW_STAGING"
python3 tests/test_preview_package.py
```

The staging tool writes hospital-sdk/plugin.json and the exact hashed preview.html body, refuses an existing directory, and does not install or update any package. The artifact is intentionally preview-only and not a complete manager/release package.

For a **separate disposable development profile** only, launch a compatible native Studio build with AIVERSE_STUDIO_PLUGIN_HOME set to the absolute staging directory. Open a project containing a synthetic saved map. In Extensions → Installed SDK preview, enter hospital-sdk, enter the saved map path (maps/...json), optionally approve picking, then confirm the native permission dialog. No real patient or facility data. The fixed default cameras are illustrative for an origin-near demo; pan/zoom as needed. Native host must be compiled and tested first.

## Acceptance

1. Confirm denial leaves no window or preview sessions.
2. Approve a synthetic map, obtain both real native images, verify cameras are independently controlled and main Scene/history remain unchanged.
3. Pick an object with permission granted; repeat with permission denied. Close/reopen, change project, and inspect retirement. No stale tickets or cross-panel images.
4. Repeat on supported desktop hosts with actual GPU captures and inspect narrow layout. No screenshot is included until captured from the running native renderer.

Actual native build, GPU acceptance, JS/WebView interaction, dependency manager integration and Hospital Foundation acceptance have not been performed. The staged artifact does not satisfy the dependency contract for a release. Do not update engine.lock, publish a catalog download, or merge to main on this evidence.

## InputFlow migration (development only)

Navigation now forwards bounded physical input snapshots to studio.previewSession.input. The engine's session-scoped InputFlow owns Pan/Orbit/Zoom/Look/Fly and keyboard Focus. The floor camera uses the orthographic mapping context. No camera movement resolver remains in the SDK; reset/focus buttons retain explicit programmatic camera updates and picking remains frame-scoped. Requires the candidate engine's new input endpoint (no accepted engine pin). Older hosts lacking the endpoint fail explicitly rather than using an alternate local input system. Native, WebView and package acceptance pending.

Physical selection now also uses InputFlow: DOM press, motion and release samples carry only optional displayed-frame coordinates; the native Select action checks drag slop, modifiers, frame generation and existing picking grant. Programmatic direct picking remains a host API, not used by this UI. Queue overflow cancels rather than dropping edges. Requires the updated candidate host; runtime acceptance pending.

Studio's trusted Input panel owns local preview keyboard remapping. Hospital reads the effective binding snapshot returned by native session open for its hints; it cannot edit the profile. Reopen sessions after saving new keys. Candidate engine only, no approved compatibility pin.

Touch and standard browser gamepad physical samples now use the same native InputFlow session endpoint. Touch: one finger orbits/pans according to camera projection, two fingers pan/pinch, tap selects if granted and frame-valid. Standard gamepad: sticks fly/look, bumpers vertical move, triggers zoom, Y focus; only the focused viewport polls, and disconnect cancels pad controls. Requires a native WebView exposing the browser Gamepad API; this has not been certified on macOS, Windows or Linux. Device bindings fixed for now; no engine compatibility pin.

The shared Studio camera profile now includes right/middle mouse swapping and compatible gamepad stick/trigger/button remapping. Hospital displays the effective session device metadata on open. It does not interpret the bindings or mutate profiles; native InputFlow owns all action resolution. Reopen the preview after saving new settings. Runtime acceptance pending.

If no standard browser controller is exposed, the focused Hospital viewport requests `nativePad:true` on its ordinary physical input sample. The host may resolve native gamepad actions only with native foreground focus and the existing owner grant. No device state is exposed to Hospital. The native fallback is disabled while the Game host owns polling. Actual hardware/WebView acceptance remains pending.

## Independent Preview quality (development only)

Floor overview and Detail each have their own Performance, Balanced (default), Detail selector and Live refresh toggle. Idle maximum side/square-area limits are 256/192², 512/384² and 1024/768² pixels respectively, halved per dimension while moving. Motion uses the same native InputFlow and camera API; the view returns to its settled resolution after motion even when Live refresh is off. Live refresh requests unchanged images at most once per 1200 ms when not hovered, with a 250 ms scheduling tick; a failed periodic refresh has a retry delay. Manual Refresh, resize and camera changes continue to work. A failed initial frame requires an explicit retry or another input/resize event. The actual delivered resolution is shown under each toolbar. Controls remain local to the mounted view across map changes, not persisted to disk. The artifact stays self-contained with the existing preview ABI, hash verification and native permission grants.

Policy tests: `node --test tests/preview_quality.test.mjs`. Real WebView/GPU acceptance is still required; no release or engine compatibility pin change.
