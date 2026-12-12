#!/usr/bin/env node
// Seeds a demo workspace on a live AFFiNE deploy and captures the catalog
// stills in light and dark at 2x: a doc page, AFFiNE's own starter doc as a
// kanban database and the same doc on the edgeless (whiteboard) canvas.
//
//   AFFINE_EMAIL=admin@example.com AFFINE_PASSWORD=... \
//     node seed-affine-and-capture.mjs <app url> <outdir> [--no-seed]
//
// The workspace is created through the web app, so it carries AFFiNE's
// starter docs ("Getting Started" with its kanban and canvas); the launch
// plan doc is typed in with markdown shortcuts. Names are invented.
import { chromium } from 'playwright';
import fs from 'node:fs';

const [base0, out, flag] = process.argv.slice(2);
const base = base0.replace(/\/$/, '');
const email = process.env.AFFINE_EMAIL;
const password = process.env.AFFINE_PASSWORD;
if (!base || !out || !email || !password) {
  console.error('usage: AFFINE_EMAIL=… AFFINE_PASSWORD=… node seed-affine-and-capture.mjs <url> <outdir> [--no-seed]');
  process.exit(2);
}
fs.mkdirSync(out, { recursive: true });
const WORKSPACE = 'Northwind Studio';
const DOC = 'Spring collection launch';

async function signIn(p) {
  await p.goto(base + '/sign-in', { waitUntil: 'load' });
  const mail = p.locator('input[name=email], input[type=email]').first();
  await mail.waitFor({ timeout: 60000 });
  await mail.fill(email);
  await p.getByRole('button', { name: /continue with email/i }).click();
  const pw = p.locator('input[type=password]').first();
  await pw.waitFor({ timeout: 30000 });
  await pw.fill(password);
  await pw.press('Enter');
  await p.waitForURL(/\/workspace\//, { timeout: 60000 });
  await p.waitForTimeout(4000);
}

async function seed(p) {
  await p.locator('[data-testid="current-workspace-card"]').waitFor({ timeout: 60000 });
  await p.click('[data-testid="current-workspace-card"]');
  await p.getByText('Create workspace').click();
  const dlg = p.locator('[role=dialog]');
  await dlg.locator('input').first().fill(WORKSPACE);
  await dlg.getByRole('button', { name: 'Create' }).click();
  await p.waitForTimeout(12000);
  await p.click('[data-testid="sidebar-new-page-button"]');
  await p.waitForTimeout(3000);
  const title = p.locator('doc-title .inline-editor, [data-block-is-title="true"]').first();
  await title.waitFor();
  await title.click();
  const t = (s) => p.keyboard.type(s, { delay: 8 });
  const enter = () => p.keyboard.press('Enter');
  await t(DOC); await enter();
  await t('Launch of the Northwind Studio spring collection: twelve new pieces, a lookbook and a pop-up weekend in Lisbon. This page tracks scope, owners and dates.'); await enter();
  await t('## Goals'); await enter();
  await t('- 1,500 pre-orders before the pop-up opens'); await enter();
  await t('Press coverage in two design magazines'); await enter();
  await t('Lookbook live on the site by 14 March'); await enter(); await enter();
  await t('## Checklist'); await enter();
  await t('[] Final samples approved by the studio'); await enter();
  await t('Photo shoot booked for the lookbook'); await enter();
  await t('Pop-up venue contract signed'); await enter();
  await t('Newsletter announcement drafted'); await enter(); await enter();
  await t('## Timeline'); await enter();
  await t('> Samples lock on 20 February. Anything after that moves to the summer drop.'); await enter(); await enter();
  await p.waitForTimeout(8000);
}

const browser = await chromium.launch();
if (flag !== '--no-seed') {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  await signIn(p);
  await seed(p);
  await ctx.close();
}

for (const scheme of ['light', 'dark']) {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, colorScheme: scheme });
  const p = await ctx.newPage();
  await signIn(p);
  const ws = p.url().match(/\/workspace\/([^/]+)/)[1];
  const open = async (text) => {
    await p.goto(`${base}/workspace/${ws}/all`, { waitUntil: 'load' });
    await p.waitForTimeout(6000);
    await p.getByText(text, { exact: true }).first().click();
    await p.waitForTimeout(3000);
    return p.url().split('?')[0].split('/').pop();
  };
  const shot = async (name, path, prep) => {
    await p.goto(base + path, { waitUntil: 'load' });
    await p.waitForTimeout(9000);
    await p.getByRole('button', { name: 'Dismiss' }).click({ timeout: 1000 }).catch(() => {});
    if (prep) await prep();
    await p.mouse.move(1900, 1060);
    await p.waitForTimeout(1500);
    const file = `${out}/screenshot-${name}${scheme === 'dark' ? '-dark' : ''}.png`;
    await p.screenshot({ path: file, animations: 'disabled' });
    console.log('  ✓', file);
  };
  const doc = await open(DOC);
  await shot('doc', `/workspace/${ws}/${doc}`);
  const gs = await open('Getting Started');
  await shot('kanban', `/workspace/${ws}/${gs}`, async () => {
    const h = p.getByText('Kanban for Todos').first();
    await h.evaluate((el) => el.scrollIntoView({ block: 'start' }));
    await p.mouse.wheel(0, -260);
    await p.waitForTimeout(1500);
  });
  await shot('edgeless', `/workspace/${ws}/${gs}?mode=edgeless`);
  await ctx.close();
}
await browser.close();
