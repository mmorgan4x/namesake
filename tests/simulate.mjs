// Smoke test + learning check.
// Serves web/, drives the app in headless Chromium as a simulated user with a narrow taste
// ("short names ending in -a"), and checks that the app learns it without getting repetitive.
//
//   npm install && npx playwright install chromium   (first time)
//   npm test
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright';

const ROOT = path.resolve(import.meta.dirname, '..', 'web');
const TYPES = { '.html': 'text/html', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname.replace(/\/$/, '/index.html')));
  if (!p.startsWith(ROOT) || !fs.existsSync(p)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': TYPES[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
}).listen(0);
const url = `http://localhost:${server.address().port}/`;

const likes = n => /(a|ah)$/i.test(n) && n.length <= 6;
const SWIPES = 70;
let failed = false;
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`); if (!ok) failed = true; };

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 400, height: 820 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => m.type() === 'error' && errors.push(m.text()));
await page.goto(url);
await page.waitForSelector('#card');

const shown = [];
for (let i = 0; i < SWIPES; i++) {
  const n = await page.$eval('#card .name', e => e.textContent);
  shown.push(n);
  await page.keyboard.press(likes(n) ? 'ArrowRight' : 'ArrowLeft');
  await page.waitForTimeout(280);
}
const families = await page.evaluate(names => fetch('names.json').then(r => r.json()).then(d => {
  const f = Object.fromEntries(d.map(x => [x.n, x.f])); return names.map(n => f[n]);
}), shown);

const tail = shown.slice(-30);
const hit = tail.filter(likes).length;
check(errors.length === 0, `no page errors${errors.length ? ': ' + errors.join(' | ') : ''}`);
check(new Set(shown).size === shown.length, 'no name shown twice');
check(hit >= 20, `learned the taste: ${hit}/30 of the last cards were likes`);
const famCount = {}; families.forEach(f => famCount[f] = (famCount[f] || 0) + 1);
check(Object.values(famCount).every(c => c <= 2), 'at most two names from one spelling family');
let run = 1, maxRun = 1;
for (let i = 1; i < shown.length; i++) { run = shown[i][0] === shown[i - 1][0] ? run + 1 : 1; maxRun = Math.max(maxRun, run); }
check(maxRun <= 2, `no long runs of one first letter (longest: ${maxRun})`);
if (maxRun > 3) console.log("      sequence:", shown.join(" "));

await page.click('#t-taste');
console.log('      taste summary:', (await page.$eval('.summary', e => e.textContent)).trim());
await page.click('#t-list');
check(await page.$$eval('.top5 .row', r => r.length) === 5, 'shortlist shows a top 5');

await browser.close(); server.close();
process.exit(failed ? 1 : 0);
