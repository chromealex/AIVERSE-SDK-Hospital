import test from 'node:test'
import assert from 'node:assert/strict'
import {parseVoice, low} from '../panel/stock.js'
const skus = [{sku: 'GLV-M', name: 'Gloves M'}, {sku: 'MASK', name: 'Masks'}]
test('voice phrases become a stock_use intent only for known items', () => {
  assert.deepEqual(parseVoice('списать 2 GLV-M', skus), {intent: 'stock_use', sku: 'GLV-M', qty: 2})
  assert.deepEqual(parseVoice('  Use 10   gloves m ', skus), {intent: 'stock_use', sku: 'GLV-M', qty: 10})
  assert.equal(parseVoice('списать два GLV-M', skus), null)
  assert.equal(parseVoice('use 2 syringes', skus), null)
  assert.equal(parseVoice('', skus), null)
})
test('low stock', () => { assert.equal(low({qty: 3, min: 4}), true); assert.equal(low({qty: 4, min: 4}), false) })
