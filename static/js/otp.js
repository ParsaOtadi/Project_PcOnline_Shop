let resetOtpSubmission = () => {};
window.addEventListener('pageshow', () => resetOtpSubmission());

function initializeOtp() {
  resetOtpSubmission = () => {};
  const codeInput = document.querySelector('input[autocomplete="one-time-code"]');
  if (codeInput) {
    const form = codeInput.form;
    const entry = document.querySelector('[data-otp-entry]');
    const cells = entry ? [...entry.querySelectorAll('.otp-cells span')] : [];
    let submitting = false;
    const renderCode = () => {
      const active = Math.min(codeInput.selectionStart ?? codeInput.value.length, 4);
      cells.forEach((cell, index) => {
        const digit = codeInput.value[index] || '';
        cell.textContent = digit;
        cell.classList.toggle('is-filled', Boolean(digit));
        cell.classList.toggle('is-active', index === active);
      });
    };
    const submitCode = (event) => {
      if (event.isComposing || submitting) return;
      codeInput.value = codeInput.value.replace(/[۰-۹٠-٩]/g, (digit) =>
        String(digit.charCodeAt(0) - (digit >= '۰' ? 0x06F0 : 0x0660)));
      renderCode();
      if (/^[0-9]{5}$/.test(codeInput.value)) form.requestSubmit();
    };
    codeInput.addEventListener('input', submitCode);
    codeInput.addEventListener('compositionend', submitCode);
    codeInput.addEventListener('change', submitCode);
    if (entry) {
      entry.classList.add('is-enhanced');
      codeInput.addEventListener('focus', renderCode);
      codeInput.addEventListener('keyup', renderCode);
      codeInput.addEventListener('click', (event) => {
        const index = cells.findIndex((cell) => event.clientX <= cell.getBoundingClientRect().right);
        const position = Math.min(index < 0 ? 4 : index, codeInput.value.length);
        codeInput.setSelectionRange(position, Math.min(position + 1, codeInput.value.length));
        renderCode();
      });
      renderCode();
    }
    form.addEventListener('submit', (event) => {
      if (submitting) event.preventDefault();
      else submitting = true;
    });
    resetOtpSubmission = () => { submitting = false; };
    form.addEventListener('login-request-failed', resetOtpSubmission);
  }

  const timer = document.querySelector('[data-otp-expires]');
  if (timer) {
    const resend = document.querySelector('[data-resend]');
    const expires = Number(timer.dataset.otpExpires) * 1000;
    const tick = () => {
      const seconds = Math.max(0, Math.ceil((expires - Date.now()) / 1000));
      timer.textContent = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
      resend.disabled = seconds > 0;
      return seconds;
    };
    if (tick() > 0) {
      const interval = setInterval(() => { if (!timer.isConnected || !tick()) clearInterval(interval); }, 250);
    }
  }
}

initializeOtp();

if (document.querySelector('[data-ajax-login]')) {
  let submitting = false;
  document.addEventListener('submit', async (event) => {
    const form = event.target;
    const panel = form.closest('[data-ajax-login]');
    if (!panel || event.defaultPrevented) return;
    event.preventDefault();
    if (submitting) {
      form.dispatchEvent(new Event('login-request-failed'));
      return;
    }
    const body = new FormData(form, event.submitter);
    const buttons = [...panel.querySelectorAll('button[type="submit"]')];
    const disabled = buttons.map(button => button.disabled);
    submitting = true;
    let navigating = false;
    buttons.forEach(button => { button.disabled = true; });
    panel.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(form.getAttribute('action') || window.location.href, { method: 'POST', body, headers: { 'X-Login-Ajax': '1' }, cache: 'no-store' });
      if (!response.ok) throw new Error('درخواست انجام نشد. لطفاً دوباره تلاش کنید.');
      if (response.headers.get('Content-Type')?.includes('application/json')) {
        const result = await response.json();
        navigating = true;
        window.location.replace(result.redirect);
        return;
      }
      const result = new DOMParser().parseFromString(await response.text(), 'text/html');
      const replacement = result.querySelector('[data-ajax-login]');
      if (!replacement) {
        navigating = true;
        window.location.replace(response.url);
        return;
      }
      panel.replaceWith(replacement);
      if (response.url !== window.location.href) history.replaceState(null, '', response.url);
      window.lucide?.createIcons();
      initializeOtp();
      result.querySelectorAll('[data-toast]').forEach(message => window.notify?.(message.textContent.trim(), message.dataset.toast));
      replacement.querySelector('input:not([type="hidden"])')?.focus({ preventScroll: true });
    } catch (error) {
      form.dispatchEvent(new Event('login-request-failed'));
      window.notify?.(error.message, 'error');
    } finally {
      if (!navigating) {
        submitting = false;
        panel.removeAttribute('aria-busy');
        buttons.forEach((button, index) => { button.disabled = disabled[index]; });
      }
    }
  });
}
