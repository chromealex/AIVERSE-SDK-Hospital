# H01 — effective mouse and gamepad profile

Hospital implementation ba335a65a0b23258955070aa9dea411e8da28320; engine candidate e1a2d42780452a614a611be2260786965542684f (development only).

Displays session-effective mouse and gamepad stick/trigger/button bindings from native open response. Native InputFlow remains the only resolver. No settings mutation capability, project edits or engine lock changes.

Verification: inline JS syntax parsed without execution. Native, package staging, actual WebView and GPU tests NOT RUN. No release or main merge.
