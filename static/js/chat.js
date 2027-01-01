(() => {
    const history = document.querySelector('#chat-history');
    const form = document.querySelector('[data-chat-form]');
    if (!history || !form) return;
    const input = form.elements.body;
    const button = form.querySelector('[type="submit"]');
    const error = form.querySelector('[data-chat-error]');
    const status = document.querySelector('[data-chat-connection]');
    const count = form.querySelector('[data-chat-count]');
    const older = history.querySelector('[data-chat-older]');
    let socket;
    let retry;
    let refreshPromise;
    let refreshRequested = false;
    let loadingOlder = false;
    let sending = false;
    let active = true;

    function resize() {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 140) + 'px';
        count.textContent = input.value.length.toLocaleString('fa-IR') + ' / ۲۰۰۰';
    }
    function connection(text, connected = false) {
        status.textContent = text;
        status.toggleAttribute('data-connected', connected);
    }
    function showError(message) {
        error.textContent = message;
        error.hidden = false;
    }
    function historyURL(direction, cursor) {
        const url = new URL(location.href);
        url.search = '';
        url.searchParams.set(direction, cursor || '0');
        return url;
    }
    function mergePage(html, prepend = false) {
        if (!html) return;
        const template = document.createElement('template');
        template.innerHTML = html;
        const fragment = template.content;
        for (const message of fragment.querySelectorAll('[data-message]')) {
            if (history.querySelector(`[data-message="${message.dataset.message}"]`)) message.remove();
        }
        const first = fragment.firstElementChild;
        const last = fragment.lastElementChild;
        if (!first) return;
        history.querySelector('.chat-empty-room')?.remove();
        if (prepend) {
            const existing = history.querySelector('[data-message]');
            if (existing && last.dataset.day === existing.dataset.day) existing.querySelector('.chat-date')?.remove();
            older.after(fragment);
        } else {
            const existing = history.querySelector('[data-message]:last-child');
            if (existing && first.dataset.day === existing.dataset.day) first.querySelector('.chat-date')?.remove();
            history.append(fragment);
        }
    }
    function updateReceipts(readThrough) {
        if (!readThrough) return;
        for (const tick of history.querySelectorAll('.chat-message-own .chat-tick:not(.chat-tick-read)')) {
            if (BigInt(tick.closest('[data-message]').dataset.message) <= BigInt(readThrough)) {
                tick.classList.add('chat-tick-read');
                tick.textContent = '✓✓';
                tick.title = 'خوانده شد';
                tick.setAttribute('aria-label', 'خوانده شد');
            }
        }
    }
    function refresh() {
        if (document.hidden || !history.dataset.room) return Promise.resolve();
        refreshRequested = true;
        if (refreshPromise) return refreshPromise;
        refreshPromise = (async () => {
            try {
                while (refreshRequested) {
                    refreshRequested = false;
                    let more;
                    do {
                        const response = await fetch(historyURL('after', history.dataset.last), {
                            headers: {'X-Chat-History': '1'}, cache: 'no-store',
                        });
                        if (response.redirected) { location.reload(); return; }
                        if (!response.ok) throw new Error('history unavailable');
                        const data = await response.json();
                        const nearEnd = history.scrollHeight - history.scrollTop - history.clientHeight < 80;
                        mergePage(data.html);
                        if (data.first_id && history.dataset.first === '0') history.dataset.first = data.first_id;
                        if (data.last_id) history.dataset.last = data.last_id;
                        updateReceipts(data.read_through);
                        if (nearEnd) history.scrollTop = history.scrollHeight;
                        more = data.has_more;
                    } while (more && active);
                }
            } catch {
                connection('در حال اتصال مجدد…');
            } finally {
                refreshPromise = null;
            }
        })();
        return refreshPromise;
    }
    async function loadOlder(event) {
        event.preventDefault();
        if (loadingOlder || older.hidden) return;
        loadingOlder = true;
        older.setAttribute('aria-busy', 'true');
        try {
            const response = await fetch(historyURL('before', history.dataset.first), {
                headers: {'X-Chat-History': '1'}, cache: 'no-store',
            });
            if (response.redirected) { location.reload(); return; }
            if (!response.ok) throw new Error('دریافت پیام‌های قدیمی انجام نشد. دوباره تلاش کن.');
            const data = await response.json();
            const oldHeight = history.scrollHeight;
            const oldTop = history.scrollTop;
            mergePage(data.html, true);
            if (data.first_id) history.dataset.first = data.first_id;
            older.hidden = !data.has_more;
            older.href = historyURL('before', history.dataset.first).href;
            updateReceipts(data.read_through);
            history.scrollTop = oldTop + history.scrollHeight - oldHeight;
        } catch (failure) {
            showError(failure.message || 'ارتباط برقرار نشد. دوباره تلاش کن.');
        } finally {
            loadingOlder = false;
            older.removeAttribute('aria-busy');
        }
    }
    function connect() {
        if (!active || !history.dataset.room || (socket && socket.readyState < 2)) return;
        clearTimeout(retry);
        connection('در حال اتصال…');
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        socket = new WebSocket(protocol + '//' + location.host + '/ws/chat/' + history.dataset.room + '/');
        socket.onopen = () => { connection('گفتگوی زنده', true); refresh(); };
        socket.onmessage = refresh;
        socket.onclose = () => {
            connection('در حال اتصال مجدد…');
            if (active) retry = setTimeout(connect, 3000);
        };
    }
    older.addEventListener('click', loadOlder);
    input.addEventListener('input', resize);
    input.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && matchMedia('(min-width: 641px)').matches) {
            event.preventDefault();
            if (input.value.trim() && !sending) form.requestSubmit();
        }
    });
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (sending || !input.value.trim()) return;
        sending = true;
        button.disabled = true;
        error.hidden = true;
        try {
            const url = new URL(location.href);
            url.search = '';
            const response = await fetch(url, {
                method: 'POST', body: new FormData(form), headers: {'X-Chat-Send': '1'},
            });
            if (response.redirected) { location.reload(); return; }
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'ارسال پیام انجام نشد. دوباره تلاش کن.');
            history.dataset.room = data.room_id;
            window.history.replaceState(null, '', data.url);
            form.elements.idempotency_key.value = data.idempotency_key;
            input.value = '';
            resize();
            await refresh();
            history.scrollTop = history.scrollHeight;
            connect();
            input.focus();
        } catch (failure) {
            showError(failure.message || 'ارتباط برقرار نشد. دوباره تلاش کن.');
        } finally {
            sending = false;
            button.disabled = false;
        }
    });
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) refresh();
    });
    resize();
    history.scrollTop = history.scrollHeight;
    if (!history.dataset.room) connection('گفتگوی جدید');
    connect();
    window.addEventListener('pageshow', () => { active = true; connect(); });
    window.addEventListener('pagehide', () => {
        active = false;
        clearTimeout(retry);
        if (socket) { socket.onclose = null; socket.close(); }
    });
})();
