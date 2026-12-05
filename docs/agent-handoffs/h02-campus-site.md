# H02.11 · Campus site: several buildings, helipads, ambulance access, parking · 2026-12-05

Owner requirements of 2026-12-05: several hospital buildings on one campus; helipads on a roof or on the ground;
access roads and parking for ambulances, staff and visitors; every scene sign a texture, in English. Functional
development continues with deferred visual acceptance (owner permission of H02); this is not acceptance.

Branches: `feature/campus-site` (on the engine re-pin `feature/engine-pin-dec05`), then `feature/panel-input`
(plan and site editing through the engine's 2D panel InputFlow, AIVERSE `feature/hospital-engine-dec05`).

## Model (schema 1, all fields optional; old plans validate and replay unchanged)

- `buildings[]`: `site {x, y, angle}` places the building on the campus (centimetres, x east, y south, quarter
  turns clockwise about the local origin); `roofLoadT` is the roof's load rating in tonnes (project parameter).
- `site.connections[]`: `{id = passageId, kind: path | corridor | skybridge | tunnel, widthCm, via[]}` turn the H02
  named passages into measured links. Rules: path joins ground-floor rooms with entrances; gallery joins equal floors
  not above the ground floor; skybridge joins equal floors above it; tunnel joins lower floors; ground paths and
  galleries may not cross a third building or a helipad safety area.
- `site.helipads[]`: `placement ground | roof`, position, `sizeCm`, `loadT`, `approachDeg` (15° steps), `room`
  (ground: receiving room with a ground-floor entrance; roof: lift landing on the top floor). Checks: safety area
  inside the roof or clear of buildings, lots, roads and other pads; roof load; lift core; every other building
  under the approach/departure slope.
- `site.roads {network, types}`: the engine's own `roadNetwork` (metre cells) and optional `roadTypes`. The plugin
  links `engine/roads/RoadNet.cpp`, `RoadTypes.cpp`, `engine/core/FixedMath.cpp` and reports the engine's geometry
  issues; it adds lane width and turning radius against the vehicle profile and clearance from buildings, pads and
  lots. `site.gates[]` mark entries from the public road; `site.dropoffs[]` (ambulance or visitor, edge, position,
  side, canopy, receiving room) must be reachable from and back to a gate and lie within the drop-off distance.
- `site.parking[]`: staff, visitor or ambulance lots with computed capacity (rows × stalls, accessible stalls),
  access node reachable from a gate, no overlap with buildings, pads, roads or other lots.
- `site.profiles`: walking and trolley speeds, lift and stairs times, level height, vehicle, helipad and parking
  parameters. All are configurable synthetic project parameters, not regulations.

## Operations (`hospital_foundation`)

- `validate` returns `site` (footprints, connection lengths, helipad zones, road lines, drop-off and parking summaries).
- `site_route {from, to, mode: trolley | walk, plan?}`: Dijkstra over doors, lifts, stairs (not for trolleys) and
  typed connections; per-step seconds.
- `site_arrival {source: helipad | ambulance, code, to, mode}`: landing or drive from the nearest gate, handover,
  transfer to the receiving room, route inside; total seconds.
- `parking_read`, `parking_set {id, parked, parkingRevision, commandId}`: synthetic counts on the saved draft,
  idempotent, capacity-checked, observer read-only.

## Studio

The plan toolbar has «Территория». The site view draws buildings, connections, helipads with safety square and
approach sector, engine road lines with their widths, drop-offs, gates and lots. The inspector places, moves,
rotates, duplicates (all floors) and deletes (with contents) buildings, edits connections, helipads, roads, gates,
drop-offs, lots and project parameters, runs arrival/route scenarios and parking counts. With `feature/panel-input`
the drawing takes drag placement, zoom, pan, rotate, delete and undo through `studio.panelInput`.

## Native export

`python3 tools/site_scene.py "$PROJECT" [--revision N | --published]` exports every floor of every placed building
through `tools/sync_scene.py` and composes `maps/site.json`: floors rotated (Transform yaw) and lifted by the level
height, the engine road network with drop-off bays as road stops, flat helipad, lot and canopy models, stable IDs,
`hospital-site.json` with skipped floors and reasons. Signs: one site atlas `content/hospital-signs.png`.

## Signs

Scene signs are quads with `HospitalSign:<key>` materials mapped into one atlas per project, rendered from English
text with the engine UI font (`tools/signs.py`). No Blender text objects or modelled crosses remain in
`tools/model.py` and `tools/furniture.py`. The committed `examples/Foundation`, `examples/Valley-Studio.zip` and the
catalogue thumbnails in `panel/art` still contain the earlier modelled Russian signs until they are regenerated with
the bpy pipeline.

## Evidence

Local (Linux container): `node --test tests/*.mjs` 31/31; `tests/site_scene.py` and `tests/signs.py` (with Pillow and
the engine font); panel bundle and `tests/site_panel.jsx` render smoke. Native C++: syntax-only compile of
`src/Plugin.cpp`. Mac results: see the next section, filled from the job logs.

## Studio captures needed (MAIN)

1. Campus example (`examples/campus.json`) in «Территория»: both buildings, skybridge and path, both helipads with
   safety squares and approach sectors, roads, gate, ambulance drop-off, two lots with capacity.
2. Each conflict highlighted with its message: buildings overlapping, helipad over a building, roof load too low,
   a tall building in the approach sector, a lot overlapping a road, a drop-off too far from the entrance.
3. Drag a building, a ground helipad and a lot; rotate a building with R; undo and redo.
4. Duplicate the diagnostics building, rename it, place it; delete it with contents.
5. Arrival scenario: helicopter HP-R → C1 and ambulance AMB-1 → R204 timelines; parking 9/13.
6. Native site project from `tools/site_scene.py` in Studio and the player: rotated building, floors at height,
   roads with the drop-off bay, helipad marking, parking signs, ambulance canopy sign.
7. Signs close-up in Studio and the player: «Nurse Station» with the green cross, «Reception», room number plates,
   «Entrance»; no modelled letters (compare with the earlier nurse station capture).
