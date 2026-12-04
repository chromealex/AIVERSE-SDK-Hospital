# H01 — InputFlow physical selection

Implementation cc7256099cbdcfaefc09641b672f1ab71d3edf50; branch feature/native-preview-integration; engine candidate 7aabed7d2cd97f40a252325772469490c7884bd8 (not accepted or pinned).

Hospital preview now forwards press/move/release and optional frame coordinates to native InputFlow. Native Select decides click versus drag, checks grant and frame generation; no direct physical pick RPC. A no-motion press does not force frame retirement; queue overflow cancels input. No authored changes or Medical runtime integration.

Verification: JavaScript syntax compiled with Function constructor without execution before commit. Package staging, native, browser/GPU and owner acceptance NOT RUN. Next run focused regression plus real two-camera click/drag, denied-grant and stale-frame cases; complete profiles/devices and manager integration. No release/main merge/engine pin.
