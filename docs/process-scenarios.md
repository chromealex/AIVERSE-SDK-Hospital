# H11/H12 · synthetic process scenarios

Development only; no clinical validity or real data. Uses AIVERSE's shared `aiverselib/process/ProcessSimulation.h`; old `forecast_run` is unchanged. The SDK pins a temporary engine integration branch retaining the previous engine revision plus the exact H10 shared header. Re-pin after the main integration and full tests.

Actions under `hospital_foundation`: `process_scenario_run {scenario,seed?}`; `process_scenario_compare {baselineScenario,variantScenario,repeats,seed?}`. Coordinator or tester only, demo source only. The handler returns before opening the project DB. Roles are still synthetic role selectors, not production authentication.

Scenario fields: `horizonMs`, `pools:[{id,capacity}]`, `jobs:[{id,arrivalMs,steps:[{pool,durationMs,jitterMs?}]}]`. Numeric positive stable IDs, no identifying fields; unknown scenario fields rejected. Up to 128 pools, 5000 jobs, 128 steps/job, 100000 total steps, 100 repeats plus engine comparison work budget. All durations in integer ms. Baseline/variant must share IDs, arrivals, horizon. Seed <= 2147483647; derived uint64 seeds are serialized as strings.

Result: completed/queued/inService, observed wait (including elapsed wait of unfinished jobs), resource utilization in permille and maximum queue. Comparison gives paired results, empirical p05/p95 deltas and a first paired sample with resource metrics. Not a confidence interval or medical forecast. No writes.

Studio History panel contains a synthetic ED preset with explicit hypothetical values: registration, triage, exam, diagnostic for every third synthetic job, exit. Adjust the arrival interval, horizon and baseline/variant capacity; compare, see completion and queue summaries. Does not read the building, clinical records or real resource schedules. No bed occupancy across steps, travel, severity, clinical decision, priority, multi-resource acquisition, staff calendars, calibration or live integration.

Acceptance: `node --test tests/process_scenario.mjs`, `python3 tests/process_scenario.py "$AIVERSE_STUDIO_PLUGIN_HOME"` with verified profile; old `tests/history.py`, MCP and native Studio panel smoke and Mac gate. No production use until H08/H09 and later security/data admission.

Focused native adapter verification (no full plugin or Studio build required):

```sh
mkdir -p "$BUILD_ROOT"
SIMULATION_INCLUDE="$(python3 tools/simulation_sdk.py "$BUILD_ROOT")"
${CXX:-c++} -std=c++20 -Wall -Wextra -Werror -pedantic -O2 -I. -I"$ENGINE" -I"$ENGINE/libraries/include" -I"$SIMULATION_INCLUDE" \\
  tests/process_scenario_native.cpp "$ENGINE/engine/data/Json.cpp" "$ENGINE/engine/core/Fixed.cpp" \\
  -o "$BUILD_ROOT/process_scenario_native"
"$BUILD_ROOT/process_scenario_native"
node --test tests/process_scenario.mjs
```

