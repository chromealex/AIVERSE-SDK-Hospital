# H15c.2j — native acceptance boundary

Hospital base b0f9f4984effbc3b520a1637d994cce8aba89de7; engine implementation c1102073776bce253eb01d002cda5c00f1c3c052; engine handoff 49bf4c5d6e51d0d3bb30793e5564ea1061714ad9. Actual Simulation/World/Scene fixture authored; single-authority admission, duplicate callback refusal and late network sink invalidation added. Three isolated regressions rebuilt and executed on GCC and Clang ASan/UBSan, 18/18 groups PASS. Native Simulation/Registry/Scene/ECS fixture NOT RUN locally due to checkout DNS failure. Focused branch workflow added; no native green run confirmed. See engine handoff for exact verified blobs and test commands.

Hospital documentation only; no SDK tests run, no engine dependency or runtime change. Do not adopt unverified native API or incomplete IFC slab inventory. Static geometry restoration is distinct from dynamic Box3D snapshots; no clinical, structural or release claim.
