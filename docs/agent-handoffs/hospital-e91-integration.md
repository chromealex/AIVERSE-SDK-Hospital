# Hospital E9.1 integration

Stage 1 3ae39f84d2a8a76c8437315c2d58643a0cbbe983 combines the completed
local E9.1 implementation d9626fd with the Studio compatibility line
326a82a. The common base and remote main were 3baf428. The original E9.1
tree was clean with a final handoff and no observed active build. The
road network build conflict was formatting only. Retained the newer
engine lock and the separate native lift API compatibility. No platform
acceptance, packaging approval or external publication is implied.

Next use the shared Hospital transaction World for mutable bed statuses,
preserve existing DB format and validate with synthetic cross-version
checks. Treat bed geometry, eligibility and display codes as layout data.
