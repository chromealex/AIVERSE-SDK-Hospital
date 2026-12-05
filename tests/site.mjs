import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { buildings, floorLevels, buildingOf, renameBuilding } from '../panel/plan.js'
import {
  footprint, placeBuilding, moveBuilding, rotateBuilding, duplicateBuilding, removeBuildingAll, addHelipad,
  addParking, addRoad, removeRoad, bendRoad, addGate, addDropoff, setConnection, passages, updateSiteItem,
  removeSiteItem, toSite, roadLine, siteBounds, setRoofLoad, unplaceBuilding, setProfile,
  dropSiteItem,
} from '../panel/site.js'

const campus = () => JSON.parse(readFileSync(new URL('../examples/campus.json', import.meta.url)))

test('quarter turns map local corners onto the site', () => {
  assert.deepEqual(toSite({ x: 5000, y: 0, angle: 1 }, 2650, 2400), [2600, 2650])
  assert.deepEqual(toSite({ x: 0, y: 0, angle: 2 }, 100, 50), [-100, -50])
  const plan = campus()
  assert.deepEqual(footprint(plan, 'B2'), { x: 2600, y: 0, w: 2400, d: 2650, top: 3 })
  assert.deepEqual(footprint(plan, 'main'), { x: 0, y: 0, w: 790, d: 790, top: 2 })
})

test('place, move and rotate keep the footprint centre and never overlap on placement', () => {
  let plan = campus()
  const before = footprint(plan, 'B2')
  plan = rotateBuilding(plan, 'B2')
  const after = footprint(plan, 'B2')
  assert.equal(before.x + before.w / 2, after.x + after.w / 2)
  assert.equal(before.y + before.d / 2, after.y + after.d / 2)
  assert.equal(after.w, before.d)
  plan = moveBuilding(plan, 'B2', 100, -100)
  assert.equal(footprint(plan, 'B2').x, after.x + 100)
  assert.equal(moveBuilding(plan, 'B2', 600000, 0), null)
  const loose = unplaceBuilding(plan, 'B2')
  assert.equal(footprint(loose, 'B2'), null)
  const placed = placeBuilding(loose, 'B2')
  const f = footprint(placed, 'B2'), m = footprint(placed, 'main')
  assert.ok(f.x >= m.x + m.w + 1000)
  assert.equal(placeBuilding(placed, 'B2'), null)
})

test('duplicate copies floors, rooms and placement with fresh IDs and no passages', () => {
  const plan = campus()
  const { plan: next, id } = duplicateBuilding(plan, 'B2')
  assert.equal(id, 'B3')
  assert.equal(buildings(next).length, 3)
  const copy = next.items.filter((o) => buildingOf(o) === 'B3')
  const source = plan.items.filter((o) => buildingOf(o) === 'B2')
  assert.equal(copy.length, source.length)
  assert.deepEqual(floorLevels(next, 'B3'), floorLevels(plan, 'B2'))
  const codes = next.items.map((o) => o.code)
  assert.equal(new Set(codes).size, codes.length)
  assert.ok(copy.every((o) => !o.passageId))
  assert.ok(copy.some((o) => o.connector === 'lift' && o.connectorId === 'LB'))
  const f3 = footprint(next, 'B3')
  for (const b of ['main', 'B2']) {
    const f = footprint(next, b)
    assert.ok(!(f3.x < f.x + f.w && f.x < f3.x + f3.w && f3.y < f.y + f.d && f.y < f3.y + f3.d))
  }
  assert.equal(next.buildings.find((b) => b.id === 'B3').roofLoadT, 8)
  const renamed = renameBuilding(next, 'B3', 'Лабораторный корпус')
  assert.equal(buildings(renamed).find((b) => b.id === 'B3').name, 'Лабораторный корпус')
  assert.ok(renamed.buildings.find((b) => b.id === 'B3').site, 'rename keeps placement')
})

test('delete with contents removes the building, its roof helipad and its connections', () => {
  const plan = campus()
  const next = removeBuildingAll(plan, 'B2')
  assert.ok(!next.items.some((o) => buildingOf(o) === 'B2'))
  assert.ok(!next.items.some((o) => o.passageId === 'PATH' || o.passageId === 'SKY'))
  assert.deepEqual(next.site.connections, [])
  assert.deepEqual(next.site.helipads.map((h) => h.id), ['HP-G'])
  assert.ok(!next.levels.some((l) => l.building === 'B2'))
  assert.equal(removeBuildingAll(plan, 'main'), null)
})

