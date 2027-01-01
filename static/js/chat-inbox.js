(() => {
    const panel = document.querySelector('.inbox-panel');
    if (!panel) return;
    let revision = 0;
    let navigating = 0;
    let refreshPending = false;
    async function update(url = location.href, navigate = false, push = true) {
        if (!navigate && navigating) {
            refreshPending = true;
            return;
        }
        const current = ++revision;
        if (navigate) navigating = current;
        panel.setAttribute('aria-busy', 'true');
        try {
            const response = await fetch(url, {cache: 'no-store'});
            if (response.redirected) { location.assign(response.url); return; }
            if (!response.ok) throw new Error();
            const page = new DOMParser().parseFromString(await response.text(), 'text/html');
            const updated = page.querySelector('.inbox-panel');
            if (!updated) throw new Error();
            if (current !== revision) return;
            if (navigate) {
                panel.innerHTML = updated.innerHTML;
                if (push) window.history.pushState(null, '', url);
            } else {
                panel.querySelector('.inbox-list').innerHTML = updated.querySelector('.inbox-list').innerHTML;
            }
            window.lucide?.createIcons();
        } catch {
            if (navigate) window.notify?.('دریافت گفتگوها ناموفق بود. دوباره تلاش کن.', 'error');
        } finally {
            if (current === revision) panel.removeAttribute('aria-busy');
            if (navigating === current) {
                navigating = 0;
                if (refreshPending) {
                    refreshPending = false;
                    update();
                }
            }
        }
    }
    panel.addEventListener('click', event => {
        const link = event.target.closest('.inbox-tabs a, [data-inbox-navigation]');
        if (!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        update(link.href, true);
    });
    panel.addEventListener('submit', event => {
        if (!event.target.matches('.inbox-search')) return;
        event.preventDefault();
        const url = new URL(location.href);
        url.searchParams.set('q', new FormData(event.target).get('q'));
        update(url.href, true);
    });
    window.addEventListener('chat:updated', () => update());
    window.addEventListener('pageshow', () => update());
    window.addEventListener('popstate', () => update(location.href, true, false));
})();
