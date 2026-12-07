# H15c.2c — independent slab through-opening preview

Hospital base e23e8afb048c0e76a5b471862a278e6243abc8ef; engine feature aa592c27071da49c43ba062b6d684ad1d85645f3. Revalidates optional neutral slabOpenings against known storey IDs, identity uniqueness, finite rectangular bounds, full depth, consistent slab groups and overlap rejection. Preview-only dimensions; no persistence, route, slab subtraction, native export or trolley gate changes. Engine lock unchanged.

Actual isolated Linux: node --test tests/bim_slab_openings.mjs, 3/3 PASS on exact new helper/test blobs 9357aea96218f72a5b191e3e0fe90e21bdf9052e and 8359ddf2e4d9575b932dce350119ea3f6ab5f53c. Temporary package type=module. Engine focused 3/3 PASS. Full campus integration, JSX build/render, actual IFC parser, Blender and Mac acceptance NOT RUN. No safety or release claim. Next: complete slab topology, explicit stair/void association and mesh assembly before enabling export.
