// Alpha public equity research e2e verification (desktop 1440x900 + mobile 390x844).
//
//   PORT=5004 python -m alpha.app
//   cd tests/e2e && node alpha.mjs
//
// Exits 1 on any FAIL, failed first-party request, or console/page error.

import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const BASE = process.env.BASE_URL || 'http://127.0.0.1:5004';
const TICKER = process.env.ALPHA_TICKER || 'nvda';
const SHOTS = new URL('./screenshots/', import.meta.url).pathname;
mkdirSync(SHOTS, { recursive: true });

let failures = 0;
const check = (ok, msg) => {
  if (!ok) {
    failures++;
    console.error(`FAIL: ${msg}`);
  } else {
    console.log(`ok   ${msg}`);
  }
};

const browser = await chromium.launch({ headless: !process.env.HEADED });
const problems = [];

async function runPass(name, viewport, isMobile) {
  const context = await browser.newContext({ viewport, isMobile, hasTouch: isMobile });
  const page = await context.newPage();
  page.on('pageerror', (e) => problems.push(`${name} pageerror: ${e.message}`));
  page.on('console', (m) => {
    if (m.type() === 'error') problems.push(`${name} console: ${m.text()}`);
  });
  page.on('response', (res) => {
    const url = res.url();
    if (url.startsWith(BASE) && res.status() >= 400) {
      problems.push(`${name} HTTP ${res.status()}: ${url}`);
    }
  });

  // 1. Coverage Desk Home
  const homeRes = await page.goto(`${BASE}/`, { waitUntil: 'networkidle' });
  check(homeRes.status() === 200, `${name}: GET / returns 200`);
  const homeInfo = await page.evaluate(() => {
    const topDisc = document.querySelector('.alpha-disclaimer');
    const footDisc = document.querySelector('.alpha-footer-disclaimer');
    const footRect = footDisc ? footDisc.getBoundingClientRect() : null;
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      text: document.body.innerText,
      rows: document.querySelectorAll('.coverage-row').length,
      topDisclaimerPresent: Boolean(topDisc),
      footerDisclaimerVisible: Boolean(footDisc && footRect.height > 0),
      footerDisclaimerText: footDisc ? footDisc.innerText : '',
    };
  });
  check(!homeInfo.overflow, `${name}: home has no horizontal page overflow`);
  check(!homeInfo.topDisclaimerPresent, `${name}: top disclaimer banner is removed`);
  check(
    homeInfo.footerDisclaimerVisible
      && homeInfo.footerDisclaimerText.includes('personal research')
      && homeInfo.footerDisclaimerText.includes('not financial'),
    `${name}: footer disclaimer is visible`,
  );
  check(
    homeInfo.rows === 7 && homeInfo.text.includes('NVDA') && homeInfo.text.includes('$260'),
    `${name}: home lists all 7 covered stocks including refreshed NVDA (${homeInfo.rows})`,
  );
  for (const tickerLabel of ['NVDA', 'GOOGL', 'META', 'MSFT', 'SPCX', 'TSLA', 'UBER']) {
    check(homeInfo.text.includes(tickerLabel), `${name}: home includes ${tickerLabel}`);
  }
  for (const leak of ['/Users/', '_vault', '02-areas/', '04-archive/', '@gmail.com']) {
    check(!homeInfo.text.includes(leak), `${name}: home leaks no ${leak}`);
  }

  // Test live search filter on home
  await page.fill('[data-desk-filter]', 'nonexistent-xyz');
  const filteredRows = await page.evaluate(() => [...document.querySelectorAll('.coverage-row')].filter((r) => !r.hidden).length);
  check(filteredRows === 0, `${name}: desk filter hides non-matching rows`);
  await page.fill('[data-desk-filter]', '');
  const restoredRows = await page.evaluate(() => [...document.querySelectorAll('.coverage-row')].filter((r) => !r.hidden).length);
  check(restoredRows >= 1, `${name}: clearing desk filter restores rows`);
  await page.screenshot({ path: `${SHOTS}alpha_${name}_home.png`, fullPage: false });

  // 2. Company Overview & Signals
  await page.goto(`${BASE}/${TICKER}`, { waitUntil: 'networkidle' });
  const ovInfo = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    text: document.body.innerText,
    signals: document.querySelectorAll('#signals-heading').length,
    assumptions: document.querySelectorAll('#assumptions-heading').length,
    conflicts: document.querySelectorAll('.conflict-item').length,
  }));
  check(!ovInfo.overflow, `${name}: overview has no horizontal page overflow`);
  check(
    ovInfo.signals === 1 && ovInfo.assumptions === 1 && ovInfo.conflicts >= 1 && ovInfo.text.includes('$260') && ovInfo.text.includes('$138.81'),
    `${name}: overview renders refreshed $260 PT, signals, assumptions, and conflicts`,
  );
  await page.screenshot({ path: `${SHOTS}alpha_${name}_overview.png`, fullPage: false });

  // 3. Company Updates Stream & Filter
  await page.goto(`${BASE}/${TICKER}/updates`, { waitUntil: 'networkidle' });
  const upInfo = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    entries: document.querySelectorAll('.timeline-entry').length,
    dates: [...document.querySelectorAll('.timeline-entry time')].map((t) => t.textContent.trim()),
  }));
  check(!upInfo.overflow, `${name}: updates tab has no horizontal page overflow`);
  check(upInfo.entries === 4, `${name}: updates tab shows all 4 NVDA updates (${upInfo.entries})`);
  check(upInfo.dates[0] === '2026-12-06' && upInfo.dates[3] === '2026-10-31', `${name}: updates sorted newest first`);
  await page.click('[data-impact-filter="minor"]');
  const minorCount = await page.evaluate(() => [...document.querySelectorAll('.timeline-entry')].filter((e) => !e.hidden).length);
  check(minorCount === 0, `${name}: impact filter hides major entries when Minor selected`);
  await page.click('[data-impact-filter="all"]');
  await page.screenshot({ path: `${SHOTS}alpha_${name}_updates.png`, fullPage: false });

  // 4. Standalone Update Permalinks (Dec 6 + Nov 18)
  const dec6Res = await page.goto(`${BASE}/${TICKER}/updates/2026-12-06-ceo-reinstatement-and-q3-10q-delay`, { waitUntil: 'networkidle' });
  const dec6Info = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    tables: document.querySelectorAll('.alpha-table').length,
    text: document.body.innerText,
  }));
  check(dec6Res.status() === 200 && !dec6Info.overflow && dec6Info.tables >= 2 && dec6Info.text.includes('Form 12b-25') && dec6Info.text.includes('$260'), `${name}: Dec 6 update permalink renders cleanly`);

  await page.goto(`${BASE}/${TICKER}/updates/2026-11-18-q3-fy2027-results-and-ceo-transition`, { waitUntil: 'networkidle' });
  const permInfo = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    tables: document.querySelectorAll('.alpha-table').length,
    text: document.body.innerText,
  }));
  check(!permInfo.overflow, `${name}: update permalink has no horizontal page overflow`);
  check(permInfo.tables >= 3 && permInfo.text.includes('$115.8'), `${name}: update permalink renders Q3 tables`);

  // 5. Company Dossier (Charts, Lightbox, Sticky/Mobile TOC, Wide Tables)
  await page.goto(`${BASE}/${TICKER}/dossier`, { waitUntil: 'networkidle' });
  const dosInfo = await page.evaluate(async () => {
    const imgs = [...document.querySelectorAll('.alpha-figure img')];
    for (const img of imgs) {
      img.loading = 'eager';
    }
    await Promise.all(
      imgs.map((img) => (
        img.complete
          ? Promise.resolve()
          : new Promise((res) => { img.addEventListener('load', res, { once: true }); img.addEventListener('error', res, { once: true }); })
      )),
    );
    const broken = imgs.filter((img) => !img.complete || img.naturalWidth === 0).map((img) => img.src);
    const tocVisible = getComputedStyle(document.querySelector('.dossier-toc')).display !== 'none';
    const mobileJumpVisible = getComputedStyle(document.querySelector('.mobile-toc-bar')).display !== 'none';
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      totalCharts: imgs.length,
      broken,
      tocVisible,
      mobileJumpVisible,
      tableCount: document.querySelectorAll('.alpha-table').length,
      text: document.body.innerText,
    };
  });
  check(!dosInfo.overflow, `${name}: dossier has no horizontal page overflow`);
  check(dosInfo.totalCharts === 33 && dosInfo.broken.length === 0, `${name}: all 33 dossier charts loaded (${dosInfo.totalCharts - dosInfo.broken.length}/${dosInfo.totalCharts})`);
  check(dosInfo.tableCount >= 15, `${name}: dossier renders financial tables (${dosInfo.tableCount})`);
  if (isMobile) {
    check(!dosInfo.tocVisible && dosInfo.mobileJumpVisible, `${name}: mobile shows jump-to-section bar instead of sidebar TOC`);
  } else {
    check(dosInfo.tocVisible && !dosInfo.mobileJumpVisible, `${name}: desktop shows sticky sidebar TOC`);
  }
  for (const leak of ['/Users/', '_vault', '02-areas/', '04-archive/', '@gmail.com']) {
    check(!dosInfo.text.includes(leak), `${name}: dossier leaks no ${leak}`);
  }

  // Click first chart trigger -> lightbox opens; Escape -> closes
  await page.locator('.alpha-chart-trigger').first().click();
  await page.waitForTimeout(150);
  const lightboxOpen = await page.evaluate(() => !document.getElementById('alpha-lightbox').hidden);
  check(lightboxOpen, `${name}: clicking chart opens lightbox`);
  await page.screenshot({ path: `${SHOTS}alpha_${name}_lightbox.png`, fullPage: false });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(100);
  const lightboxClosed = await page.evaluate(() => document.getElementById('alpha-lightbox').hidden);
  check(lightboxClosed, `${name}: Escape closes lightbox`);

  await page.screenshot({ path: `${SHOTS}alpha_${name}_dossier.png`, fullPage: false });
  // Sweep all other tickers (Overview, Updates, Dossier) on desktop/mobile
  for (const ticker of ['googl', 'meta', 'msft', 'spcx', 'tsla', 'uber']) {
    for (const sub of ['', '/updates', '/dossier']) {
      const url = `${BASE}/${ticker}${sub}`;
      const res = await page.goto(url, { waitUntil: 'networkidle' });
      check(res.status() === 200, `${name}: GET /${ticker}${sub} returns 200`);
      const info = await page.evaluate(async () => {
        const imgs = [...document.querySelectorAll('.alpha-figure img')];
        for (const img of imgs) img.loading = 'eager';
        await Promise.all(
          imgs.map((img) => (
            img.complete
              ? Promise.resolve()
              : new Promise((r) => { img.addEventListener('load', r, { once: true }); img.addEventListener('error', r, { once: true }); })
          )),
        );
        const broken = imgs.filter((img) => !img.complete || img.naturalWidth === 0).map((img) => img.src);
        return {
          overflow: document.documentElement.scrollWidth > window.innerWidth,
          broken,
          text: document.body.innerText,
        };
      });
      check(!info.overflow, `${name}: /${ticker}${sub} has no horizontal overflow`);
      check(info.broken.length === 0, `${name}: /${ticker}${sub} has 0 broken images`);
      for (const leak of ['/Users/', '_vault', '02-areas/', '04-archive/', '@gmail.com']) {
        check(!info.text.includes(leak), `${name}: /${ticker}${sub} leaks no ${leak}`);
      }
    }
  }

  await context.close();
}

await runPass('desktop', { width: 1440, height: 900 }, false);
await runPass('mobile', { width: 390, height: 844 }, true);

// Atom feed + Health API
const apiCtx = await browser.newContext();
const apiPage = await apiCtx.newPage();
const feedRes = await apiPage.request.get(`${BASE}/feed.xml`);
const feedText = await feedRes.text();
check(feedRes.status() === 200 && feedText.includes('Form 12b-25') && feedText.includes('Q3 FY2027 results'), 'Atom feed returns 200 with Dec 6 and prior updates');
const healthRes = await apiPage.request.get(`${BASE}/health`);
check(healthRes.status() === 200 && (await healthRes.json()).companies === 7, 'Health endpoint returns 200 with 7 companies');
await apiCtx.close();

await browser.close();
check(problems.length === 0, `no console/page/HTTP errors${problems.length ? ': ' + problems.slice(0, 4).join('; ') : ''}`);
console.log(failures ? `\n${failures} FAIL` : '\nall passed');
process.exit(failures ? 1 : 0);
