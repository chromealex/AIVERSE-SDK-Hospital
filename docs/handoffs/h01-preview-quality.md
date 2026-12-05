# H01 — independent Preview quality and idle refresh

2026-12-05; branch feature/native-preview-integration; parent 6d14d35404092431b0fc1ebd3baf0d1b8d45f763. Engine presentation reference: AIVERSE 86a46debfa5413ecb810b0aad9473e370c73b342 (development, not a compatibility pin).

Changed preview/preview.html, tests/preview_quality.test.mjs and docs/native-preview-integration.md. Each View owns its quality, live toggle, motion/refresh timestamps and resolution label. The inline policy preserves aspect and caps requests below the existing native limits; input, frame retirement, session isolation and picking grants stay unchanged. Resize refresh targets the changed view, and pagehide clears the new refresh timer. No new package privileges, dependency, Medical API, saved map state or engine pin.

Verification at implementation: exact connector source inspected; four regression cases authored for quality, settling, refresh policy and controls. Direct git transport from the Linux environment fails DNS. Native WebView/GPU, full package/manager acceptance and performance measurement NOT RUN. Follow-up verification should execute the policy fixture and record scope. Do not release or merge to main.

Next: frame transport telemetry and per-session camera bookmarks.

## Executed follow-up verification

Actual Node 22.16.0: 3/3 policy tests PASS on the isolated inline policy excerpt copied from the committed HTML; connector equality confirmed exact 944-character policy excerpt, local SHA-256 4927d2e1a05bbcfb596c6ca1743253ebc586abbf1b07f4012efeb85d5298bafc. Local git hash-object for test fixture matched committed blob 314031b7cc1a91f2ba58c9f21f6fc151f3bd7daa. Fourth test's markup and timer-cleanup assertions evaluated statically against full committed HTML, not executed via Node. Actual direct git ls-remote exit 128 (DNS). No complete HTML/DOM execution or package test claimed.
