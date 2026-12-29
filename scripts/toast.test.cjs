const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

function setup() {
  const calls = [];
  const timers = new Map();
  let now = 0;
  let nextTimer = 0;
  const makeElement = () => ({
    children: [], attributes: {}, events: {}, styles: {}, textContent: '',
    setAttribute(key, value) { this.attributes[key] = value; },
    appendChild(child) { this.children.push(child); },
    addEventListener(name, callback) { this.events[name] = callback; },
    contains(child) { return this.children.includes(child); },
    querySelector(selector) { return this.parts[selector]; },
    parts: { '.toast-title': {}, '.toast-message': {} },
    classList: { add() {} },
    get style() { return { setProperty: (key, value) => { this.styles[key] = value; } }; },
  });
  const source = { textContent: '<script>unsafe</script>', dataset: { toast: 'error' }, remove() { this.removed = true; } };
  const window = {
    addEventListener() {},
    setTimeout(callback, delay) { const id = ++nextTimer; timers.set(id, { callback, delay }); return id; },
    clearTimeout(id) { timers.delete(id); },
    Toastify(options) {
      const toast = { options, toastElement: makeElement(), showToast() { calls.push(this); }, hideToast() { this.hidden = true; } };
      return toast;
    },
  };
  vm.runInNewContext(fs.readFileSync('static/js/toast.js', 'utf8'), {
    window, performance: { now: () => now },
    document: { createElement: makeElement, querySelectorAll: () => [source] },
  });
  return { window, calls, timers, source, tick(value) { now += value; } };
}

test('messages use safe text, RTL, severity and bottom-right placement', () => {
  const { window, calls, source } = setup();
  assert.equal(source.removed, true);
  assert.equal(calls[0].options.className, 'toast-error');
  assert.equal(calls[0].options.node.parts['.toast-message'].textContent, '<script>unsafe</script>');
  assert.equal(calls[0].options.ariaLive, 'assertive');
  for (const type of ['success', 'error', 'warning', 'info', 'unknown', '__proto__']) {
    const toast = window.notify('sample', type);
    assert.equal(toast.options.className, `toast-${['success', 'error', 'warning', 'info'].includes(type) ? type : 'info'}`);
    assert.equal(toast.options.escapeMarkup, true);
    assert.equal(toast.options.gravity, 'bottom');
    assert.equal(toast.options.position, 'right');
    assert.equal(toast.toastElement.attributes.dir, 'rtl');
  }
});

test('progress and dismissal pause together and resume for the remaining duration', () => {
  const { window, timers, tick } = setup();
  const toast = window.notify('sample', 'success', { duration: 2000 });
  const el = toast.toastElement;
  assert.equal(el.styles['--toast-duration'], '2000ms');
  tick(700);
  el.events.mouseenter();
  assert.equal(el.styles['--toast-play-state'], 'paused');
  el.events.focusin();
  el.events.mouseleave();
  assert.equal(el.styles['--toast-play-state'], 'paused');
  tick(1000);
  el.events.focusout({ relatedTarget: null });
  assert.equal(el.styles['--toast-play-state'], 'running');
  const timer = [...timers.values()].at(-1);
  assert.equal(timer.delay, 1300);
  timer.callback();
  assert.equal(toast.hidden, true);
});

test('manual close clears the timer; persistent messages have no progress bar', () => {
  const { window, timers } = setup();
  const toast = window.notify('sample', 'info');
  const timerCount = timers.size;
  toast.toastElement.children[0].events.click({ stopPropagation() {} });
  assert.equal(toast.hidden, true);
  assert.equal(timers.size, timerCount - 1);
  const persistent = window.notify('sample', 'warning', { duration: -1, close: false });
  assert.equal(persistent.toastElement.children.length, 0);
  assert.equal(persistent.toastElement.styles['--toast-duration'], undefined);
});
