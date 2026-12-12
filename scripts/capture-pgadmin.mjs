// Screenshots of the pgAdmin template (Query Tool, object explorer + live dashboard, ERD), light or dark.
//   node scripts/capture-pgadmin.mjs <vars.json> <app url> <outdir> <light|dark> [scale]
// <vars.json> = `stackblaze variables list --reveal -o json` of the pgadmin app (read here only).
// Precondition: a server named "Lumen Coffee (shop)" is registered with a saved password, pointing at a
// PostgreSQL database `shop` seeded with scripts/seed-pgadmin-demo.sql (fictional coffee shop data); a light
// query load on it makes the dashboard graphs move (DASH_WAIT ms, default 45 s). pgAdmin's default "system"
// theme follows the browser color scheme.
import { createRequire } from 'node:module'
const { chromium } = createRequire(import.meta.url)('playwright')
import fs from 'node:fs'
const [varsPath, baseArg, out, theme = 'light', scale = '2'] = process.argv.slice(2)
const base = baseArg.replace(/\/$/, '')
const v = Object.fromEntries(JSON.parse(fs.readFileSync(varsPath, 'utf8')).vars.map((x) => [x.name, x.value]))
fs.mkdirSync(out, { recursive: true })
const sfx = theme === 'dark' ? '-dark' : ''
const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: Number(scale), colorScheme: theme })
const p = await ctx.newPage()
let n = 0
const shot = async (name) => { await p.screenshot({ path: `${out}/${name}${sfx}.png` }); console.log('shot', name) }
const dbg = async (name) => { if (process.env.DBG) await p.screenshot({ path: `${out}/dbg-${String(++n).padStart(2, '0')}-${name}${sfx}.png` }) }
await p.goto(base + '/login', { waitUntil: 'load' })
await p.waitForSelector('input[name=email]')
await p.fill('input[name=email]', v.PGADMIN_DEFAULT_EMAIL)
await p.fill('input[name=password]', v.PGADMIN_DEFAULT_PASSWORD)
await p.keyboard.press('Enter')
await p.waitForURL(/browser/)
await p.waitForTimeout(5000)
await dbg('home')
// start from upstream's default layout (pgAdmin restores the last session's tabs)
await p.getByRole('button', { name: 'File', exact: true }).first().click()
await p.waitForTimeout(400)
await p.locator('[role=menuitem]').filter({ hasText: /^Reset Layout/ }).first().click()
await p.waitForTimeout(800)
await p.locator('button').filter({ hasText: /^(Yes|OK)$/ }).first().click({ timeout: 3000 }).catch(() => {})
await p.waitForLoadState('load'); await p.waitForTimeout(5000)
await dbg('reset')
// close Query Tool / ERD tabs restored from earlier sessions
for (let i = 0; i < 12; i++) {
  const t = p.locator('.dock-tab').filter({ hasText: /@Lumen|ERD|Untitled/ }).first()
  if (!(await t.count())) break
  await t.hover(); await t.locator('.dock-tab-close-btn, [aria-label*=Close], svg').last().click().catch(() => {})
  await p.waitForTimeout(600)
  await p.locator('button').filter({ hasText: /^(Don.t save|Yes|OK|Close)$/ }).first().click({ timeout: 1500 }).catch(() => {})
  await p.waitForTimeout(400)
}
await dbg('closed')
const node = (t) => p.locator('[role=treeitem], .file-entry').filter({ hasText: new RegExp('^\\s*' + t.replace(/[()]/g, '\\$&') + '\\s*(\\(\\d+\\))?\\s*$') }).first()
const expand = async (t, child) => {
  const l = node(t); await l.waitFor({ timeout: 30000 }); await l.click(); await p.waitForTimeout(400)
  for (let i = 0; i < 3; i++) {
    if (child && await node(child).isVisible()) break
    if ((await l.getAttribute('aria-expanded')) !== 'true') await p.keyboard.press('ArrowRight')
    await p.waitForTimeout(1500)
    if (!child) break
  }
  await dbg('x-' + t.replace(/\W/g, ''))
}
await expand('Servers', 'Lumen Coffee (shop)')
await node('Lumen Coffee (shop)').dblclick(); await node('Databases').waitFor({ timeout: 30000 }); await p.waitForTimeout(1000); await dbg('after-connect'); console.log(await p.locator('.MuiDialog-root, [role=dialog], .notistack-Snackbar, [role=alert]').allInnerTexts())
for (const [t, c] of [['Databases', 'shop'], ['shop', 'Schemas'], ['Schemas', 'public'], ['public', 'Tables'], ['Tables', 'orders']]) await expand(t, c)
// 1. Dashboard of the shop database (live activity from the load script)
await node('shop').click()
await p.locator('[role=tab]', { hasText: /^Dashboard$/ }).first().click().catch(() => {})
await p.waitForTimeout(Number(process.env.DASH_WAIT || 45000))
await shot('dashboard')
// 2. Query Tool
const menu = async (top, item) => {
  await p.getByRole('button', { name: top, exact: true }).first().click()
  await p.waitForTimeout(500)
  await p.locator('[role=menuitem]').filter({ hasText: new RegExp('^' + item) }).first().click()
}
await node('shop').click(); await p.waitForTimeout(500)
await menu('Tools', 'Query Tool')
await p.waitForTimeout(4000); await dbg('qt-open')
const frameWith = async (re) => { for (let i = 0; i < 60; i++) { const f = p.frames().find((x) => re.test(x.url())); if (f) return f; await p.waitForTimeout(500) } throw new Error('no frame ' + re) }
const qt = await frameWith(/sqleditor\/panel/)
console.log('qt frame', qt.url().replace(/\?.*/, ''))
const ed = qt.locator('.cm-content').first()
await ed.waitFor({ timeout: 30000 })
await p.waitForTimeout(1500)
await ed.click()
await p.keyboard.insertText(`-- Top customers by revenue
SELECT c.name, c.city,
       count(DISTINCT o.id) AS orders,
       sum(i.quantity) AS bags,
       round(sum(i.quantity * p.price_cents) / 100.0, 2) AS revenue_usd
FROM customers c
JOIN orders o ON o.customer_id = c.id
JOIN order_items i ON i.order_id = o.id
JOIN products p ON p.id = i.product_id
GROUP BY c.name, c.city
ORDER BY revenue_usd DESC;`)
await p.keyboard.press('Escape')
await p.keyboard.press('F5')
await p.waitForTimeout(4000)
await p.mouse.move(1400, 900)
await dbg('query')
await shot('query')
// 3. ERD of the shop database
await p.locator('.dock-tab, [role=tab]').filter({ hasText: /Object Explorer|Default Workspace/ }).first().click().catch(() => {})
await p.locator('[data-label="Default Workspace"], [aria-label="Default Workspace"]').first().click().catch(() => {})
await p.waitForTimeout(800)
await dbg('back')
await node('shop').click({ button: 'right' }); await p.waitForTimeout(700)
console.log('ctx menu:', (await p.locator('[role=menuitem]').allInnerTexts()).join(' | ').replace(/\n/g, ' '))
await p.locator('[role=menuitem]').filter({ hasText: /ERD For Database/ }).first().click()
await p.mouse.move(1400, 1000)
await p.waitForTimeout(8000)
const erd = await frameWith(/erd\/panel/)
for (const t of [/Auto align/i]) {
  const b = erd.locator(`button[aria-label], button[title]`).filter({ has: erd.locator('*') }).and(erd.locator(`[aria-label*="${t.source.replace(/\\/g, '')}" i], [title*="${t.source.replace(/\\/g, '')}" i]`)).first()
  if (await b.count()) { await b.click(); await p.waitForTimeout(1500) } else console.log('no button', t)
}
await p.mouse.move(1400, 1000)
await p.waitForTimeout(1500)
await dbg('erd')
await shot('erd')
await browser.close()
