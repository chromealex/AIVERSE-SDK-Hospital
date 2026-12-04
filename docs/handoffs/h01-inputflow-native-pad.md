# H01 — native gamepad fallback

Hospital implementation 1c3eb81128c4db894d5e6e3f18aca9f735c68f66; engine candidate 1c903863d8d0551f42b51ae146f4bd75b835a1f3 (development only).

Focused Hospital preview requests a native gamepad sample when no standard browser pad is available. Engine verifies native focus and ownership, applies InputFlow and returns actions, never raw native device state. No project edits or engine lock changes.

Verification: inline JavaScript parsed without execution. Native compilation, package staging, actual WebView/hardware and GPU tests NOT RUN. No main merge or release.