test('typed connections only for named passages between two buildings', () => {
  const plan = campus()
  assert.deepEqual(passages(plan).map((p) => [p.id, p.connection.kind]), [['PATH', 'path'], ['SKY', 'skybridge']])
  assert.equal(setConnection(plan, 'SKY', 'tunnel').site.connections.find((c) => c.id === 'SKY').kind, 'tunnel')
  assert.equal(setConnection(plan, 'NONE', 'path'), null)
  assert.equal(setConnection(plan, 'SKY', 'teleport'), null)
})

test('helipads, parking, roads, gates and drop-offs edit immutably', () => {
  let plan = campus()
  const roof = addHelipad(plan, 'roof', 'B2')
  const pad = roof.plan.site.helipads.find((h) => h.id === roof.id)
  assert.equal(pad.room, 'LB3', 'lift landing on the top level')
  assert.equal(plan.site.helipads.length, 2, 'source plan unchanged')
  const ground = addHelipad(plan, 'ground')
  assert.equal(ground.plan.site.helipads.at(-1).room, 'C1')
  const lot = addParking(plan, 'visitor')
  assert.equal(lot.plan.site.parking.at(-1).kind, 'visitor')
  plan = updateSiteItem(lot.plan, 'parking', lot.id, { spaces: 20 })
  assert.equal(plan.site.parking.at(-1).spaces, 20)
  assert.equal(removeSiteItem(plan, 'parking', lot.id).site.parking.length, 2)
  const road = addRoad(plan, { x: -10, z: 40 }, { x: 20, z: 40 }, 'one_way_1')
  assert.equal(road.plan.site.roads.network.nodes.length, 4, 'joined the existing node within 3 m')
  const gate = addGate(road.plan, 4)
  assert.equal(gate.plan.site.gates.length, 2)
  assert.equal(addGate(gate.plan, 4), null)
  const drop = addDropoff(gate.plan, road.id, 'C1', 'visitor')
  assert.equal(drop.plan.site.dropoffs.at(-1).kind, 'visitor')
  const bent = bendRoad(drop.plan, road.id, 4)
  const edge = bent.site.roads.network.edges.find((e) => e.id === road.id)
  assert.equal(edge.c1.length, 3)
  assert.equal(roadLine(bent.site.roads.network, edge).length, 17)
  const straight = bendRoad(bent, road.id, 0).site.roads.network.edges.find((e) => e.id === road.id)
  assert.ok(!('c1' in straight))
  const removed = removeRoad(drop.plan, road.id)
  assert.equal(removed.site.roads.network.nodes.length, 3)
  assert.equal(removed.site.gates.length, 1)
  assert.equal(removed.site.dropoffs.length, 1)
  assert.ok(siteBounds(removed).w > 0)
  assert.equal(setRoofLoad(plan, 'B2', 12).buildings.find((b) => b.id === 'B2').roofLoadT, 12)
  assert.equal(setRoofLoad(plan, 'B2', -1), null)
  assert.equal(setProfile(plan, ['helipad', 'safetyMarginCm'], 500).site.profiles.helipad.safetyMarginCm, 500)
})

test('dropping a dragged site element snaps to 50 cm; roof pads move in the building frame', () => {
  const plan = campus()
  assert.equal(dropSiteItem(plan, 'B2', 10, 20), null, 'below the snap step')
  const moved = dropSiteItem(plan, 'B2', 260, -140)
  assert.deepEqual(moved.buildings.find((b) => b.id === 'B2').site, { x: 5250, y: -150, angle: 1 })
  const lot = dropSiteItem(plan, 'P-STAFF', 1000, 0).site.parking.find((p) => p.id === 'P-STAFF')
  assert.equal(lot.x, -2500)
  // B2 is turned once: a site move east is a local move along -y.
  const roof = dropSiteItem(plan, 'HP-R', 300, 0).site.helipads.find((h) => h.id === 'HP-R')
  assert.deepEqual([roof.x, roof.y], [1200, 900])
  const [ex, ey] = toSite(plan.buildings.find((b) => b.id === 'B2').site, roof.x, roof.y)
  const [sx, sy] = toSite(plan.buildings.find((b) => b.id === 'B2').site, 1200, 1200)
  assert.deepEqual([ex - sx, ey - sy], [300, 0])
  assert.equal(dropSiteItem(plan, 'NOPE', 500, 0), null)
})
