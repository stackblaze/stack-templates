// Capture Temporal Web UI screenshots (1920x1080 @2x) in the UI's own light and dark theme.
// usage: node capture-temporal.mjs <vars.json> <base url> <outdir> [light|dark ...]
// The template puts HTTP basic auth in front of the UI, so capture-lib (form logins only)
// can't drive it: this signs in with Playwright httpCredentials from UI_BASIC_AUTH_USER /
// UI_BASIC_AUTH_PASSWORD in `stackblaze variables list --reveal -o json`. Never prints secrets.
// Seed first with a worker in the same project (order-fulfilment demo: order-10230..10239,
// schedule nightly-invoice-sync); see prompts/runs/2026-12-11-temporal.md.
import { chromium } from 'playwright'
import fs from 'node:fs'

const [varsPath, base, out, ...themes] = process.argv.slice(2)
const v = Object.fromEntries(JSON.parse(fs.readFileSync(varsPath, 'utf8')).vars.map((x) => [x.name, x.value]))
fs.mkdirSync(out, { recursive: true })

const b = await chromium.launch()
for (const theme of themes.length ? themes : ['light', 'dark']) {
  const ctx = await b.newContext({
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 2,
    colorScheme: theme,
    httpCredentials: { username: v.UI_BASIC_AUTH_USER, password: v.UI_BASIC_AUTH_PASSWORD },
  })
  // The UI's own theme switch (persistStore 'dark mode': true | false | 'system').
  await ctx.addInitScript((dark) => localStorage.setItem('dark mode', JSON.stringify(dark)), theme === 'dark')
  const page = await ctx.newPage()
  const shot = async (name, path, ready) => {
    await page.goto(base + path, { waitUntil: 'domcontentloaded' })
    try {
      await page.locator(ready).first().waitFor({ timeout: 30000 })
    } catch {
      console.log('NOT READY', name)
      await page.screenshot({ path: `${out}/fail-${name}-${theme}.png` })
      return
    }
    await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {})
    await page.waitForTimeout(2500)
    await page.mouse.move(1910, 1070)
    await page.screenshot({ path: `${out}/${name}${theme === 'dark' ? '-dark' : ''}.png` })
    console.log('shot', name, theme)
  }
  // The list hides the check script's GreetingWorkflow runs.
  await shot('workflows', '/namespaces/default/workflows?query=' + encodeURIComponent('WorkflowType != "GreetingWorkflow"'), 'text=order-10236')
  await shot('workflow', '/namespaces/default/workflows/order-10230', 'text=reserve_inventory')
  await shot('workflow-failed', '/namespaces/default/workflows/order-10233', 'text=card declined by issuer')
  await ctx.close()
}
await b.close()
