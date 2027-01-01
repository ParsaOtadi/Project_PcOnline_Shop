(() => {
    const badges = document.querySelectorAll('[data-chat-unread]');
    if (!badges.length) return;
    let socket;
    let retry;
    let active = true;
    let revision = 0;
    async function refresh() {
        const current = ++revision;
        try {
            const response = await fetch(badges[0].dataset.url, {cache: 'no-store'});
            if (!response.ok || response.redirected) return;
            const data = await response.json();
            if (current !== revision) return;
            badges.forEach(badge => {
                badge.textContent = data.count.toLocaleString('fa-IR');
                badge.hidden = data.count === 0;
                badge.setAttribute('aria-label', data.count + ' پیام خوانده‌نشده');
            });
            window.dispatchEvent(new Event('chat:updated'));
        } catch { /* Reconnecting and returning to the page refresh the count. */ }
    }
    function connect() {
        if (!active || (socket && socket.readyState < 2)) return;
        clearTimeout(retry);
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        socket = new WebSocket(protocol + '//' + location.host + '/ws/chat/notifications/');
        socket.onopen = refresh;
        socket.onmessage = refresh;
        socket.onclose = () => { if (active) retry = setTimeout(connect, 3000); };
    }
    connect();
    window.addEventListener('pageshow', () => { active = true; refresh(); connect(); });
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) { refresh(); connect(); }
    });
    window.addEventListener('pagehide', () => {
        active = false;
        clearTimeout(retry);
        if (socket) { socket.onclose = null; socket.close(); }
    });
})();
