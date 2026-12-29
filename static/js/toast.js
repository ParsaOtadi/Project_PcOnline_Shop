(() => {
  const types = {
    success: { title: 'انجام شد', icon: '<path d="m9 12 2 2 4-4"/><circle cx="12" cy="12" r="9"/>' },
    error: { title: 'خطایی رخ داد', icon: '<path d="m9 9 6 6m0-6-6 6"/><circle cx="12" cy="12" r="9"/>' },
    warning: { title: 'توجه کنید', icon: '<path d="m10.3 4-8 14a2 2 0 0 0 1.7 3h16a2 2 0 0 0 1.7-3l-8-14a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4m0 4h.01"/>' },
    info: { title: 'اطلاع‌رسانی', icon: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/>' },
  };

  window.notify = (text, type = 'info', options = {}) => {
    if (typeof window.Toastify !== 'function') return;
    const level = Object.hasOwn(types, type) ? type : 'info';
    const content = document.createElement('div');
    content.className = 'toast-content';
    content.innerHTML = `<span class="toast-icon" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${types[level].icon}</svg></span><div class="toast-copy"><strong class="toast-title"></strong><p class="toast-message" dir="auto"></p></div>`;
    content.querySelector('.toast-title').textContent = types[level].title;
    content.querySelector('.toast-message').textContent = String(text);

    const requestedDuration = Number(options.duration ?? 4500);
    const duration = Number.isFinite(requestedDuration) ? requestedDuration : 4500;
    const toast = window.Toastify({
      ...options,
      text: String(text), node: content, escapeMarkup: true,
      className: `toast-${level}`, gravity: options.gravity ?? 'bottom',
      position: options.position ?? 'right', duration: -1, close: false, stopOnFocus: false,
      ariaLive: level === 'error' ? 'assertive' : 'polite',
    });
    toast.showToast();
    const element = toast.toastElement;
    element.setAttribute('dir', 'rtl');
    element.setAttribute('aria-atomic', 'true');

    // One clock drives dismissal and the progress bar, including hover/keyboard pauses.
    let remaining = duration;
    let startedAt;
    let timer;
    let dismissed = false;
    let hovered = false;
    let focused = false;
    const originalHide = toast.hideToast.bind(toast);
    toast.hideToast = () => {
      if (dismissed) return;
      dismissed = true;
      window.clearTimeout(timer);
      element.classList.add('toast-leaving');
      element.style.setProperty('--toast-play-state', 'paused');
      originalHide();
    };

    if (options.close !== false) {
      const close = document.createElement('button');
      close.type = 'button';
      close.className = 'toast-close';
      close.setAttribute('aria-label', 'بستن اعلان');
      close.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6"/></svg>';
      close.addEventListener('click', (event) => { event.stopPropagation(); toast.hideToast(); });
      element.appendChild(close);
    }

    if (duration > 0) {
      const progress = document.createElement('span');
      progress.className = 'toast-progress';
      progress.setAttribute('aria-hidden', 'true');
      element.style.setProperty('--toast-duration', `${duration}ms`);
      element.appendChild(progress);
      const resume = () => {
        if (dismissed || hovered || focused) return;
        startedAt = performance.now();
        element.style.setProperty('--toast-play-state', 'running');
        timer = window.setTimeout(() => toast.hideToast(), remaining);
      };
      const pause = () => {
        window.clearTimeout(timer);
        if (startedAt !== undefined) remaining = Math.max(0, remaining - (performance.now() - startedAt));
        startedAt = undefined;
        element.style.setProperty('--toast-play-state', 'paused');
      };
      if (options.stopOnFocus !== false) {
        element.addEventListener('mouseenter', () => { hovered = true; pause(); });
        element.addEventListener('mouseleave', () => { hovered = false; resume(); });
        element.addEventListener('focusin', () => { focused = true; pause(); });
        element.addEventListener('focusout', (event) => {
          if (element.contains(event.relatedTarget)) return;
          focused = false;
          resume();
        });
      }
      resume();
    }
    return toast;
  };

  // Reflow the stack when wrapping or font metrics change.
  window.addEventListener('resize', () => window.Toastify?.reposition());
  document.fonts?.ready.then(() => window.Toastify?.reposition());

  document.querySelectorAll('[data-toast]').forEach((item) => {
    if (typeof window.Toastify !== 'function') return;
    window.notify(item.textContent.trim(), item.dataset.toast);
    item.remove();
  });
})();
