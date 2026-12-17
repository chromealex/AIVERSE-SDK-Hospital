# H15 — offline IFC / BIM import foundation

First scope: synthetic IFC2X3/IFC4, a single building, rectangular upright axis-aligned space extrusions and explicitly filled rectangular door openings. Engine neutral exporter: [AIVERSE H15 feature](https://github.com/chromealex/AIVERSE/tree/feature/bim-ifc-h15), `tools/importers/bim/ifc_extract.py`. Optional external IfcOpenShell 0.8.5, not bundled, dependency verification and approval pending. From that engine checkout, run `python3 tools/importers/bim/ifc_extract.py input.ifc output.json --synthetic`. No source path is stored in the interchange. No automatic import or install.

In Hospital, open the New plan chooser and select BIM JSON. The included `examples/bim-synthetic.json` is a handcrafted neutral fixture (not extracted from IFC). Preview uses pure `importBimPreview`, then the existing validate operation. Review skipped objects and validation issues; explicitly confirm replacing the unsaved plan. No write/publish occurs. Existing edit/occupiedConflict guard, undo history, and normal revisioned Save with backend occupancy reconciliation remain in force. No import of occupied beds. No automatic assignment of ward/hall, departments or medical resources.

Coordinates: original IFC GlobalIDs, storey elevations and source origin are metadata; one building maps to main, sorted floors 1..31, horizontal metres converted to cm after rebasing to the minimum accepted footprint origin, with <=0.5 cm quantization per endpoint. Existing 3D vertical spacing unchanged; original elevations are NOT applied to 3D transforms. Rooms must fit current rectangular Hospital bounds, 0.8..50m, no overlaps. Doors only for an unambiguous exact common boundary (1 micrometre comparison tolerance), opening spans the boundary and fits both rooms, lower opening within 5cm of both floor bases, upper within both room heights. No snapping across physical wall gaps, no guessed exterior entrances, no topology from unsupported shapes. Unsupported items diagnosed. Input 8 MiB, plan 3 MiB, 2048 rooms/4096 doors, <=31 levels. No live/real building use; synthetic flag is an operator declaration, not a privacy detector.

Tests: `node --test tests/bim_import.mjs` on synthetic neutral fixtures. Actual IFC conversion, full native/Studio validation and rendering, Mac gate, arbitrary polygon/wall-thickness topology, multiple buildings, vertical connectors, equipment, incremental reimport and real-data readiness remain open.

## H15b.1 — campus placement and storey elevation

The chooser now calls `importBimCampus`, which partitions the same neutral schema by explicit building/storey ancestry and reuses `importBimPreview` for each building. Up to 16 buildings, 31 storeys per building, 496 storeys total, 2048 rooms/4096 doors total. Buildings sorted by GlobalID, first maps to `main`, remaining IDs derived from GlobalID. Local floor coordinates and site placements preserve relative global positions within 1 cm combined rounding; common horizontal and vertical source datum retained. Explicit storey base `elevationCm` (0..100000 relative to the minimum original storey elevation) preserves the vertical offset of different buildings. Storeys must be at least 2 m apart. Spaces whose floor differs by more than 5 mm from their declared storey are diagnosed and excluded. No cross-building links are inferred. Main/secondary building mapping is stable for an unchanged building set; incremental reimport is not supported.

`src/FloorElevation.h` and `tools/floor_elevation.py` implement the same integer-centimetre elevation contract: explicit anchors sorted by floor index, intermediate levels interpolate, outer levels extrapolate nominal height, no anchors preserves `(level-1)*levelHeightCm`. Native `shape` checks anchors and `Site` uses the next floor base for roof height; existing `site_scene.compose` uses floor bases for entity and light transforms, cutaway massing tops and roof pads. Nominal height still used above last anchor; not the IFC wall/ceiling geometry. Individual floor player export remains local; vertical travel times still use existing per-level profile. Campus cache version 2 uses new site folder names, old floor caches unchanged. No real data, actual IFC parser or full scene acceptance claim.

Test fixture `examples/bim-campus-synthetic.json` is handcrafted. Focused `node --test tests/bim_import.mjs tests/bim_campus.mjs`, `python3 tests/floor_elevation.py`, and `c++ -std=c++20 -Wall -Wextra -Werror -pedantic -I. tests/floor_elevation_native.cpp -o "$BUILD_ROOT/floor-elevation"` then execute. Full `python3 tests/bim_campus.py "$AIVERSE_STUDIO_PLUGIN_HOME"` and `python3 tests/site_scene.py` include actual host and composition acceptance respectively. Do not equate helper checks with rendered campus validation. Next: explicit boundary topology through wall thickness, arbitrary polygons, actual wall/roof heights, stairs/lifts and equipment.

## H15b.2 — explicit thick-wall portal topology

Neutral doors may include `spaceIds` (two distinct IFC space GlobalIDs from explicit internal physical space-boundary relations, see engine feature). A positive gap of 1..100cm is accepted only with this explicit pair, both facing boundaries within the opening bounds and vertical fit; no automatic snapping or room expansion. Door remains a line on lower coordinate face, `portalDepthCm` and `portalRooms` identify positive-axis depth and ordered room IDs. Native shape validates both faces, same floor/building, intersections with third rooms, and conflicting openings. Existing Floor emits one stable door link with depth; Site Router uses centre-to-face + throat depth + far-face-to-centre. Closures and flow rules remain on original door code. No width/clinical accessibility certification. Legacy coincident doors unchanged. Studio preview cuts both perimeter faces and paints threshold; editing cannot invalidate a portal without removing it first. Copy discards IFC/portal identity. Scripted badge crossing and native floor/campus 3D export explicitly reject thick-wall portals until corresponding geometry and telemetry support is implemented. No full wall solid reconstruction, arbitrary polygon, or actual IFC parser claim. Handcrafted `examples/bim-portal-synthetic.json` tests a 25cm gap. Full installed-profile fixture `tests/bim_portals.py` pending. See H15b.2 handoff.

## H15b.3 — native thick-wall assembly

`tools/portal_mesh.py` is the pure geometry/preflight owner for the existing Python floor exporter. For each explicitly linked room pair it reconstructs the common facing wall strip with real gap thickness (1..100cm), removes both legacy face wall spans, partitions the strip into full-depth piers and doorway openings. One `door` assembly owns the flush 12cm floor slab threshold (top at room floor) and the lintel above clear height. Jamb/reveal surfaces are exposed faces of full-depth solids, no trim narrows the opening. The wall is reconstructed from common room bounds; it is **not the original measured IFC wall solid**. No leaf, frame hardware, swing, stair or collision certification. Unrelated wall geometry stays legacy. Stable door ID and deterministic wall segment IDs survive exporter runs.

New BIM portal records carry `portalHeightCm` (opening top relative to floor, rounded down) and `portalWallHeightCm` (minimum adjacent space ceiling, rounded down); both required if either is present. Opening floor must align with both spaces within 5mm. Old H15b.2 records without either height use 200cm opening and 240cm reconstructed wall, explicitly nominal. Reconstructed wall height is not a measured wall height. Preflight rejects mismatched faces, multiple intersecting wall strips, third-room intersections, incompatible legacy walls/openings, shell-room combinations, overlapping portals and openings less than 14cm from either end of the common span (legacy return clearance). Campus preflights placed portal floors and rejects heights greater than available storey interval, including nominal top interval. No unsupported portal floor is silently omitted from a placed campus. Lower cutaway massing includes the reconstructed strip.

Existing `tools/model.py`, `sync_scene.py` and `site_scene.py` are wired to these geometry helpers. Floor/campus cache exporter version 3 (schema unchanged); plugin status reads `v3`, previous cached exports must be regenerated, no destructive deletion. Export verification requires exact expected wall bindings in addition to original primary assemblies. Scripted badge crossing remains blocked for these portals.

Focused tests: `python3 -m unittest discover -s tools -p test_portal_mesh.py`, `python3 tests/sync_scene.py`, `python3 tests/bim_portal_mesh.py`, `node --test tests/bim_import.mjs tests/bim_campus.mjs tests/bim_portals.mjs`. Actual Blender/GLB acceptance: `python3 tests/portal_export_real.py` with the same bpy/ENGINE environment as model.py; checks baked primitive bounds, stable door binding, cache reuse and campus assembly. This real-export fixture has NOT RUN here (bpy/Blender unavailable). Full native status, campus composition/render, Studio/Mac and real IFC parsing remain mandatory before release.

## H15b.4 — scripted two-face crossing

The existing synthetic Badge round-trip now accepts a validated positive-depth portal. Use the original door code and ordered endpoint links. Start and end approach distances are computed from the corresponding real room face and trimmed against furnishings by existing logic; integer-cm midpoint of the throat is the gate. Optional `fromFace`, `toFace`, and `portalDepthCm` accompany the existing walk JSON, tester-only, with old line doors keeping the previous JSON shape. The 20-second round trip and synthetic zone transition at elapsed seconds 5 and 15 remain unchanged; midpoint is a scripted attribution rule, not measured presence or actual clearance certification. Display draws both faces and midpoint. Existing telemetry, role filtering, replay and lifecycle behavior retained by design. No new path solver, no physical motion/collision, no change to real tracking. Full `tests/portal_crossing.py` (installed native profile) and legacy `tests/crossing.py` remain acceptance gates. Focused `tests/portal_crossing_native.cpp` checks both directions/orientations and legacy zero-depth behavior.

## H15c.1 — vertical connector topology and measured storey differences

Neutral schema 1 optionally carries `verticalConnectors:[{id,name,kind,spaceIds}]`. The engine IFC feature emits explicit internal physical space-boundary associations to IfcStair or ELEVATOR IfcTransportElement; these are synthetic topology candidates, not a proof of physical accessibility. Hospital accepts up to 512 records and only existing imported landing spaces, one per floor in one building, 2..31 landings, consecutive stairs (lift can skip levels). Conflicting shared landings reject both groups. GlobalIDs remain unique across the interchange. No geometry/name/proximity inferred. Existing connector/connectorId and Floor shaft graph are reused; the reserved ID prefix ifc-vertical- and ifcConnectorId/ifcLandingCount keep original identity and group cardinality. A partial imported group produces no vertical links; mixed building/kind/count metadata rejects. Existing manual/legacy groups unchanged. Copy clears IFC connector identity; imported connector kind/code fields shown read-only. Deleting a landing invalidates that group until the plan is repaired/reimported.

Site Router computes ceil(abs(floorBaseA-floorBaseB)*secondsPerLevel/nominalLevelHeight), adds existing lift wait per edge, uses 64-bit accumulated time, includes verticalRiseCm (absolute rise/fall distance, sum along path) when explicit elevation anchors exist. Horizontal distanceCm remains unchanged. Without anchors exact legacy timing and route JSON preserved. Closures and flow rules use stable connectorId. Trolley routing excludes stairs and all imported lifts until actual cab/door clearance and accessible service policy is modeled; existing manual lift policy unchanged. No lift car scheduling, queues, speed/acceleration or stair tread geometry; time is a scaled profile estimate, not measured movement. The preview labels imported landings symbolically; floor and placed-campus native export refuse such plans rather than generate false kit geometry. Existing portal exporter/cache version 3 unchanged.

Handcrafted fixture examples/bim-vertical-synthetic.json has 3 levels (0,330,780 cm), 5 landing rooms, 2 stair edges and 1 express lift edge. Nominal profiles 20 s/360 cm stairs and 8 s/360 cm lift plus 30 s wait yield stair edges 19/25 s, total 44 s, express lift 48 s. These values are verified in the standalone numeric helper, not full router execution. Focused test `node --test tests/bim_vertical.mjs`, `python3 tests/sync_scene.py -v`, `c++ -std=c++20 -Wall -Wextra -Werror -pedantic -I. tests/vertical_travel_native.cpp -o "$BUILD_ROOT/vertical-travel"` and run the binary. Actual installed profile `python3 tests/bim_vertical.py "$AIVERSE_STUDIO_PLUGIN_HOME"` covers weighted route, closure and restrictions; NOT RUN in current environment. Engine actual IFC4 roundtrip expanded but not run. Next: physical stair/shaft/cab geometry and dimensional accessibility verification, then arbitrary space contours and equipment import.

## H15c.2a — справочные размеры марша IFC

Необязательное stairDimensions для явной двухэтажной лестницы проверяется по исходным отметкам этажей (допуск 1 см), числу подступенков и проступей и положительным конечным размерам в метрах. Preview показывает исходные размеры отдельно; недействительные данные диагностируются. В план, ECS, граф маршрутов и экспорт не добавляются. Нативный 3D-экспорт импортированных вертикальных связей и доступ каталок остаются заблокированы. Это проверка согласованности атрибутов, не проверка фактической геометрии, ширины или доступности.

## H15c.2b — профиль прямого лестничного марша

Опциональный stairGeometry (explicit stepped polyline extrusion) независимо проверяется в preview: число и порядок вершин, размеры, направление и ширина экструзии, обе полные кромки, исходные bounds двух принятых площадок. Сопоставление с принятыми stairDimensions с допуском 1 мм. Отображается боковой профиль и ширина/длина/подъём/ось. Некорректная геометрия диагностируется. Не изменяет сохранённый план, ECS, граф, экспорт или ограничения доступа; это не подтверждение безопасности. Перекрытия, лифты, ограждения и коллизии остаются отдельными этапами.

## H15c.2c — сквозные отверстия перекрытий

Необязательный slabOpenings проверяется независимо от лестниц: исходные уникальные идентификаторы, известный этаж, прямоугольные конечные границы, внутренний контур и полная толщина. Для каждой плиты одинаковые границы и этаж; пересекающиеся отверстия отклоняют всю группу. В preview отображаются размеры отверстия и толщина исходной плиты. Без автоматической привязки к лестнице, изменения плана, вычитания меша или изменения доступа. Неполные данные не подтверждают полную геометрию плиты и её несущую способность.

## H15c.2d — кандидаты лестница / отверстие

Необязательный stairVoidCandidates независимо перепроверяется только для ранее принятых профилей, отверстий и площадок. Требуется совпадение верхнего этажа, верха плиты с верхней кромкой, покрытие проекции марша в сечении плиты и примыкание верхней кромки к отверстию. Исключаются неоднозначные и общие совпадения. Preview показывает исходные идентификаторы; источник geometric-candidate означает геометрическое совпадение, не семантическую связь IFC. Ничего не сохраняется и не разрешает экспорт, изменение маршрутов или доступ. Полная геометрия плит, высота прохода и коллизии ещё не проверяются.

## H15c.2e — отдельный GLB preview синтетических мешей

Независимый офлайн CLI (Python 3.10+; доверенный локальный engine kernel из feature/bim-ifc-h15, commit e884e42b08682a255681b412f1b87d45dbf0dd0e):

```sh
python3 tools/bim_mesh_preview.py examples/bim-mesh-preview.json /tmp/bim-preview.glb --engine-kernel ../AIVERSE/tools/importers/bim/orthogonal_mesh.py
AIVERSE_ORTHOGONAL_MESH=../AIVERSE/tools/importers/bim/orthogonal_mesh.py python3 tests/bim_mesh_preview.py
```

Синтетический отдельный формат aiverse-bim-mesh-fixture; плиты требуют явно полного набора отверстий, не принимают частичный IFC slabOpenings. GLB 2.0 с локальными координатами, переводом Z-up в Y-up, плоскими нормалями, UV и простыми материалами. Файл создаётся исключительно в указанном новом пути, без записи в проект/кеш. Fixture иллюстрирует примитивы, не является пригодной для ходьбы лестницей или проверенной конструкцией. Не подключено к Studio, штатному экспорту кампуса или коллизиям. Engine lock не меняется.

## H15c.2f — отдельный JSON preview составных коллайдеров

```sh
python3 tools/bim_collision_preview.py examples/bim-mesh-preview.json /tmp/bim-collision.json --engine-kernel ../AIVERSE/tools/importers/bim/orthogonal_mesh.py
AIVERSE_ORTHOGONAL_MESH=../AIVERSE/tools/importers/bim/orthogonal_mesh.py python3 tests/bim_collision_preview.py
```

Требуется проверенное ядро движка c83a4d7f83dbf761f3d7e3129d162c281b634fc3 или совместимая более новая версия. Тот же синтетический fixture, общий anchor с GLB, ось Y-up, метры, локальные centerM/halfExtentsM и translationM для каждой группы. Детерминированные идентификаторы; лимит 8192 боксов на fixture. Отдельный JSON, без записи в план, ECS, физический мир или кеш. Полнота отверстий по-прежнему явно задаётся только для синтетической плиты; штатный IFC-экспорт не включён. Швы составных тел и поведение native physics ещё не проверены.

## H15c.2g — граница нативной физики

В ветке AIVERSE feature/bim-ifc-h15 реализован опциональный StaticBoxSceneBatch (implementation 65eaaf6f8b64509528341bd188688c3195965304, handoff 8ceea52dfc3a35536b2d78e2846a04ea50770aa3). Он принимает локальные centerM/halfExtentsM, translationM в метрах Y-up и непустой числовой токен владельца; использует существующий physics::Scene. Это группа отдельных статических тел, не новый физический мир. На стороне Hospital пока только план интеграции: (1) подтвердить native CTest static_box_scene и совместимость движка; (2) при загрузке синтетического проверенного ресурса сопоставить стабильный ID объекта с поколенческим ECS entity через штатный host; (3) создавать и удалять transient lease на структурном барьере того же владельца Scene, при удалении entity, выгрузке сцены или завершении проекта; (4) не сохранять physics handles в план или ECS snapshot, восстанавливать их из валидированного ресурса; (5) проверить контакты, швы, отверстия, отсутствие утечек и изоляцию при отсутствии/удалении SDK. Не вводить второй solver или второй мир. Полнота IFC slab inventory, native registration, Studio/Mac и совместимая ревизия движка ещё не подтверждены. Штатный экспорт кампуса, правила доступа и зависимости не изменены.

## H15c.2h — граница ECS жизненного цикла

В AIVERSE feature/bim-ifc-h15 добавлены StaticBoxAssetRef и StaticBoxEcsBindings (implementation 8b5c810a593c6b6c89d37f203009fd47f073a3a7, handoff a5152c50e54f536545f69cc657de6e16d540a469). Компонент содержит только immutable asset ID/revision и translationM. Адаптер читает существующий World, сопоставляет полный поколенческий Entity и хостовый токен, удаляет устаревшие тела и регистрирует новые через существующий Scene. Не второй физический мир. На стороне Hospital требуется после подтверждения нативной сборки: привязать проверенный ресурс к существующей сущности; обеспечить единый токен владельца; вызывать sync после flush, до физических запросов и шага; вызывать beforeWorldReset до clear, restore, замены мира и выгрузки сцены. Не хранить временные handles и не сериализовать cache; восстановление из неизменяемого проверенного ресурса. Отказ регистрации должен блокировать физический сценарий, а не оставлять старые тела. Полнота IFC slab inventory, actual native ECS/Box3D, persistence registration и штатный host scheduler ещё не подтверждены. Код SDK, engine revision, доступ и экспорт без изменений.

## H15c.2i — сохранение ссылок и восстановление физических ресурсов

В AIVERSE feature/bim-ifc-h15 добавлены версия 1 компонента StaticBoxAssetRef для существующего PersistentEcsRegistry (aiverse.physics.static-box-asset-ref) и opt-in адаптер StaticBoxSimulationBindings (implementation fe210358f00b65c7f1af23e51114eb3a6e5f7240, handoff c238d053d6b29b490e7400532086c8f55450dbb1). Сохраняются только asset ID, revision и три координаты, 40 байт на ссылку. Не сохраняются временные физические handles, токены владельца или cache. Хост должен явно зарегистрировать схему при setup, согласовать совместимость сохранений, встроить адаптер на место существующего physics owner callback после структурного барьера и обеспечить политику остановки при отказе. Инвалидация привязок при restore serial и штатном restore hook; при ручной выгрузке требуется явный invalidate. Нельзя считать пропуск отдельного physics callback автоматической отменой всего тика. Перед подключением Hospital необходимы реальная нативная проверка Registry/Simulation/Box3D и подтверждение полной геометрии IFC. Зависимость SDK и runtime не менялись.

## H15c.2j — нативный сценарий приёмки

В AIVERSE feature/bim-ifc-h15 добавлен CTest static_box_simulation (implementation c1102073776bce253eb01d002cda5c00f1c3c052, handoff 49bf4c5d6e51d0d3bb30793e5564ea1061714ad9). Адаптер требует singleAuthorityPhysics, не допускает command sink и повторную установку. Сценарий проверяет штатный Simulation/World/Scene, сохранение ссылок, snapshot и binary restore, ошибку checksum, удаление Entity через flush, отсутствующий ресурс и выгрузку. Локально реально пройдены 18 изолированных проверок трёх прежних тестов на GCC и Clang ASan/UBSan; нативная сборка нового сценария не выполнена из-за DNS. В BIM-ветке добавлен отдельный GitHub Actions workflow для семи native CTest; зелёный результат не подтверждён. Не сериализуются динамические тела и contact cache. До подтверждения native acceptance, полноты IFC и совместимой ревизии движка SDK не подключает адаптер. Runtime и доступность не менялись.

## H15c.3a — детали лестниц IFC

Необязательный stairParts из AIVERSE BIM проверяется независимо: уникальные ID, принятый лестничный connector, явный источник, конечные положительные размеры и тип landing/handrail/guardrail/balustrade. Только справочное отображение исходных прямоугольных деталей в BIM Import. Не полная сборка, не подтверждение покрытия ограждениями или доступности, не сохранение в план и не разрешение экспорта. Предыдущий нативный CI движка 47786753420 на 49bf4c5d прошёл 7/7 CTest; SDK runtime adoption всё ещё требует подтверждения совместимости и полного IFC-инвентаря.

## H15c.3b — наклонные поручни и стойки

Поддерживается preview новых stairParts с source ifc-aggregate-oriented-box (центр, правый ортонормированный базис, половинные размеры) и явных post/railId, stairFlightId/flightId. Проверяются размеры, ориентация, уникальность ID и согласованность цепочки принадлежности. Показываются локальные размеры и наклон самой длинной оси, если она однозначна. Это проверка формата доказательств, не независимый IFC-парсинг, не физическое крепление или полная сборка. Сохранение в план, mesh/collider export и runtime не активированы.

## H15c.3c — отдельное GLB preview ориентированных деталей

Используется доверенное ядро движка tools/importers/bim/oriented_box_mesh.py, implementation 5c002fbf797feb348ef0f8849c7b39d3de962047:

```sh
python3 tools/bim_stair_parts_preview.py examples/bim-stair-parts-preview.json "$BUILD_ROOT/stair-parts.glb" --engine-kernel "$AIVERSE_ROOT/tools/importers/bim/oriented_box_mesh.py"
python3 tools/bim_stair_parts_preview.py examples/bim-stair-parts-preview.json "$BUILD_ROOT/stair-parts-contact.json" --engine-kernel "$AIVERSE_ROOT/tools/importers/bim/oriented_box_mesh.py" --report
AIVERSE_ORIENTED_MESH="$AIVERSE_ROOT/tools/importers/bim/oriented_box_mesh.py" python3 tests/bim_stair_parts_preview.py
```

Отдельный синтетический fixture aiverse-stair-parts-fixture, части и явно заданные терминальные кромки, не полная геометрия лестницы. GLB показывает только детали, не меш марша. Отчёт aiverse-oriented-part-preview содержит OBB с общим anchor и правой Y-up системой, projected separation/near-contact/overlap для явного post/rail и rimMatch для явно выбранной площадки. Это не формат прежнего axis-aligned collision preview; произвольные ориентации нельзя подавать в StaticBoxBatch. Оба режима создают только указанный новый файл. Отчёт не проверяет крепёж, несущую способность, безопасность и пригодность для движения. Runtime, план, IFC импорт и штатный экспорт не меняются.

## H15c.3d — граница нативной физики ориентированных деталей

В BIM-ветке AIVERSE реализовано расширение существующего StaticBoxInput (implementation 49c726a15de49b10c1721773b8c556253992d4f5, handoff a12b9f5f0e948884f7501f64b7c00f92582d1488): axes — три локальные оси в мировом базисе Y-up, identity по умолчанию. Существующий Scene получает кватернион, без нового физического мира. Формат сохранения ссылки на immutable asset не менялся. Отдельный JSON aiverse-oriented-part-preview уже содержит centerM, axes и halfExtentsM в Y-up относительно sourceAnchorM; это пока не runtime asset. При последующем импорте координаты нельзя повторно преобразовывать Z-up → Y-up или дважды прибавлять anchor. Пересекающиеся объёмы в одном batch отклоняются; отдельные исходные стойки/поручни требуют явной политики владельца и полной проверенной сборки, не автоматической сварки. Локальные изолированные проверки движка прошли на GCC и Clang ASan/UBSan, нативный CI 47791874548 поставлен в очередь. До подтверждения native acceptance, полноты IFC и совместимой ревизии движка SDK не меняет runtime или штатный экспорт.

## H15c.3e — единая синтетическая лестничная сборка

Вместо отдельного preview поручней доступен standalone GLB и согласованный отчёт по всем элементам синтетической сборки одного прямого марша:

```sh
python3 tools/bim_stair_assembly_preview.py examples/bim-stair-assembly.json "$BUILD_ROOT/stair-assembly.glb" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim"
python3 tools/bim_stair_assembly_preview.py examples/bim-stair-assembly.json "$BUILD_ROOT/stair-assembly.json" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --report
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_stair_assembly_preview.py
```

Используется доверенное ядро движка stair_assembly.py, implementation 619f8ee686b66d7095636ad93d62fb72ba0f9f2c, и существующие orthogonal_mesh.py/oriented_box_mesh.py. Семь исходных объектов примера сохраняют отдельные ID и трансформации, общий anchor, единицы м и правый базис Y-up. Локальные центры коллайдеров относительно узла GLB; translationM применяется ровно один раз. Проверены выбранные геометрические контакты и соответствие AABB мешей и коллайдеров. Отдельные ресурсы не являются готовым нативным ECS asset или автоматически загружаемым форматом. Не подтверждены все пары пересечений, покрытие ограждениями, безопасность, полнота реального IFC или доступность. Runtime и штатный экспорт не изменены. Предыдущий CI ориентированной физики 47791874548 на 49c726a1 прошёл все девять CTest.

## H15c.4a — синтетическая геометрия шахты

Отдельный preview четырёх стен, этажных проёмов и физических ресурсов на общем движковом ядре lift_shaft.py (implementation c76f6891743baea99b0006dc63caeecd928ac68d):

```sh
python3 tools/bim_lift_shaft_preview.py examples/bim-lift-shaft.json "$BUILD_ROOT/lift-shaft.glb" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim"
python3 tools/bim_lift_shaft_preview.py examples/bim-lift-shaft.json "$BUILD_ROOT/lift-shaft.json" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --report
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_lift_shaft_preview.py
```

Явно синтетический fixture aiverse-lift-shaft-fixture с полной объявленной геометрией четырёх стен и проёмов. Отчёт aiverse-lift-shaft-preview сохраняет отдельные идентификаторы стен, локальные ресурсы коллизий, объём шахты, объёмы проёмов и уровни остановок. Общий sourceAnchorM в исходном Z-up; translationM, центры, оси и floorY в локальном Y-up, метры. Опциональный явный габарит кабины задаёт геометрический диапазон уровня пола; без него cabinTravel=null. Не является рабочим лифтом или подтверждённым допустимым ходом с инженерными зазорами. GLB содержит только боковые стены, без кабины, дверей, крыши, дна и механизма. Не добавляет реальный IFC-импорт шахты, нативную регистрацию, сохранение, доступность или штатный экспорт.

## H15c.4b — оболочка кабины и шахта

```sh
python3 tools/bim_lift_cabin_preview.py examples/bim-lift-cabin.json "$BUILD_ROOT/lift-cabin.glb" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim"
python3 tools/bim_lift_cabin_preview.py examples/bim-lift-cabin.json "$BUILD_ROOT/lift-cabin.json" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --report
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_lift_cabin_preview.py
```

Доверенные ядра движка lift_cabin.py (implementation 0b4e83e7dedab31278a1ead4d7c23bb626388caf), lift_shaft.py и orthogonal_mesh.py. Синтетическая сцена из десяти деталей: четыре стены шахты и шесть панелей кабины в исходном положении. Отдельный JSON сохраняет ID, группы shaft/cabin, movingIds, общий anchor, локальные коллайдеры, диапазон отметок пола Y-up и совмещения проёмов. Перемещение в следующий этаж задаётся геометрическим offsetM, а не физическим управлением. Сами GLB-узлы не анимируются и не являются нативной кинематической сборкой. Отчёт не создаёт створки, направляющие, мостик/порог, контроллер движения, реальные IFC-связи или сертификат доступности. Штатный runtime и экспорт не изменены.

## H15c.4c — раздвижные двери кабины и этажей

```sh
python3 tools/bim_lift_doors_preview.py examples/bim-lift-doors.json "$BUILD_ROOT/lift-open.glb" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --stop-id stop-1 --open-fraction 1
python3 tools/bim_lift_doors_preview.py examples/bim-lift-doors.json "$BUILD_ROOT/lift-open.json" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --stop-id stop-1 --open-fraction 1 --report
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_lift_doors_preview.py
```

Доверенные ядра движка lift_doors.py (implementation dcb802861eadd1ed664c6189fdd42b39e1e61099), lift_cabin.py, lift_shaft.py, orthogonal_mesh.py. Для явно выбранной остановки можно получить статическое положение с коэффициентом раскрытия 0..1. Два GLB закрытого/открытого положения и JSON согласованы с геометрией. 16 деталей примера (четыре стены шахты, шесть панелей кабины, шесть створок); отдельные группы cabin-door/landing-door, slideM в Y-up, per-leaf openFraction, ID остановки и movingIds. Anchor общий для GLB и отчёта одного положения; для произвольных fixtures не предполагается неизменность anchor между положениями. В синтетическом примере отверстие 0.7 м выбрано для явного свободного хода двух створок. Это не нормативный размер или модель больничного лифта, не доступность каталок. Открытие только геометрическое; не реализованы анимационные клипы, моторы, направляющие, реальные карманы, датчики, блокировки движения, мостик/порог, runtime ECS, реальные IFC связи и штатный экспорт.

## H15c.4d — привязка импортированной геометрии к существующему лифту

```sh
python3 tools/bim_lift_motion_preview.py examples/bim-lift-doors.json "$BUILD_ROOT/lift-reference.glb" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim"
python3 tools/bim_lift_motion_preview.py examples/bim-lift-doors.json "$BUILD_ROOT/lift-motion-layout.json" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --layout
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_lift_motion_preview.py
```

Доверенные ядра движка, implementation 04dfd2ff2cc7fe1f087a45f0a84eeb4aae6f19c0. Reference GLB содержит закрытые створки и кабину в исходном положении. Неизменяемый layout aiverse-lift-motion-layout schema 1 содержит позиции 16 узлов, оси и величины хода, маски остановок, высоты НИЗА панели пола (а не чистового пола), габарит и толщину платформы. Координаты в целых мм Y-up, sourceAnchorM в исходных метрах Z-up. До 8 остановок в рамках существующего BuildingLiftController, без скрытого округления. Native BuildingLiftAuthoredLayout инициализирует существующий контроллер и проецирует его состояние в положения узлов, без второго контроллера. В Hospital пока только offline exporter: нет подключения runtime, анимационного клипа, фактического перемещения коллайдеров, IFC-инвентаризации, изменений доступа/экспорта или обновления зависимости. Настоящий контроллер с кинематическим владельцем, обструкцией, ECS, сохранениями и проверенным импортом требуют отдельной интеграции. Не является сертификацией безопасности лифта.

## H15c.4e — неизменяемые физические ресурсы движения

Новый опциональный режим exporter:
```sh
python3 tools/bim_lift_motion_preview.py examples/bim-lift-doors.json "$BUILD_ROOT/lift-collision-layout.json" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --collision-layout
```
Формат aiverse-lift-collision-layout schema 1 содержит прежний immutable motion layout и точные локальные границы боксов каждого узла в целых мм Y-up. Не подаётся в старый static box preview. Engine implementation 770875f595ea2e26d7cc5009713ac43621baad62 предоставляет BuildingLiftAuthoredCollision: опциональная публикация в существующий SpatialWorld с поколенческими ID, фиксированными координатами и инвалидированием навигации. Хост обязан предоставить ID, один существующий контроллер, исключить дублирование generated collision, остановить движение при отказе и явно удалить ресурсы перед восстановлением мира. Используется ограниченное полное staging-копирование, не production hot path. Native host, obstruction, passenger, real IFC inventory и runtime adoption не реализованы в SDK. Старые GLB и layout режимы сохранены. Новые тесты написаны, фактическое выполнение ещё не подтверждено.

## H15c.4f — импортированный лифт в существующем ECS scene owner

AIVERSE implementation 2f0af92f43deb1c39712b918ef2da580f3f862c9, handoff 05666fe58fb28a133e40efe4ee1df3b9dace4a03. Новый SpatialWorld::applyBoxBatch заменяет копирование всего мира на generation-checked публикацию затронутых боксов/ячеек. Существующий BuildingCirculationEcsScene::attachAuthored принимает проверенный immutable collision layout, зарезервированные ID и обязательный authoritative obstruction callback; единственный контроллер принадлежит BuildingCirculationHost. Используется обычный advance(), committed frame доступен после успешной публикации. Режим только для пустого одиночного лифта: посадка, generated doors, старые graph/nav и authenticated/replica пути запрещены до верификации реальной геометрии. Checkpoint пустой кабины допускается с явной detach/reattach. Это opt-in API движка, не автоматическая регистрация BuildingWorldRuntime или Hospital SDK. При отказе остановить публикацию и движение, согласовать состояние; не дублировать generated collision. Предыдущий CI 47803676311 на 770875f5: 13/13 CTest (включая Python fixture) и 19/19 Python. Новый CI 47806365828 на 2f0af92f поставлен в очередь, результат не подтверждён. Runtime SDK, engine dependency и штатный экспорт без изменений; время обновления не измерено.

Подтверждён результат CI 47806365828 на 2f0af92f43deb1c39712b918ef2da580f3f862c9: 15/15 различных CTest (14 нативных тестов и подготовка Python fixture), 19/19 Python unit tests. Проверены sparse SpatialWorld batch и существующий ECS scene с 10000 посторонних коллайдеров, поездкой пустой кабины, callback препятствия, checkpoint и отказом при потере владения. Engine evidence HEAD 45a32a0135cebf7cde88670b16472f8fbae7aa09. Это ещё не Hospital runtime acceptance; SDK код и зависимость не изменены, живые датчики и перевозка пассажиров не реализованы.

## H15c.7 — экспериментальный комплект для native runtime

```sh
python3 tools/bim_lift_motion_preview.py examples/bim-lift-doors.json "$BUILD_ROOT/lift-runtime.zip" --engine-bim-dir "$AIVERSE_ROOT/tools/importers/bim" --runtime-bundle
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_lift_motion_preview.py
```
ZIP содержит reference GLB, immutable collision layout и manifest с SHA-256, размерами и идентификаторами узлов. Один общий anchor, локальный Y-up. Импортёр обязан извлекать node-local меши без запечённой reference translation; native committed pose заменяет исходный translation, а не прибавляется к нему. AIVERSE feature/bim-ifc-h15 implementation e7d4f65e07ae899171f92bbc5117b1f484819214: BuildingWorldRuntime native registration, passenger policies, occupied checkpoint, prepareAuthoredGraphics и verified graph collision readback. SDK пока не загружает комплект в Studio или runtime автоматически, нет готовой GPU/nav/PHYSIS приёмки. engine.lock.json и plugin release не изменены: новая ветка движка не прошла подтверждённый CI. Тест ZIP добавлен, но выполнение не подтверждено. Только синтетика, не медицинское устройство и не сертификат доступности.

## H15c.8 — проверенный intake комплекта

```sh
python3 tools/bim_lift_runtime_bundle.py "$BUILD_ROOT/lift-runtime.zip" --extract-dir "$BUILD_ROOT/lift-runtime-verified"
AIVERSE_BIM_DIR="$AIVERSE_ROOT/tools/importers/bim" python3 tests/bim_lift_motion_preview.py
```
Intake проверяет точный набор из трёх файлов, ограничение размеров, ZIP_STORED, отсутствие сторонних путей и ссылок, SHA-256 и соответствие nodeIds, anchor и исходных трансформаций в GLB и collision layout. Распаковывает только проверенные файлы в новую директорию; контрольные суммы проверяют согласованность, но не подлинность издателя. Engine feature implementation 49e65924b58317603e64068638c5797a2cf011a8 предоставляет loadAuthoredLiftModels/prepareAuthoredGraphicsFromGlb для строгого синтетического reference GLB через общий glTF loader и configureAuthoredNavigation для явно заданных статических опорных поверхностей. Навигация внутри этажа использует существующий nav::Mesh, лифт не создаёт фиктивный вертикальный портал. Автоматический маршрут через лифт, native Studio plugin loader, реальные IFC и GPU-приёмка остаются открытыми. Engine lock и release не изменены. Новые тесты добавлены, результаты ещё не подтверждены.

## H15c.9 — межэтажные поездки и совместная native acceptance

Engine implementation c8de34d8e06a120600c97f899c36d5ebc529f002 adds explicit AuthoredTripPlan (two native paths and a lift action), transient FIFO reservations, automatic empty-car dispatch and destination request after actual boarding, and localized navmesh invalidation based on committed collider bounds. The existing motor still owns walking, doorway crossing, boarding and exit. On authoritative recovery pending reservations are cleared, occupied riders remain in the world checkpoint. This is not a complete autonomous hospital NPC scenario.

To pass a reviewed synthetic Hospital bundle to the actual AIVERSE integration executable (after building the compatible feature revision):

```sh
python3 tools/bim_lift_native_acceptance.py "$BUILD_ROOT/lift-runtime.zip" --native-test "$ENGINE_BUILD/aiverse_building_authored_world_test" --work-dir "$BUILD_ROOT"
```

The script validates the bundle, writes exact verified bytes to a temporary directory, invokes the existing engine test executable and propagates failure. It does not install a plugin, launch Studio, or change engine.lock.json. The test is specialized to the synthetic 16-node two-stop south-facing fixture; no real IFC, GPU or production hospital acceptance claimed. New native results remain unconfirmed.

## H15c.11a–11c — experimental native SDK host adapter

Verified engine evidence: AIVERSE 72ac77765f650ac49a5ceb75524795be06e95161, CI 47824094348: 16 distinct CTests including fixture setup, 19 Python tests, all passed. Native SDK adapter uses that exact separate experimental dependency pin (native/engine.lock.json), not the production Studio engine.lock.json.

native/BimLiftAssets.h checks the synthetic manifest, size and SHA-256, exact node inventory, then calls the engine's strict GLB loader and collision-resource validator. It computes a conservative lift envelope from the authored travel geometry and delegates scene registration and graphics activation to BuildingWorldRuntime. Host supplies static shell, obstruction callback, graph owners and normal engine GPU lease. No independent simulation or geometry renderer. The native smoke host links engine libraries, loads exact exported SDK bundle bytes, rejects modified GLB, registers a vacant lift, advances the actual Simulation for a two-stop trip and unloads the scene. The new SDK CI builds this separate target and executes SDK Python and native checks on the pinned engine checkout.

Local focused smoke (existing disposable external build directory; set AIVERSE_ROOT and BUILD_ROOT first):

```sh
cmake -S native -B "$BUILD_ROOT" -G Ninja -DCMAKE_BUILD_TYPE=Debug -DAIVERSE_ROOT="$AIVERSE_ROOT"
cmake --build "$BUILD_ROOT" --target hospital_lift_host_smoke
python3 native/run_smoke.py --engine "$AIVERSE_ROOT" --binary "$BUILD_ROOT/hospital_lift_host_smoke" --work-dir "$BUILD_ROOT"
```

This is the first native-linked SDK integration, not installed Studio plugin runtime. Existing aiverse-studio-1 ABI is JSON request/reply only; it exposes no Simulation/SpatialWorld or render owner. Production ABI, engine lock, version and release are unchanged. Need native SDK CI evidence before claiming success, then explicit shared Studio host scene registration bridge, actual visual demonstration and Mac/Metal acceptance. All data synthetic; no production hospital or accessibility claims.

## H15c.13 — synthetic native scheduled agent and view-only replay

H15c.11 native SDK host CI 47826936915 passed: 6 Python tests, C++ configure/build and actual vacant-lift trip/unload. H15c.12 engine diagnostics CI 47827422475 also passed the focused native suite. Experimental engine pin remains the validated 72ac77765f650ac49a5ceb75524795be06e95161, production lock unchanged.

Native host smoke now registers two actual landing slabs and regional nav, one small synthetic equipment marker (0.2 × 0.3 × 0.2 m, not a medical body model), persistent ECS route scheduler and bounded swept SpatialWorld motor. It first moves the empty cabin upstairs, then schedules a real lower-to-upper actor trip: approach, call from another floor, board, ride, exit, reach goal, retire the actor and unload. Only actual fixed-tick transforms and authored poses are sampled. Optional recording output (paths must be new):

```sh
python3 native/run_smoke.py --engine "$AIVERSE_ROOT" --binary "$BUILD_ROOT/hospital_lift_host_smoke" --work-dir "$BUILD_ROOT" --trace-output "$BUILD_ROOT/lift-trace.json" --replay-output "$BUILD_ROOT/lift-trip.glb"
```

native/lift_replay.py appends standard glTF STEP translation channels at 20 Hz from the committed native samples, reuses reference cabin-floor geometry for two illustrative slab instances and the equipment marker, and verifies all encoded keyframes against the trace. The GLB is marked viewOnlyNativeReplay and is not an authoritative runtime asset or a full Studio project. CI exports the JSON and GLB as an artifact only after the actual run and binary replay comparison succeed. Implementation through acabadf1a531d4092e04371f4128cfcc830fd7aa; new CI result not yet confirmed. No new production plugin ABI, actual live Studio host registration, visual screenshot, Metal acceptance, real IFC or hospital-grade clearance claims.

## H15c.14b — cross-repository replay acceptance

Hospital native demo run [47829280776](https://github.com/chromealex/AIVERSE-SDK-Hospital/actions/runs/47829280776) passed all steps, including native scheduled NPC trip and replay verification; published artifact 16064661789 contains the GLB and trace. The independent workflow native-bim-replay-acceptance.yml (943899e0a6d516e9a9795bfda05ffcb8d2bca9e8) requires that successful source run and exact SDK SHA acabadf1a531d4092e04371f4128cfcc830fd7aa, downloads its existing artifact, checks out engine 3fceb0da0e1c9671b4b66c6ab8ad949ac621e3b6, builds the native replay checker with existing CPU capture enabled, checks committed frames and publishes three CPU PNGs plus input checksums/provenance if successful. Parallel job runs existing Studio TypeScript, graph tests and Vite build on the same engine SHA. No production pin changes. Workflow source run/artifact is a fixed acceptance specimen, subject to GitHub retention; select a newly reviewed successful run for subsequent acceptance. No new visual/Metal PASS or interactive Studio scene registration is claimed. Engine focused CI 47830418259 is independently queued at inspection; no engine push in this stage.

### Studio 5.0 compatibility branch

The 0.2.1 plugin and the separate native host now pin AIVERSE
`78c8b660945627e04f0d2ea17ec678a91e88b6ba`. Link
`engine/roads/RoadNetworkData.cpp` with the road geometry and types.
The native host remains experimental. The previous CI run above covers
only its original pin.

The local arm64 plugin built against the public pin and the integrated
5.0 candidate. Both ran the synthetic ward acceptance with the updated
Medical module. The 89-command traces matched, including replay,
rollback and restart. The independent lift smoke used BIM kernels from
the pin with the integrated Mac engine libraries and passed the
scheduled trip. No new hosted CI or production deployment is claimed.
