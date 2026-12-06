(() => {
    // 1. Coverage Desk live filter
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

    // 2. Updates impact filter
    const impactButtons = [...document.querySelectorAll('[data-impact-filter]')];
    if (impactButtons.length) {
        const entries = [...document.querySelectorAll('.timeline-entry')];
        for (const btn of impactButtons) {
            btn.addEventListener('click', () => {
                const target = btn.dataset.impactFilter;
                for (const b of impactButtons) {
                    b.classList.toggle('is-active', b === btn);
                }
                for (const entry of entries) {
                    entry.hidden = target !== 'all' && entry.dataset.impact !== target;
                }
            });
        }
    }

    // 3. Dossier mobile jump & scrollspy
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
    if (tocLinks.length && sections.length && 'IntersectionObserver' in window) {
        const bySlug = new Map(tocLinks.map(a => [a.dataset.tocLink, a]));
        const observer = new IntersectionObserver(entries => {
            for (const entry of entries) {
                if (!entry.isIntersecting) continue;
                const slug = entry.target.id;
                for (const link of tocLinks) link.classList.remove('is-current');
                const active = bySlug.get(slug);
                if (active) active.classList.add('is-current');
                if (jumpSelect) jumpSelect.value = `#${slug}`;
            }
        }, { rootMargin: '-10% 0px -75% 0px' });
        for (const sec of sections) observer.observe(sec);
    }

    // 4. Chart lightbox zoom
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
