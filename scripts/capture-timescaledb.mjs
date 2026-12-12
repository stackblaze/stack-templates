// Screenshots of the TimescaleDB template (pgweb console on the TimescaleDB database).
//   TSDB_URL=https://<app> CONSOLE_USER=admin CONSOLE_PASSWORD=... node capture-timescaledb.mjs <outdir>
// capture-lib cannot send HTTP basic auth (pgweb's sign-in), hence this script. It seeds a fictional
// "metrics" hypertable (a week of per-minute readings from 3 sensors, 1-day chunks) through pgweb's own
// query API, then captures the time_bucket query, the chunk list and the Rows view at 1920x1080 @2x.
// pgweb has no dark mode: the same light capture serves both themes.
import { chromium } from 'playwright'
import fs from 'node:fs'

const outdir = process.argv[2] || '.'
const base = process.env.TSDB_URL
const user = process.env.CONSOLE_USER || 'admin'
const pass = process.env.CONSOLE_PASSWORD
if (!base || !pass) throw new Error('set TSDB_URL and CONSOLE_PASSWORD')
const AUTH = 'Basic ' + Buffer.from(`${user}:${pass}`).toString('base64')
const sql = async (query) => {
  const r = await fetch(`${base}/api/query`, { method: 'POST', headers: { Authorization: AUTH }, body: new URLSearchParams({ query }) })
  const j = await r.json()
  if (j.error) throw new Error(j.error)
  return j
}

const count = await sql("SELECT count(*) FROM pg_tables WHERE tablename = 'metrics'")
if (count.rows[0][0] === 0) {
  await sql("CREATE TABLE metrics (time timestamptz NOT NULL, sensor text, temperature float); SELECT create_hypertable('metrics', by_range('time', INTERVAL '1 day'))")
  await sql("INSERT INTO metrics SELECT t, 'sensor-' || s, round((18 + 6 * sin(extract(epoch FROM t) / 7200) + s)::numeric, 2) FROM generate_series(now() - interval '7 days', now(), interval '1 minute') t, generate_series(1, 3) s")
}

fs.mkdirSync(outdir, { recursive: true })
const b = await chromium.launch()
const ctx = await b.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, httpCredentials: { username: user, password: pass } })
const p = await ctx.newPage()
const go = async () => {
  await p.goto(base, { waitUntil: 'networkidle' })
  await p.evaluate(() => { window.editor.setOptions({ enableLiveAutocompletion: false }); window.editor.setValue('') })
}
const query = async (text, name) => {
  await go()
  await p.evaluate((t) => window.editor.setValue(t, 1), text)
  await p.click('#run')
  await p.waitForSelector('#results_body tr')
  await p.waitForTimeout(500)
  await p.mouse.move(1900, 1070)
  await p.screenshot({ path: `${outdir}/screenshot-${name}.png` })
}
await query("SELECT time_bucket('1 hour', time) AS hour, sensor,\n       round(avg(temperature)::numeric, 2) AS avg_temp,\n       min(temperature) AS min_temp, max(temperature) AS max_temp\nFROM metrics\nWHERE time > now() - interval '1 day'\nGROUP BY hour, sensor\nORDER BY hour DESC, sensor\nLIMIT 24;", 'time-bucket')
await query("SELECT hypertable_name, chunk_name, range_start, range_end, is_compressed\nFROM timescaledb_information.chunks\nWHERE hypertable_name = 'metrics'\nORDER BY range_start;", 'chunks')
await go()
await p.click('li.schema-table[data-name="metrics"]')
await p.click('#table_content')
await p.waitForSelector('#results_body tr')
await p.waitForTimeout(800)
await p.mouse.move(1900, 1070)
await p.screenshot({ path: `${outdir}/screenshot-rows.png` })
await b.close()
