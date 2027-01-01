(() => {
    const history = document.querySelector('#chat-history');
    const form = document.querySelector('[data-chat-form]');
    if (!history || !form) return;
    const input = form.elements.body;
    const button = form.querySelector('[type="submit"]');
    const error = form.querySelector('[data-chat-error]');
    const status = document.querySelector('[data-chat-connection]');
    const count = form.querySelector('[data-chat-count]');
    let socket;
    let retry;
    let revision = 0;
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
    async function refresh() {
        if (document.hidden) return;
        const current = ++revision;
        try {
            const response = await fetch(location.href, {headers: {'X-Chat-History': '1'}});
            if (response.redirected) return location.reload();
            if (!response.ok) return;
            const html = await response.text();
            if (current !== revision) return;
            const nearEnd = history.scrollHeight - history.scrollTop - history.clientHeight < 80;
            if (history.innerHTML !== html) history.innerHTML = html;
            if (nearEnd) history.scrollTop = history.scrollHeight;
        } catch { connection('در حال اتصال مجدد…'); }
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
        ++revision;
        try {
            const response = await fetch(location.href, {method: 'POST', body: new FormData(form)});
            const page = new DOMParser().parseFromString(await response.text(), 'text/html');
            const updated = page.querySelector('#chat-history');
            const failure = page.querySelector('[data-chat-error]:not([hidden])');
            if (failure) throw new Error(failure.textContent);
            if (!response.ok || !updated) throw new Error('ارسال پیام انجام نشد. دوباره تلاش کن.');
            ++revision;
            history.innerHTML = updated.innerHTML;
            history.dataset.room = updated.dataset.room;
            window.history.replaceState(null, '', response.url);
            input.value = '';
            resize();
            history.scrollTop = history.scrollHeight;
            connect();
            input.focus();
        } catch (failure) {
            error.textContent = failure.message || 'ارتباط برقرار نشد. دوباره تلاش کن.';
            error.hidden = false;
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
