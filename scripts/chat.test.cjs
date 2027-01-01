const assert = require('node:assert/strict');
const fs = require('node:fs');
const {test} = require('node:test');
const {JSDOM} = require('jsdom');
const script = fs.readFileSync('static/js/chat.js', 'utf8');

function message(id, {date = true, own = false, day = '2027-01-01'} = {}) {
    return `<div data-message="${id}" data-day="${day}">${date ? '<div class="chat-date">Date</div>' : ''}
        <div class="${own ? 'chat-message-own' : 'chat-message-peer'}"><p>Message ${id}</p>
        ${own ? '<span class="chat-tick" title="ارسال شد">✓</span>' : ''}</div></div>`;
}
const page = (html = '', first = null, last = null, more = false, read = null) => ({
    html, first_id: first, last_id: last, has_more: more, read_through: read,
});
const ack = {room_id: '1', url: '/messages/1/', idempotency_key: 'next-key', message_id: '2'};
const response = (data, ok = true) => ({ok, redirected: false, json: async () => data});

function composer(respond, {html = message('1', {own: true}), first = '1', last = '1', older = false, room = '1'} = {}) {
    const dom = new JSDOM(`<!doctype html><div data-chat-connection></div>
        <div id="chat-history" data-first="${first}" data-last="${last}" ${room ? `data-room="${room}"` : ''}>
        <a data-chat-older href="?before=${first}" ${older ? '' : 'hidden'}>Older</a>${html}</div>
        <form data-chat-form><input name="idempotency_key" value="original-key">
        <textarea name="body">Hello</textarea><button type="submit">Send</button>
        <p data-chat-error hidden></p><span data-chat-count></span></form>`, {
        url: 'http://localhost/messages/1/', runScripts: 'outside-only', pretendToBeVisual: true,
    });
    const w = dom.window;
    const requests = [];
    const sockets = [];
    w.WebSocket = class {
        constructor() { this.readyState = 0; sockets.push(this); }
        close() {}
    };
    w.fetch = async (url, options) => {
        const request = {url: new URL(String(url)), options};
        requests.push(request);
        return respond(request, requests.length);
    };
    w.eval(script);
    const form = w.document.querySelector('form');
    const history = w.document.querySelector('#chat-history');
    async function settle(predicate) {
        for (let i = 0; i < 100; i++) {
            await new Promise(resolve => setImmediate(resolve));
            if (predicate()) return;
        }
        throw new Error('UI did not settle');
    }
    return {
        w, requests, history, form,
        key: form.elements.idempotency_key, input: form.elements.body,
        error: form.querySelector('[data-chat-error]'),
        ids: () => [...history.querySelectorAll('[data-message]')].map(node => node.dataset.message),
        refresh: () => sockets[0].onmessage(),
        async submit() {
            form.dispatchEvent(new w.Event('submit', {cancelable: true}));
            await settle(() => !form.querySelector('button').disabled);
        },
        async loadOlder() {
            const older = history.querySelector('[data-chat-older]');
            older.dispatchEvent(new w.MouseEvent('click', {cancelable: true}));
            await settle(() => !older.hasAttribute('aria-busy'));
        },
        close: () => w.close(),
    };
}

test('lost send response reuses key; success appends without replacing loaded messages', async t => {
    let posts = 0;
    const chat = composer(request => {
        if (request.options.method === 'POST') {
            if (++posts === 1) throw new Error('Connection lost after save');
            return response(ack);
        }
        return response(page(message('2'), '2', '2'));
    });
    t.after(chat.close);
    const original = chat.history.querySelector('[data-message="1"]');
    await chat.submit();
    assert.equal(chat.key.value, 'original-key');
    assert.equal(chat.input.value, 'Hello');
    assert.equal(chat.error.hidden, false);
    await chat.submit();
    assert.deepEqual(chat.requests.filter(r => r.options.method === 'POST')
        .map(r => r.options.body.get('idempotency_key')), ['original-key', 'original-key']);
    assert.equal(chat.key.value, 'next-key');
    assert.equal(chat.input.value, '');
    assert.deepEqual(chat.ids(), ['1', '2']);
    assert.equal(chat.history.querySelector('[data-message="1"]'), original);
    assert.equal(chat.history.querySelectorAll('.chat-date').length, 1);
});

test('validation error keeps draft and key without requesting history', async t => {
    const chat = composer(() => response({error: 'Invalid message'}, false));
    t.after(chat.close);
    await chat.submit();
    assert.equal(chat.key.value, 'original-key');
    assert.equal(chat.input.value, 'Hello');
    assert.equal(chat.error.textContent, 'Invalid message');
    assert.equal(chat.requests.length, 1);
});

