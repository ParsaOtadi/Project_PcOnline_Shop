const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

test('Django messages map to safe toast options and JavaScript exposes all levels', () => {
  const calls = [];
  const element = { textContent: '<script>unsafe</script>', dataset: { toast: 'error' }, remove() { this.removed = true; } };
  const window = { Toastify: (options) => ({ showToast: () => calls.push(options) }) };
  vm.runInNewContext(fs.readFileSync('static/js/toast.js', 'utf8'), { window, document: { querySelectorAll: () => [element] } });
  assert.equal(element.removed, true);
  assert.equal(calls[0].className, 'toast-error');
  assert.equal(calls[0].escapeMarkup, true);
  for (const type of ['success', 'error', 'warning', 'info']) {
    window.notify('sample', type, { duration: 2000, position: 'right' });
    assert.equal(calls.at(-1).className, `toast-${type}`);
    assert.equal(calls.at(-1).duration, 2000);
    assert.equal(calls.at(-1).position, 'right');
  }
});
