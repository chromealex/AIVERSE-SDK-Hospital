# H01 InputFlow policy — 2026-12-05

Branch feature/native-preview-integration; rule commit de88fe34aba9d6d1a5e41ed66d1cceb996587798. Engine policy PR https://github.com/chromealex/AIVERSE/pull/313.

AGENTS.md now requires shared InputFlow for interactive controls. Existing preview/preview.html still computes navigation locally and submits camera coordinates; not compliant. No runtime or dependency changes, no engine pin, no Foundation acceptance. Next: engine-owned preview input endpoint with independent owner state, migrate Hospital and Studio Web consumers, verify focus/capture/rebinding and native two-camera isolation. Tests NOT RUN (documentation-only stage); no release or main merge.
