/* ═══════════════════════════════════════════════════════════════
   RoadHero API Docs — Interactive JavaScript
   Sidebar navigation, search, code tabs, copy-to-clipboard
   ═══════════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {
    initSidebar();
    initCodeTabs();
    initCopyButtons();
    initSearch();
    initEndpointToggles();
});

/* ── Sidebar Active State ── */
function initSidebar() {
    const currentPath = window.location.pathname;
    const links = document.querySelectorAll('.sidebar-link');
    links.forEach(link => {
        const href = link.getAttribute('href');
        if (href && currentPath.endsWith(href.replace(/^\.?\/?/, '').replace(/^api-doc\//, ''))) {
            link.classList.add('active');
            // Expand parent section
            const section = link.closest('.sidebar-section');
            if (section) section.classList.add('expanded');
        }
    });
}

/* ── Code Tabs ── */
function initCodeTabs() {
    document.querySelectorAll('.code-tabs').forEach(tabGroup => {
        const btns = tabGroup.querySelectorAll('.code-tab-btn');
        const panes = tabGroup.querySelectorAll('.code-tab-content');

        btns.forEach(btn => {
            btn.addEventListener('click', () => {
                const target = btn.dataset.tab;
                btns.forEach(b => b.classList.remove('active'));
                panes.forEach(p => p.classList.remove('active'));
                btn.classList.add('active');
                const pane = tabGroup.querySelector(`[data-pane="${target}"]`);
                if (pane) pane.classList.add('active');
            });
        });
    });
}

/* ── Copy to Clipboard ── */
function initCopyButtons() {
    document.querySelectorAll('.code-copy').forEach(btn => {
        btn.addEventListener('click', () => {
            const block = btn.closest('.code-block') || btn.closest('.code-tabs');
            const pre = block ? block.querySelector('pre') : null;
            if (!pre) return;
            navigator.clipboard.writeText(pre.textContent).then(() => {
                const original = btn.textContent;
                btn.textContent = 'Copied!';
                btn.style.color = 'var(--accent-green)';
                setTimeout(() => { btn.textContent = original; btn.style.color = ''; }, 1500);
            });
        });
    });
}

/* ── Search ── */
function initSearch() {
    const input = document.getElementById('search-input');
    const results = document.getElementById('search-results');
    if (!input || !results) return;

    const searchIndex = buildSearchIndex();

    input.addEventListener('input', () => {
        const q = input.value.toLowerCase().trim();
        if (q.length < 2) { results.classList.remove('visible'); return; }

        const matches = searchIndex.filter(item =>
            item.title.toLowerCase().includes(q) ||
            item.path.toLowerCase().includes(q) ||
            (item.method && item.method.toLowerCase().includes(q)) ||
            (item.tags && item.tags.some(t => t.toLowerCase().includes(q)))
        ).slice(0, 10);

        if (matches.length === 0) { results.classList.remove('visible'); return; }

        results.innerHTML = matches.map(m => `
      <a href="${m.url}" class="search-result-item">
        ${m.method ? `<span class="method-badge method-${m.method.toLowerCase()}">${m.method}</span>` : ''}
        <div>
          <div class="search-result-title">${highlightMatch(m.title, q)}</div>
          <div class="search-result-path">${m.path}</div>
        </div>
      </a>
    `).join('');
        results.classList.add('visible');
    });

    input.addEventListener('blur', () => setTimeout(() => results.classList.remove('visible'), 200));
    input.addEventListener('focus', () => { if (input.value.trim().length >= 2) results.classList.add('visible'); });
}

function highlightMatch(text, query) {
    const idx = text.toLowerCase().indexOf(query);
    if (idx === -1) return text;
    return text.slice(0, idx) + '<strong>' + text.slice(idx, idx + query.length) + '</strong>' + text.slice(idx + query.length);
}

function buildSearchIndex() {
    // Build from sidebar links + endpoint blocks on current page
    const index = [];

    // Sidebar links
    document.querySelectorAll('.sidebar-link').forEach(link => {
        const badge = link.querySelector('.method-badge-sm');
        index.push({
            title: link.textContent.trim(),
            path: link.getAttribute('href') || '',
            url: link.getAttribute('href') || '#',
            method: badge ? badge.textContent.trim() : null,
            tags: [],
        });
    });

    // Endpoint blocks on current page
    document.querySelectorAll('.endpoint-block').forEach(block => {
        const header = block.querySelector('.endpoint-header');
        const badge = block.querySelector('.method-badge');
        const url = block.querySelector('.endpoint-url');
        const id = block.id;
        index.push({
            title: url ? url.textContent.trim() : '',
            path: url ? url.textContent.trim() : '',
            url: id ? '#' + id : '#',
            method: badge ? badge.textContent.trim() : null,
            tags: [],
        });
    });

    return index;
}

/* ── Endpoint Toggle ── */
function initEndpointToggles() {
    document.querySelectorAll('.endpoint-header').forEach(header => {
        header.addEventListener('click', () => {
            const body = header.nextElementSibling;
            if (body && body.classList.contains('endpoint-body')) {
                body.classList.toggle('collapsed');
                const arrow = header.querySelector('.toggle-arrow');
                if (arrow) arrow.textContent = body.classList.contains('collapsed') ? '▸' : '▾';
            }
        });
    });
}
