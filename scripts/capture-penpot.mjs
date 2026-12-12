// Penpot stills (workspace, View mode, dashboard) for the catalog and the website, light or dark.
//   PENPOT_ADMIN_PASSWORD=... node scripts/capture-penpot.mjs <url> <light|dark> <outdir>
// Precondition: a project "Greenleaf Mobile" holding upstream's built-in "UI mockup example" (template
// plants-app, cloned with clone-template) renamed "Plant shop app". Sign-in through Penpot's own RPC.
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const [url, theme, out] = process.argv.slice(2);
async function login(ctx, url) {
  const r = await ctx.request.post(url + '/api/main/methods/login-with-password', { data: { email: process.env.PENPOT_ADMIN_EMAIL || 'admin@example.com', password: process.env.PENPOT_ADMIN_PASSWORD }, headers: { Accept: 'application/json' } });
  if (r.status() !== 200) throw new Error('login ' + r.status());
}
async function rpc(ctx, url, m, data) {
  const r = await ctx.request.post(url + '/api/main/methods/' + m, { data, headers: { Accept: 'application/json' } });
  if (!r.ok()) throw new Error(m + ' ' + r.status());
  const t = await r.text(); return t ? JSON.parse(t) : null;
}
const b = await chromium.launch({ args: ['--hide-scrollbars'] });
const ctx = await b.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, colorScheme: theme });
const p = await ctx.newPage();
await login(ctx, url);
await rpc(ctx, url, 'update-profile', { fullname: 'Maya Lind', theme });
const d = {};
d.team = (await rpc(ctx, url, 'get-teams')).find((t) => t.isDefault).id;
const proj = (await rpc(ctx, url, 'get-projects', { 'team-id': d.team })).find((x) => x.name === 'Greenleaf Mobile');
d.file = (await rpc(ctx, url, 'get-project-files', { 'project-id': proj.id })).find((f) => f.name === 'Plant shop app').id;
const data = (await rpc(ctx, url, 'get-file', { id: d.file })).data;
d.page = Object.entries(data.pagesIndex).find(([, pg]) => pg.name === 'Design')[0];
await rpc(ctx, url, 'update-profile-props', { props: { 'onboarding-viewed': true, 'onboarding-questions-answered': true, 'release-notes-viewed': '2.20', 'v2-info-shown': true, 'workspace-visited': true, renderer: process.env.RENDERER || 'wasm' } });
const ws = `${url}/?screen=workspace&team-id=${d.team}&file-id=${d.file}&page-id=${d.page}`;
// 1. workspace, all screens
await p.goto(ws, { waitUntil: 'load' });
await p.waitForSelector('text=Design', { timeout: 60000 }); await p.waitForTimeout(6000);
await p.mouse.click(1500, 400); await p.waitForTimeout(500); await p.mouse.click(290, 36); await p.waitForTimeout(800);
await p.getByText('View', { exact: true }).first().hover(); await p.waitForTimeout(800);
const hg = p.getByText('Hide guides', { exact: true }); if (await hg.count()) await hg.first().click(); else await p.keyboard.press('Escape');
await p.waitForTimeout(1500);
await p.keyboard.press('Shift+1'); await p.waitForTimeout(4000);
await p.mouse.move(1900, 1060);
await p.screenshot({ path: `${out}/workspace${theme === 'dark' ? '-dark' : ''}.png` });
// 2. view mode, the Detail screen
await p.goto(`${url}/?screen=viewer&team-id=${d.team}&file-id=${d.file}&page-id=${d.page}&section=interactions&index=0`, { waitUntil: 'load' });
await p.waitForTimeout(6000);
for (let k = 0; k < 20; k++) { const t = await p.locator('body').innerText(); if (/Detail/.test(t.split('\n').slice(0, 6).join(' '))) break; await p.keyboard.press('ArrowRight'); await p.waitForTimeout(700); }
await p.waitForTimeout(2500); await p.mouse.move(1900, 1060);
await p.screenshot({ path: `${out}/viewer${theme === 'dark' ? '-dark' : ''}.png` });
// 3. dashboard
await p.goto(`${url}/?screen=dashboard-recent&team-id=${d.team}`, { waitUntil: 'load' });
await p.waitForTimeout(7000); await p.mouse.move(1900, 1060);
await p.screenshot({ path: `${out}/dashboard-app${theme === 'dark' ? '-dark' : ''}.png` });
await b.close();
