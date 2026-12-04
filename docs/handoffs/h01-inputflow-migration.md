# H01 — InputFlow navigation migration

Hospital implementation 21259e3a5e911677d2c3489534448a4f1d163bb3; branch feature/native-preview-integration. Engine candidate implementation a32f581c07a418d5bd1203f87b75a36d8561b01c on feature/studio-preview-sessions (development only, no compatibility pin).

Changed preview/preview.html and docs/native-preview-integration.md. Native session input resolves Pan/Orbit/Zoom/Look/Fly and keyboard Focus. Browser collects bounded physical samples only; no local camera navigation calculations. Orthographic and perspective views independent; native frame retirement precedes input. Explicit presets and bounds-based focus remain programmatic; frame-scoped picking retains its existing UI gesture and permission checks. No authored project changes, no native Medical dependency changes, no release.

Verification: fetched the exact committed preview/preview.html and compiled its inline JavaScript with Function constructor without execution; syntax OK. Native C++ tests, browser/native bridge, package staging test, GPU/visual acceptance NOT RUN. Next run the engine preview input regression, Studio Web build, staging test and both cameras on real native GPU; migrate physical pick bindings and connect InputFlow profiles before full acceptance. Do not update engine.lock or merge to main on this evidence.
