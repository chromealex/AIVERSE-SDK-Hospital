# H01 native preview integration handoff

Base Hospital SDK 50d76413; branch feature/native-preview-integration.
Candidate engine source ac9c8c72 (not accepted, no engine pin).

Added preview/preview.html with two native frame-backed independent cameras, saved-map selection, pan/orbit/zoom, frame-scoped pick and local metadata Inspector. Added tools/stage_preview.py and tests/test_preview_package.py; development-only manifest computed from exact HTML bytes. No external dependencies or second package manager. No construction tools, shift simulation, Medical operations or authored changes.

The external SDK manager must later support preview declaration/file verification and dependency resolution. The development staging profile is explicitly separate from production installs. Medical baseline unchanged. No release, no main merge, no engine.lock. Tests authored, native and package runtime not run. Next verify staging, build candidate Studio and actual two-camera GPU/picking/isolation acceptance before owner review.
