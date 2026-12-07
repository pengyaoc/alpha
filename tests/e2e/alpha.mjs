// Alpha public equity research e2e verification (desktop 1440x900 + mobile 390x844).
//
//   PORT=5004 python -m alpha.app
//   cd tests/e2e && node alpha.mjs
//
// Exits 1 on any FAIL, failed first-party request, or console/page error.

import { chromium, webkit } from 'playwright';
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

  // 1. Home: truncated Latest Updates + truncated compact Watchlist
  const homeRes = await page.goto(`${BASE}/`, { waitUntil: 'networkidle' });
  check(homeRes.status() === 200, `${name}: GET / returns 200`);
  const homeInfo = await page.evaluate(() => {
    const navText = document.querySelector('.alpha-nav')?.innerText || '';
    const topDisc = document.querySelector('.alpha-disclaimer');
    const footDisc = document.querySelector('.alpha-footer-disclaimer');
    const footRect = footDisc ? footDisc.getBoundingClientRect() : null;
    const firstBrief = document.querySelector('.brief-row');
    const firstWatch = document.querySelector('.watch-row-link');
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      navText,
      text: document.body.innerText,
      briefs: document.querySelectorAll('.brief-row').length,
      watchRows: document.querySelectorAll('.watch-row').length,
      linksPerWatchRow: [...document.querySelectorAll('.watch-row')].map((r) => r.querySelectorAll('a').length),
      repeatedActions: document.querySelectorAll('.card-action-btn').length,
      firstBriefTop: firstBrief ? firstBrief.getBoundingClientRect().top : 9999,
      firstWatchWidth: firstWatch ? firstWatch.getBoundingClientRect().width : 0,
      allStocksLink: Boolean(document.querySelector('a[href$="/watchlist"]')),
      topDisclaimerPresent: Boolean(topDisc),
      footerDisclaimerVisible: Boolean(footDisc && footRect.height > 0),
      footerDisclaimerText: footDisc ? footDisc.innerText : '',
    };
  });
  check(!homeInfo.overflow, `${name}: home has no horizontal page overflow`);
  check(
    ['Home', 'Watchlist', 'Updates'].every((t) => homeInfo.navText.includes(t)) && !homeInfo.navText.includes('Latest') && !homeInfo.navText.includes('Atom Feed'),
    `${name}: top nav shows Home + Watchlist + Updates without Atom Feed`,
  );
  check(!homeInfo.topDisclaimerPresent, `${name}: top disclaimer banner is removed`);
  check(
    homeInfo.footerDisclaimerVisible
      && homeInfo.footerDisclaimerText.includes('personal research')
      && homeInfo.footerDisclaimerText.includes('not financial'),
    `${name}: footer disclaimer is visible`,
  );
  check(homeInfo.briefs >= 1 && homeInfo.briefs <= 6, `${name}: home truncates Latest Updates to <= 6 (${homeInfo.briefs})`);
  check(homeInfo.watchRows >= 1 && homeInfo.watchRows <= 5, `${name}: home truncates Watchlist to <= 5 (${homeInfo.watchRows})`);
  check(homeInfo.linksPerWatchRow.every((n) => n === 1) && homeInfo.repeatedActions === 0, `${name}: home watch rows are single links with no repeated tab buttons`);
  check(homeInfo.allStocksLink && homeInfo.text.includes('All 7 stocks'), `${name}: home links to full /watchlist`);
  check(homeInfo.firstBriefTop < 260, `${name}: first update sits near the top (${Math.round(homeInfo.firstBriefTop)}px)`);
  if (isMobile) {
    check(homeInfo.firstWatchWidth >= 340, `${name}: mobile watch row uses viewport width (${Math.round(homeInfo.firstWatchWidth)}px)`);
  }
  for (const leak of ['/Users/', '_vault', '02-areas/', '04-archive/', '@gmail.com']) {
    check(!homeInfo.text.includes(leak), `${name}: home leaks no ${leak}`);
  }
  await page.screenshot({ path: `${SHOTS}alpha_${name}_home.png`, fullPage: false });

  // 1a. Full Watchlist page
  const watchRes = await page.goto(`${BASE}/watchlist`, { waitUntil: 'networkidle' });
  const watchInfo = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    rows: document.querySelectorAll('.watch-list-full .watch-row').length,
    text: document.body.innerText,
  }));
  check(watchRes.status() === 200 && !watchInfo.overflow && watchInfo.rows === 7, `${name}: /watchlist lists all 7 stocks cleanly (${watchInfo.rows})`);
  for (const tickerLabel of ['NVDA', 'GOOGL', 'META', 'MSFT', 'SPCX', 'TSLA', 'UBER']) {
    check(watchInfo.text.includes(tickerLabel), `${name}: /watchlist includes ${tickerLabel}`);
  }
  await page.fill('[data-watch-filter]', 'nonexistent-xyz');
  const filteredRows = await page.evaluate(() => [...document.querySelectorAll('.watch-list-full .watch-row')].filter((r) => !r.hidden).length);
  check(filteredRows === 0, `${name}: watchlist filter hides non-matching rows`);
  await page.fill('[data-watch-filter]', 'nvda');
  const nvdaRows = await page.evaluate(() => [...document.querySelectorAll('.watch-list-full .watch-row')].filter((r) => !r.hidden).length);
  check(nvdaRows === 1, `${name}: watchlist filter matches NVDA (${nvdaRows})`);
  await page.fill('[data-watch-filter]', '');
  await page.screenshot({ path: `${SHOTS}alpha_${name}_watchlist.png`, fullPage: false });

  // 1b. Cross-Watchlist Latest Page
  const latestRes = await page.goto(`${BASE}/updates`, { waitUntil: 'networkidle' });
  const latestInfo = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    entries: document.querySelectorAll('.timeline-entry').length,
    watchRows: document.querySelectorAll('.watch-row').length,
    text: document.body.innerText,
  }));
  check(latestInfo.watchRows === 0 && !latestInfo.text.includes('Watched Stocks'), `${name}: /updates has no watched-stocks list`);
  check(latestRes.status() === 200 && !latestInfo.overflow && latestInfo.entries >= 10, `${name}: /updates renders updates stream cleanly (${latestInfo.entries})`);
  await page.click('[data-ticker-filter="nvda"]');
  const nvdaOnly = await page.evaluate(() => [...document.querySelectorAll('.timeline-entry')].filter((e) => !e.hidden).length);
  check(nvdaOnly === 4, `${name}: /updates ticker filter shows 4 NVDA updates (${nvdaOnly})`);
  await page.click('[data-ticker-filter="all"]');
  await page.screenshot({ path: `${SHOTS}alpha_${name}_latest.png`, fullPage: false });

  // 2. Company Overview & Signals
  await page.goto(`${BASE}/${TICKER}`, { waitUntil: 'networkidle' });
  const ovInfo = await page.evaluate(() => {
    const subnav = document.querySelector('.company-subnav');
    const subRect = subnav ? subnav.getBoundingClientRect() : null;
    const signalsWrap = document.querySelector('.responsive-table-wrap');
    const conflict = document.querySelector('.conflict-item');
    const conflictStyle = conflict ? getComputedStyle(conflict) : null;
    const conflictInnerW = conflict
      ? (
        conflict.getBoundingClientRect().width
        - parseFloat(conflictStyle.borderLeftWidth)
        - parseFloat(conflictStyle.borderRightWidth)
        - parseFloat(conflictStyle.paddingLeft)
        - parseFloat(conflictStyle.paddingRight)
      )
      : 0;
    const stackedTds = [...document.querySelectorAll('.responsive-stack-table td')].map((el) => el.getBoundingClientRect().width);
    const minOverviewTdW = stackedTds.length ? Math.min(...stackedTds) : 0;
    const ratingBox = document.querySelector('.rating-box');
    const ratingLabel = document.querySelector('.rating-label');
    const ratingBoxRect = ratingBox ? ratingBox.getBoundingClientRect() : null;
    const ratingLabelRect = ratingLabel ? ratingLabel.getBoundingClientRect() : null;
    const ratingLabelOffset = (ratingBoxRect && ratingLabelRect)
      ? Math.abs((ratingLabelRect.top + ratingLabelRect.height / 2) - (ratingBoxRect.top + ratingBoxRect.height / 2))
      : 999;
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      text: document.body.innerText,
      signals: document.querySelectorAll('#signals-heading').length,
      assumptions: document.querySelectorAll('#assumptions-heading').length,
      conflicts: document.querySelectorAll('.conflict-item').length,
      dossierPreview: document.querySelectorAll('#dossier-preview-heading').length,
      subnavBottom: subRect ? subRect.bottom : 9999,
      signalsOverflow: signalsWrap ? signalsWrap.scrollWidth > signalsWrap.clientWidth + 2 : false,
      conflictInnerW,
      minOverviewTdW,
      ratingLabelOffset,
    };
  });
  check(!ovInfo.overflow, `${name}: overview has no horizontal page overflow`);
  check(ovInfo.subnavBottom < 210, `${name}: sticky company subnav sits above fold (${Math.round(ovInfo.subnavBottom)}px)`);
  check(
    ovInfo.signals === 1 && ovInfo.assumptions === 1 && ovInfo.conflicts >= 1 && ovInfo.dossierPreview === 1 && ovInfo.text.includes('$260') && ovInfo.text.includes('$138.81'),
    `${name}: overview renders refreshed $260 PT, signals, assumptions, conflicts, and dossier preview`,
  );
  if (isMobile) {
    check(!ovInfo.signalsOverflow, `${name}: mobile signals stack without horizontal table scroll`);
    check(ovInfo.conflictInnerW >= 350, `${name}: mobile conflict item uses full card width (${Math.round(ovInfo.conflictInnerW)}px)`);
    check(ovInfo.minOverviewTdW >= 350, `${name}: mobile stacked overview table uses full width (${Math.round(ovInfo.minOverviewTdW)}px)`);
    check(ovInfo.ratingLabelOffset <= 3, `${name}: mobile rating label is vertically centered (offset ${ovInfo.ratingLabelOffset.toFixed(1)}px)`);
  }
  await page.screenshot({ path: `${SHOTS}alpha_${name}_overview.png`, fullPage: false });

  // 3. Company Updates Stream & Filter
  await page.goto(`${BASE}/${TICKER}/updates`, { waitUntil: 'networkidle' });
  const upInfo = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    entries: document.querySelectorAll('.timeline-entry').length,
    dates: [...document.querySelectorAll('.timeline-entry time')].map((t) => t.textContent.trim()),
    heroRepeated: document.querySelectorAll('.company-hero').length,
    subnavPresent: document.querySelectorAll('[data-company-subnav]').length === 1,
  }));
  check(!upInfo.overflow && upInfo.heroRepeated === 0 && upInfo.subnavPresent, `${name}: updates tab uses subnav cleanly without repeating hero`);
  check(upInfo.entries === 4, `${name}: updates tab shows all 4 NVDA updates (${upInfo.entries})`);
  check(upInfo.dates[0] === '2026-12-06' && upInfo.dates[3] === '2026-10-31', `${name}: updates sorted newest first`);
  await page.click('[data-impact-filter="minor"]');
  const minorCount = await page.evaluate(() => [...document.querySelectorAll('.timeline-entry')].filter((e) => !e.hidden).length);
  check(minorCount === 0, `${name}: impact filter hides major entries when Minor selected`);
  await page.click('[data-impact-filter="all"]');
  await page.screenshot({ path: `${SHOTS}alpha_${name}_updates.png`, fullPage: false });

  // 4. Standalone Update Permalinks (Dec 6 + Nov 18)
  const dec6Res = await page.goto(`${BASE}/${TICKER}/updates/2026-12-06-ceo-reinstatement-and-q3-10q-delay`, { waitUntil: 'networkidle' });
  const dec6Info = await page.evaluate(() => {
    const tables = [...document.querySelectorAll('.alpha-table')];
    const stackedTables = document.querySelectorAll('.responsive-stack-table').length;
    const firstTable = document.querySelector('.alpha-table');
    const devColCells = firstTable ? [...firstTable.querySelectorAll('td:nth-child(2)')] : [];
    const minDevCellWidth = devColCells.length ? Math.min(...devColCells.map((el) => el.getBoundingClientRect().width)) : 0;
    const stackedWidths = [...document.querySelectorAll('.responsive-stack-table td')].map((el) => el.getBoundingClientRect().width);
    const minStackedWidth = stackedWidths.length ? Math.min(...stackedWidths) : 0;
    const wrapOverflow = [...document.querySelectorAll('.responsive-table-wrap')].some((w) => w.scrollWidth > w.clientWidth + 2);
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      tables: tables.length,
      stackedTables,
      minDevCellWidth,
      minStackedWidth,
      wrapOverflow,
      text: document.body.innerText,
    };
  });
  check(
    dec6Res.status() === 200 && !dec6Info.overflow && dec6Info.tables >= 2 && dec6Info.stackedTables >= 2 && dec6Info.text.includes('Form 12b-25') && dec6Info.text.includes('$260'),
    `${name}: Dec 6 update permalink renders cleanly with stackable tables`,
  );
  if (isMobile) {
    check(!dec6Info.wrapOverflow && dec6Info.minStackedWidth >= 350, `${name}: mobile narrative tables stack full-width (${Math.round(dec6Info.minStackedWidth)}px)`);
  } else {
    check(dec6Info.minDevCellWidth >= 220, `${name}: desktop narrative column stays wide (${Math.round(dec6Info.minDevCellWidth)}px)`);
  }
  await page.locator('.alpha-table').first().scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SHOTS}alpha_${name}_update_detail.png`, fullPage: false });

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
    const proseP = document.querySelector('.dossier-section .alpha-prose > p');
    const prosePWidth = proseP ? proseP.getBoundingClientRect().width : 0;
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      totalCharts: imgs.length,
      broken,
      tocVisible,
      mobileJumpVisible,
      prosePWidth,
      tableCount: document.querySelectorAll('.alpha-table').length,
      text: document.body.innerText,
    };
  });
  check(!dosInfo.overflow, `${name}: dossier has no horizontal page overflow`);
  check(dosInfo.totalCharts === 33 && dosInfo.broken.length === 0, `${name}: all 33 dossier charts loaded (${dosInfo.totalCharts - dosInfo.broken.length}/${dosInfo.totalCharts})`);
  check(dosInfo.tableCount >= 15, `${name}: dossier renders financial tables (${dosInfo.tableCount})`);
  if (isMobile) {
    check(!dosInfo.tocVisible && dosInfo.mobileJumpVisible, `${name}: mobile shows jump-to-section bar instead of sidebar TOC`);
    check(dosInfo.prosePWidth >= 355, `${name}: mobile dossier prose uses full card width (${Math.round(dosInfo.prosePWidth)}px)`);
  } else {
    check(dosInfo.tocVisible && !dosInfo.mobileJumpVisible, `${name}: desktop shows sticky sidebar TOC`);
    check(dosInfo.prosePWidth >= 900, `${name}: desktop dossier prose fills wide card without 76ch cap (${Math.round(dosInfo.prosePWidth)}px)`);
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

  // Test context-preserving ticker switcher from NVDA dossier -> TSLA dossier
  const tslaDossierUrl = await page.evaluate(() => {
    const opt = [...document.querySelectorAll('[data-ticker-switcher] option')].find((o) => o.textContent.includes('TSLA'));
    return opt ? opt.value : '';
  });
  check(tslaDossierUrl.endsWith('/tsla/dossier'), `${name}: ticker switcher preserves dossier tab (${tslaDossierUrl})`);
  await Promise.all([
    page.waitForURL('**/tsla/dossier'),
    page.selectOption('[data-ticker-switcher]', tslaDossierUrl),
  ]);
  check(page.url().endsWith('/tsla/dossier'), `${name}: ticker switcher navigated to /tsla/dossier`);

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

async function runWebKitMobilePass() {
  const wkBrowser = await webkit.launch({ headless: !process.env.HEADED });
  try {
    const context = await wkBrowser.newContext({
      viewport: { width: 390, height: 844 },
      isMobile: true,
      hasTouch: true,
    });
    const page = await context.newPage();
    page.on('pageerror', (e) => problems.push(`webkit-mobile pageerror: ${e.message}`));
    page.on('console', (m) => {
      if (m.type() === 'error') problems.push(`webkit-mobile console: ${m.text()}`);
    });
    page.on('response', (res) => {
      const url = res.url();
      if (url.startsWith(BASE) && res.status() >= 400) {
        problems.push(`webkit-mobile HTTP ${res.status()}: ${url}`);
      }
    });

    const routes = [
      '/',
      '/watchlist',
      '/updates',
      '/nvda',
      '/nvda/updates',
      '/googl',
      '/googl/updates',
      ...['nvda', 'googl', 'meta', 'msft', 'spcx', 'tsla', 'uber'].map((t) => `/${t}/dossier`),
      '/nvda/updates/2026-12-06-ceo-reinstatement-and-q3-10q-delay',
      '/nvda/updates/2026-11-18-q3-fy2027-results-and-ceo-transition',
    ];

    for (const route of routes) {
      const res = await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle' });
      const info = await page.evaluate(() => {
        const vw = window.innerWidth;
        const docSW = document.documentElement.scrollWidth;
        const bodySW = document.body.scrollWidth;
        const offenders = [];
        for (const el of document.querySelectorAll('*')) {
          const r = el.getBoundingClientRect();
          if (r.right > vw + 2) {
            const tw = el.closest('.table-wrap');
            if (tw && tw !== el && tw.getBoundingClientRect().right <= vw + 2 && getComputedStyle(tw).overflowX === 'auto') {
              continue;
            }
            offenders.push({
              tag: el.tagName,
              cls: el.className?.toString?.().slice(0, 40) || '',
              right: Math.round(r.right),
              text: (el.innerText || '').slice(0, 50).replace(/\s+/g, ' '),
            });
          }
        }
        return {
          vw,
          docSW,
          bodySW,
          okScroll: docSW <= vw && bodySW <= vw,
          offenders: offenders.slice(0, 5),
        };
      });
      check(res.status() === 200, `webkit-mobile: GET ${route} returns 200`);
      check(
        info.okScroll && info.offenders.length === 0,
        `webkit-mobile: ${route} has no horizontal overflow (doc=${info.docSW}, body=${info.bodySW}, vw=${info.vw}, offenders=${JSON.stringify(info.offenders)})`,
      );

      if (route === '/googl/dossier') {
        await page.screenshot({ path: `${SHOTS}alpha_webkit_mobile_googl_dossier_top.png`, fullPage: false });
        const scrollspyInfo = await page.evaluate(() => {
          const sections = [...document.querySelectorAll('.dossier-section[id]')];
          const target = document.getElementById('1-company-overview') || sections[1] || sections[0];
          const sub = document.querySelector('.company-subnav');
          const toc = document.querySelector('.mobile-toc-bar');
          const offset = (sub ? sub.offsetHeight : 0) + (toc ? toc.offsetHeight : 0) + 10;
          if (target) {
            const top = target.getBoundingClientRect().top + window.scrollY - offset;
            window.scrollTo({ top, behavior: 'instant' });
          }
          return target ? target.id : '';
        });
        await page.waitForTimeout(150);
        const jumpVal = await page.evaluate(() => document.querySelector('[data-section-jump]')?.value || '');
        check(
          Boolean(scrollspyInfo) && jumpVal === `#${scrollspyInfo}`,
          `webkit-mobile: /googl/dossier scrollspy tracks #${scrollspyInfo} (got ${jumpVal})`,
        );
        await page.screenshot({ path: `${SHOTS}alpha_webkit_mobile_googl_dossier_overview.png`, fullPage: false });

        const hasSecLink = await page.locator('a[href*="sec.gov"]').count();
        check(hasSecLink > 0, 'webkit-mobile: /googl/dossier contains bare SEC URL links to verify wrapping');
        if (hasSecLink > 0) {
          await page.evaluate(() => {
            document.querySelector('a[href*="sec.gov"]')?.scrollIntoView({ block: 'center' });
          });
          await page.waitForTimeout(100);
          await page.screenshot({ path: `${SHOTS}alpha_webkit_mobile_googl_dossier_sources.png`, fullPage: false });
        }
      }
    }

    await context.close();
  } finally {
    await wkBrowser.close();
  }
}

await runWebKitMobilePass();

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