test('refresh follows every cursor page and preserves existing DOM', async t => {
    const pages = [page(message('2') + message('3', {date: false}), '2', '3', true),
        page(message('4'), '4', '4')];
    const chat = composer(() => response(pages.shift()));
    t.after(chat.close);
    const original = chat.history.querySelector('[data-message="1"]');
    await chat.refresh();
    assert.deepEqual(chat.requests.map(r => r.url.searchParams.get('after')), ['1', '3']);
    assert.deepEqual(chat.ids(), ['1', '2', '3', '4']);
    assert.equal(chat.history.querySelector('[data-message="1"]'), original);
    assert.equal(chat.history.dataset.last, '4');
    assert.equal(chat.history.querySelectorAll('.chat-date').length, 1);
});

test('receipt-only refresh updates tick without replacing or repeating messages', async t => {
    const chat = composer(() => response(page('', null, null, false, '1')));
    t.after(chat.close);
    const original = chat.history.querySelector('[data-message="1"]');
    await chat.refresh();
    assert.deepEqual(chat.ids(), ['1']);
    assert.equal(chat.history.querySelector('[data-message="1"]'), original);
    assert.equal(original.querySelector('.chat-tick').title, 'خوانده شد');
    assert.equal(original.querySelector('.chat-tick').textContent, '✓✓');
    assert.equal(chat.history.dataset.last, '1');
});

test('older page prepends, preserves newer messages and scroll position', async t => {
    const chat = composer(() => response(page(message('1') + message('2', {date: false}), '1', '2')), {
        html: message('51') + message('52', {date: false}), first: '51', last: '52', older: true,
    });
    t.after(chat.close);
    Object.defineProperty(chat.history, 'scrollHeight', {get: () => chat.ids().length * 100});
    chat.history.scrollTop = 20;
    const original = chat.history.querySelector('[data-message="51"]');
    await chat.loadOlder();
    assert.equal(chat.requests[0].url.searchParams.get('before'), '51');
    assert.deepEqual(chat.ids(), ['1', '2', '51', '52']);
    assert.equal(chat.history.querySelector('[data-message="51"]'), original);
    assert.equal(chat.history.dataset.last, '52');
    assert.equal(chat.history.dataset.first, '1');
    assert.equal(chat.history.scrollTop, 220);
    assert.equal(chat.history.querySelector('[data-chat-older]').hidden, true);
    assert.equal(chat.history.querySelectorAll('.chat-date').length, 1);
});

test('overlapping notifications serialize refreshes and keep the latest cursor', async t => {
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    let calls = 0;
    const chat = composer(async () => {
        if (++calls === 1) await pending;
        return response(page(message(String(calls + 1)), String(calls + 1), String(calls + 1)));
    });
    t.after(chat.close);
    const first = chat.refresh();
    const second = chat.refresh();
    assert.equal(chat.requests.length, 1);
    release();
    await Promise.all([first, second]);
    assert.deepEqual(chat.requests.map(r => r.url.searchParams.get('after')), ['1', '2']);
    assert.deepEqual(chat.ids(), ['1', '2', '3']);
});

test('failed history request keeps cursor so retry cannot skip messages', async t => {
    let calls = 0;
    const chat = composer(() => {
        if (++calls === 1) throw new Error('offline');
        return response(page(message('2'), '2', '2'));
    });
    t.after(chat.close);
    await chat.refresh();
    assert.equal(chat.history.dataset.last, '1');
    await chat.refresh();
    assert.deepEqual(chat.requests.map(r => r.url.searchParams.get('after')), ['1', '1']);
    assert.deepEqual(chat.ids(), ['1', '2']);
});

test('overlapping pages do not duplicate messages or date separators', async t => {
    const chat = composer(() => response(page(message('1') + message('2'), '1', '2')));
    t.after(chat.close);
    await chat.refresh();
    assert.deepEqual(chat.ids(), ['1', '2']);
    assert.equal(chat.history.querySelectorAll('.chat-date').length, 1);
});

test('first send creates a room and fetches its messages from cursor zero', async t => {
    const chat = composer(request => request.options.method === 'POST' ? response(ack) :
        response(page(message('2'), '2', '2')), {
        html: '<div class="chat-empty-room">Empty</div>', first: '0', last: '0', room: '',
    });
    t.after(chat.close);
    await chat.submit();
    assert.equal(chat.requests[1].url.searchParams.get('after'), '0');
    assert.deepEqual(chat.ids(), ['2']);
    assert.equal(chat.history.querySelector('.chat-empty-room'), null);
    assert.equal(chat.history.dataset.first, '2');
    assert.equal(chat.history.dataset.last, '2');
});