Scenario parsing and reports (schema 1) come from the [AIVERSE Simulation SDK](https://github.com/chromealex/AIVERSE-Simulation-SDK) through its `aiverse::Json` adapter; `src/ProcessScenario.h` keeps only Hospital roles, the demo source and the envelope. `simulation-sdk.lock.json` pins the SDK revision and header checksums. `build.py` and `tools/simulation_sdk.py` download the pinned headers into `build/` and verify them, or use a checkout from `--simulation-sdk` / `AIVERSE_SIMULATION_SDK`. The headers are part of the model fingerprint.

This test exercises the actual engine JSON adapter, not the plugin host; the headless profile and Studio tests remain mandatory. Unknown or repeated keys, wrong role/source, and non-integer numeric literals are refused. Roles are still not production authentication.

## H11c — совместные ресурсы и удержание коек

Optional `additionalPools:[id,...]` per step and `retainedPools:[id,...]` per job (up to 16 distinct IDs each). All step claims and first-step retained claims are atomic; retained claims stay held through all waits and steps and release after the last step. Retained and transient pools must be globally disjoint. One slot per ID. SDK caps total claims at 100000; comparison also obeys engine budget. `occupiedAtEnd` aliases the existing resource `inServiceAtEnd` including retained occupancy; queue counts per resource can overlap. Old inputs remain valid.

Studio What-If includes a synthetic surgical preset with admission, simultaneous room/surgeon/anesthesiologist/equipment, recovery and cleaning. Bed capacity is held from first dispatch to the end of cleaning. Staff and equipment are configurable aggregate pools, not authenticated individuals or actual bed IDs. No clinical guidance, schedules, emergency priority, or real calibration. Layout mode uses the primary service locations only; staff/equipment and retained beds remain abstract. See tests/process_surgery.mjs and tests/process_scenario_native.cpp.

## H12b — календари мощности и приоритеты

`pool.calendar:[{atMs,capacity}]`: strictly increasing time inside scenario horizon, 0..nominal capacity, <=1024 changes per pool; absent means nominal availability. Changes and completions apply before dispatch; no preemption. `job.priority` 0..100, default 0, highest eligible first. Linked pairs require equal priorities and paths. New response fields: `availableSlotMs`, `overCapacitySlotMs`, `availableAtEnd`, optional `scheduledUtilizationPermille` (undefined at zero scheduled capacity), and `priorityGroups` with observed waiting and completed/queued/inService counts. All group/resource metrics in paired response refer to first sample only. Old `utilizationPermille` retains nominal denominator.

Studio daily aggregate shift window for ED triage/exam or surgical surgeon/anesthesiologist/nurse pools; independent baseline/variant end, shared start/break, equipment downtime, every Nth synthetic job high priority. Disabled by default; same job population and priority for both variants. No individual shifts, holidays, hard fit before closure, overnight window, real clinical triage, or stochastic arrival model. Non-preemptive excess slot time is a model metric, not payroll overtime. API supports arbitrary capacity changes (e.g. partial staffing, multi-day closures). No changes to working data. Focused test: node --test tests/process_calendars.mjs.

## H13 — bounded synthetic resource optimizer

`process_optimize {scenario, choices:[{pool,options:[{id,capacity,calendar?,cost}]}],limits:{budget,fixedCost,minCompleted,maxMeanWaitMs,maxGroupMeanWaitMs,repeats,top,seed,objective}}`. Objective lowestCost or lowestWait. All costs are explicit nonnegative integers for the modeled horizon, fixed cost covers unvaried resources if supplied. Base scenario is unchanged. Every candidate uses the same arrivals and random seeds. Each repetition must meet completion and mean-wait limits, including worst priority-group mean; censored wait includes elapsed waiting only. Up to 512 combinations; reject oversize work rather than silently sample. Response includes exact enumerated counts, selected capacity/calendar/cost and top feasible rankings. No working journal access. Empty rankings mean no feasible solution in the given grid. This is not a clinical recommendation or a validated financial estimate. Spatial optimizer and individual roster integration are not implemented in this stage.

Studio H13: abstract ED/surgery scenario, all integer capacities between base and variant and distinct schedule profiles (scaled to candidate capacity). Rates per variable pool are user-entered conditional units per scheduled slot-hour, rounded up per option; constant costs for other pools are explicit, not inferred. Set cost/wait objective, budget, min completion percentage (rounded up to count), worst-run population/group wait limits. Displays up to five ranked feasible alternatives, including selected schedule changes, cost and worst-run metrics. Linked layout mode explicitly disables optimization until spatial support lands. No auto-apply or pricing claim.

## H13b — spatial optimization

`process_layout_optimize` accepts the same scenario/choices/limits as `process_optimize`, plus publishedRevision, flowRevision, mode, and placements:[{id,poolRooms,cost}]. Up to 8 placements; combined placements × resource choices <=512 and shared work budget. Immutable published plan and current flow snapshot. Each placement uses the same primary service room mapping and route expansion as What-If, with stable stochastic service sampleKey (original step index + 1); unreachable routes reject only that placement and are counted separately. Explicit relocation cost is added to fixedCost. `lowestElapsed` ranks observed arrival-to-completion/horizon time; optional maxMeanElapsedMs is a worst-run mean bound. Incomplete processes are censored; completion constraints remain essential. `placements` reports nominal full-path travel mean and route legs; ranked entries identify placementId. Abstract resource capacities are NOT inferred from room size, and staff/equipment movement, congestion, and real validation are not modeled.

Studio H13b enables optimizer in linked layout mode. Use the existing primary-room selectors for the current placement, optionally assign alternative rooms and a one-time conditional relocation cost; UI tests one or two explicit layouts, API up to eight. Placement-only search uses a zero-cost identity resource choice; fixed cost covers unchanged resources. Added full elapsed objective/constraint and ranked placement/route diagnostics. No silent fallback when linked context is missing. No automatic edits to plan or working state.

## H13c — independent synthetic holdout

Both optimizer actions accept optional `limits.holdout:{repeats,arrivalJitterMs,peakPermille}`. Up to 100 repeats per regime; jitter is independent uniform displacement of the fixed job population; peakPermille 1000..4000 compresses arrival intervals around earliest original arrival (does not add jobs). Existing limits apply per run. Returned training rank is unchanged, with per-row `holdout.nominal` and `holdout.peak`: repeats, passed, overlapping completion/wait/group/elapsed failures, worstCompleted, completedAcrossRuns, meanWaitMs, p95MeanWaitMs (of run means), meanElapsedMs and worstGroupMeanWaitMs. Shared service and demand seeds across candidates use separate domains from training. Linked candidates retain route-expanded steps and stable service identities. Aggregate validation budget is separate, up to 2M work units across both regimes. Invalid or oversized requests fail explicitly. No holdout field means old behavior. Results are synthetic empirical robustness, not real-world clinical or financial validation; do not rerank or tune on the same holdout and call it independent.

Studio H13c: independent holdout on by default (20 draws per regime, ±5 simulated minutes, 200% peak density), adjustable or disabled. Per-rank table shows pass fraction, worst completion, average and p95 of run means, mean elapsed and overlapping reasons. The original search ranking is retained. No clinical certification or real-world probability claims.
