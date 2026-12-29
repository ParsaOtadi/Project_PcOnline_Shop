(() => {
  const types = ['success', 'error', 'warning', 'info'];
  window.notify = (text, type = 'info', options = {}) => {
    const level = types.includes(type) ? type : 'info';
    const defaults = { duration: 4500, gravity: 'top', position: 'left', close: true, stopOnFocus: true };
    if (typeof window.Toastify !== 'function') return;
    window.Toastify({ ...defaults, ...options, text: String(text), escapeMarkup: true, className: `toast-${level}`, ariaLive: level === 'error' ? 'assertive' : 'polite' }).showToast();
  };
  document.querySelectorAll('[data-toast]').forEach((item) => {
    if (typeof window.Toastify !== 'function') return;
    window.notify(item.textContent.trim(), item.dataset.toast);
    item.remove();
  });
})();
