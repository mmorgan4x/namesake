// Smoke test + learning check.
// Serves web/, drives the app in headless Chromium as a simulated user with a narrow taste
// (girls: short names ending in -a; boys: names ending in -n), and checks that the app learns
// both profiles separately without getting repetitive.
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

const RULES = {
  girl: n => /(a|ah)$/i.test(n) && n.length <= 6,
  boy: n => /n$/i.test(n),
};
const SWIPES = 60;
let failed = false;
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`); if (!ok) failed = true; };

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 400, height: 820 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => m.type() === 'error' && errors.push(m.text()));
await page.goto(url);
await page.waitForSelector('#card');

const shown = [], bySide = {girl: [], boy: []};
for (const side of ['girl', 'boy']) {
  await page.click(`#g-${side}`);
  await page.waitForTimeout(200);
  for (let i = 0; i < SWIPES; i++) {
    const n = await page.$eval('#card .name', e => e.textContent);
    shown.push(n); bySide[side].push(n);
    await page.keyboard.press(RULES[side](n) ? 'ArrowRight' : 'ArrowLeft');
    await page.waitForTimeout(560);
  }
}
const families = await page.evaluate(names => fetch('names.json').then(r => r.json()).then(d => {
  const f = Object.fromEntries(d.map(x => [x.n, x.f])); return names.map(n => f[n]);
}), shown);

check(errors.length === 0, `no page errors${errors.length ? ': ' + errors.join(' | ') : ''}`);
check(new Set(shown).size === shown.length, 'no name shown twice');
for (const side of ['girl', 'boy']) {
  const hit = bySide[side].slice(-20).filter(RULES[side]).length;
  check(hit >= 13, `learned the ${side} taste: ${hit}/20 of the last ${side} cards were likes`);
}
// the girls' "-a" taste must not leak into boys' picks
const boyA = bySide.boy.slice(-20).filter(n => /a$/i.test(n)).length;
check(boyA <= 3, `girl taste didn't leak into boys: ${boyA}/20 late boy cards end in -a`);
const famCount = {}; families.forEach(f => famCount[f] = (famCount[f] || 0) + 1);
check(Object.values(famCount).every(c => c <= 2), 'at most two names from one spelling family');
let run = 1, maxRun = 1;
for (let i = 1; i < shown.length; i++) { run = shown[i][0] === shown[i - 1][0] ? run + 1 : 1; maxRun = Math.max(maxRun, run); }
check(maxRun <= 2, `no long runs of one first letter (longest: ${maxRun})`);
if (maxRun > 3) console.log("      sequence:", shown.join(" "));

// fast swiping: five key presses 60ms apart must all register, with a new name each time
await page.click('#g-girl'); await page.waitForTimeout(300);
const before = await page.evaluate(() => JSON.parse(localStorage.getItem('namesake.v1')).ratings.length);
const seenFast = [];
for (let i = 0; i < 5; i++) { seenFast.push(await page.$eval('#card .name', e => e.textContent)); await page.keyboard.press('ArrowLeft'); await page.waitForTimeout(60); }
await page.waitForTimeout(600);
const afterFast = await page.evaluate(() => JSON.parse(localStorage.getItem('namesake.v1')).ratings.length);
check(afterFast - before === 5 && new Set(seenFast).size === 5, `fast swipes all count: ${afterFast - before}/5 saved, ${new Set(seenFast).size} different names`);
check(await page.$$eval('#deck .card.next', e => e.length) === 1, 'next card is preloaded behind the top card');

await page.keyboard.press('z'); await page.waitForTimeout(200);
check(await page.$eval('#card .name', e => e.textContent) === seenFast.at(-1), `undo brings back the last name (${seenFast.at(-1)})`);

await page.click('#t-taste');
await page.click('#ts-boy');
console.log('      boys  :', (await page.$eval('.summary', e => e.textContent)).trim());
await page.click('#ts-girl');
console.log('      girls :', (await page.$eval('.summary', e => e.textContent)).trim());
await page.click('#t-list');
const tops = await page.$$eval('.top5', els => els.map(e => e.querySelectorAll('.row').length));
check(tops.length === 2 && tops.every(n => n === 5), `separate top 5 for girls and boys (${tops.join(', ')})`);

await page.click('#reset-all');
const stillThere = await page.$eval('#likecount', e => e.textContent);
await page.click('#reset-all');
await page.waitForTimeout(200);
const after = await page.$eval('#likecount', e => e.textContent);
check(stillThere !== '0' && after === '0', `reset needs two taps, then clears everything (${stillThere} → ${after})`);

await browser.close(); server.close();
process.exit(failed ? 1 : 0);
