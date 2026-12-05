// H07 helpers (pure). Voice: the device's own dictation fills a text field (ordinary text editing); this parser turns
// "списать 2 GLV-M" / "use 2 GLV-M" into a stock_use intent that still needs an explicit confirmation.
export function parseVoice(text, skus) {
  const t = String(text || '').trim().replace(/\s+/g, ' ')
  const m = t.match(/^(?:списать|спиши|use|write off)\s+(\d{1,4})\s+(.+)$/i)
  if (!m) return null
  const want = m[2].trim().toLowerCase()
  const sku = skus.find(s => s.sku.toLowerCase() === want || s.name.toLowerCase() === want)
  return sku ? {intent: 'stock_use', sku: sku.sku, qty: Number(m[1])} : null
}
export function low(item) { return item.qty < item.min }
