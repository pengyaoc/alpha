(() => {
    // 1. Sync sticky subnav & mobile TOC bar heights for accurate sticky offsets & scroll-margin
    const rootStyle = document.documentElement.style;
    const subnavEl = document.querySelector('[data-company-subnav]');
    const mobileTocEl = document.querySelector('.mobile-toc-bar');

    const syncStickyOffsets = () => {
        if (subnavEl) {
            rootStyle.setProperty('--subnav-h', `${subnavEl.offsetHeight}px`);
        }
        if (mobileTocEl && getComputedStyle(mobileTocEl).display !== 'none') {
            rootStyle.setProperty('--mobile-toc-h', `${mobileTocEl.offsetHeight}px`);
        } else {
            rootStyle.setProperty('--mobile-toc-h', '0px');
        }
    };
    syncStickyOffsets();
    window.addEventListener('resize', syncStickyOffsets);
    window.addEventListener('load', syncStickyOffsets);

    // 2. Company ticker switcher (preserves active tab via per-option URLs)
    const tickerSwitcher = document.querySelector('[data-ticker-switcher]');
    if (tickerSwitcher) {
        tickerSwitcher.addEventListener('change', () => {
            if (tickerSwitcher.value) {
                window.location.href = tickerSwitcher.value;
            }
        });
    }

    // 3. Watchlist home live filter
    const deskInput = document.querySelector('[data-desk-filter]');
    if (deskInput) {
        const companyRows = [...document.querySelectorAll('.coverage-row')];
        const updateRows = [...document.querySelectorAll('[data-filter-group="updates"] .update-row')];
        const countEl = document.querySelector('[data-coverage-count]');

        const applyDeskFilter = () => {
            const q = deskInput.value.trim().toLowerCase();
            let visibleCompanies = 0;
            for (const row of companyRows) {
                const hay = (row.dataset.filterText || '').toLowerCase();
                const show = !q || hay.includes(q);
                row.hidden = !show;
                if (show) visibleCompanies++;
            }
            for (const row of updateRows) {
                const hay = (row.dataset.filterText || '').toLowerCase();
                row.hidden = Boolean(q && !hay.includes(q));
            }
            if (countEl) countEl.textContent = String(visibleCompanies);
        };

        deskInput.addEventListener('input', applyDeskFilter);
    }

    // 4. Unified timeline filter (Company Updates + Cross-Watchlist /latest)
    const impactButtons = [...document.querySelectorAll('[data-impact-filter]')];
    const tickerButtons = [...document.querySelectorAll('[data-ticker-filter]')];
    const latestInput = document.querySelector('[data-latest-filter]');
    if (impactButtons.length || tickerButtons.length || latestInput) {
        const entries = [...document.querySelectorAll('.timeline-entry')];
        const latestCountEl = document.querySelector('[data-latest-count]');
        const emptyEl = document.querySelector('[data-latest-empty]');
        let activeImpact = 'all';
        let activeTicker = 'all';

        const applyTimelineFilters = () => {
            const q = latestInput ? latestInput.value.trim().toLowerCase() : '';
            let shown = 0;
            for (const entry of entries) {
                const okImpact = activeImpact === 'all' || entry.dataset.impact === activeImpact;
                const okTicker = activeTicker === 'all' || entry.dataset.ticker === activeTicker;
                const hay = (entry.dataset.filterText || entry.textContent || '').toLowerCase();
                const okQuery = !q || hay.includes(q);
                const visible = okImpact && okTicker && okQuery;
                entry.hidden = !visible;
                if (visible) shown++;
            }
            if (latestCountEl) latestCountEl.textContent = String(shown);
            if (emptyEl) emptyEl.hidden = shown > 0;
        };

        for (const btn of impactButtons) {
            btn.addEventListener('click', () => {
                activeImpact = btn.dataset.impactFilter || 'all';
                for (const b of impactButtons) b.classList.toggle('is-active', b === btn);
                applyTimelineFilters();
            });
        }
        for (const btn of tickerButtons) {
            btn.addEventListener('click', () => {
                activeTicker = btn.dataset.tickerFilter || 'all';
                for (const b of tickerButtons) b.classList.toggle('is-active', b === btn);
                applyTimelineFilters();
            });
        }
        if (latestInput) {
            latestInput.addEventListener('input', applyTimelineFilters);
        }
    }

    // 5. Dossier mobile jump & scrollspy
    const jumpSelect = document.querySelector('[data-section-jump]');
    if (jumpSelect) {
        jumpSelect.addEventListener('change', () => {
            if (jumpSelect.value) {
                window.location.hash = jumpSelect.value;
            }
        });
    }

    const tocLinks = [...document.querySelectorAll('[data-toc-link]')];
    const sections = [...document.querySelectorAll('.dossier-section[id]')];
    if ((tocLinks.length || jumpSelect) && sections.length) {
        const bySlug = new Map(tocLinks.map(a => [a.dataset.tocLink, a]));
        let activeSlug = '';
        let spyRaf = 0;

        const updateScrollspy = () => {
            spyRaf = 0;
            const subH = subnavEl ? subnavEl.offsetHeight : 0;
            const tocH = (mobileTocEl && getComputedStyle(mobileTocEl).display !== 'none') ? mobileTocEl.offsetHeight : 0;
            const threshold = subH + tocH + 36;
            let current = sections[0];
            for (const sec of sections) {
                if (sec.getBoundingClientRect().top <= threshold) {
                    current = sec;
                } else {
                    break;
                }
            }
            const slug = current.id;
            if (slug === activeSlug) return;
            activeSlug = slug;
            for (const link of tocLinks) link.classList.remove('is-current');
            const active = bySlug.get(slug);
            if (active) active.classList.add('is-current');
            if (jumpSelect) jumpSelect.value = `#${slug}`;
        };

        const scheduleScrollspy = () => {
            if (!spyRaf) {
                spyRaf = window.requestAnimationFrame(updateScrollspy);
            }
        };

        updateScrollspy();
        window.addEventListener('scroll', scheduleScrollspy, { passive: true });
        window.addEventListener('resize', updateScrollspy);
        window.addEventListener('load', updateScrollspy);
    }

    // 6. Chart lightbox zoom
    const lightbox = document.getElementById('alpha-lightbox');
    const lightboxImg = document.getElementById('lightbox-img');
    const lightboxCap = document.getElementById('lightbox-caption');
    const closeBtn = lightbox ? lightbox.querySelector('.lightbox-close') : null;
    let lastTrigger = null;

    const closeLightbox = () => {
        if (!lightbox || lightbox.hidden) return;
        lightbox.hidden = true;
        lightboxImg.removeAttribute('src');
        if (lastTrigger) lastTrigger.focus();
        lastTrigger = null;
    };

    if (lightbox && lightboxImg && lightboxCap) {
        document.addEventListener('click', event => {
            const trigger = event.target.closest('.alpha-chart-trigger');
            if (trigger) {
                lastTrigger = trigger;
                lightboxImg.src = trigger.dataset.chartSrc || '';
                lightboxImg.alt = trigger.dataset.chartCaption || '';
                lightboxCap.textContent = trigger.dataset.chartCaption || '';
                lightbox.hidden = false;
                if (closeBtn) closeBtn.focus();
                return;
            }
            if (event.target.closest('[data-lightbox-close]')) {
                closeLightbox();
            }
        });

        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && !lightbox.hidden) {
                closeLightbox();
            }
        });
    }
})();
