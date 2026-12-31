const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

function setup(value = '', hasCode = true) {
  const events = {};
  let submit;
  let requests = 0;
  const form = {
    addEventListener(name, callback) { if (name === 'submit') submit = callback; },
    requestSubmit() {
      let prevented = false;
      submit({ preventDefault() { prevented = true; } });
      if (!prevented) requests++;
    },
  };
  const input = {
    value, form,
    addEventListener(name, callback) { events[name] = callback; },
  };
  vm.runInNewContext(fs.readFileSync('static/js/otp.js', 'utf8'), {
    window: { addEventListener() {} },
    document: {
      querySelector(selector) {
        return hasCode && selector === 'input[autocomplete="one-time-code"]' ? input : null;
      },
    },
  });
  return {
    input, form, events,
    get requests() { return requests; },
    type(value, event = {}) { input.value = value; events.input(event); },
  };
}

test('submits once when the fifth digit is entered', () => {
  const page = setup();
  for (const value of ['', '0', '01', '012', '0123']) page.type(value);
  assert.equal(page.requests, 0);
  page.type('01234');
  assert.equal(page.requests, 1);
  page.type('01234');
  page.form.requestSubmit();
  assert.equal(page.requests, 1);
});

test('supports pasting, autofill, Persian and Arabic digits with leading zero', () => {
  for (const value of ['01234', '۰۱۲۳۴', '٠١٢٣٤', '۰1٢۳4']) {
    const page = setup();
    page.type(value);
    assert.equal(page.input.value, '01234');
    assert.equal(page.requests, 1);
  }
});

test('does not submit incomplete, invalid or composing input', () => {
  const page = setup();
  for (const value of ['1234', '123456', '12a34', ' 1234']) page.type(value);
  page.type('01234', { isComposing: true });
  assert.equal(page.requests, 0);
  page.events.compositionend({});
  assert.equal(page.requests, 1);
});

test('a returned wrong code waits for an edit and allows correction', () => {
  const page = setup('99999');
  assert.equal(page.requests, 0);
  page.type('9999');
  assert.equal(page.requests, 0);
  page.type('99998');
  assert.equal(page.requests, 1);
});

test('phone and signup forms have no automatic submission', () => {
  const page = setup('', false);
  assert.equal(page.requests, 0);
  assert.deepEqual(page.events, {});
});
