(() => {
  const dialog = document.querySelector('[data-logout-dialog]');
  if (!dialog) return;
  const logoutUrl = new URL(dialog.dataset.logoutUrl, window.location.href);
  let pendingForm = null;
  let confirmedForm = null;

  const isLogout = (url) => {
    const target = new URL(url, window.location.href);
    return target.origin === logoutUrl.origin && target.pathname === logoutUrl.pathname;
  };
  const askToLogout = (form) => {
    pendingForm = form;
    if (!dialog.open) dialog.showModal();
  };

  // Intercept submissions as well as links, so mouse and keyboard actions agree.
  document.addEventListener('submit', (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !isLogout(form.action)) return;
    if (form === confirmedForm) return;
    event.preventDefault();
    askToLogout(form);
  });
  document.addEventListener('click', (event) => {
    const link = event.target.closest('a[href]');
    if (!link || !isLogout(link.href)) return;
    event.preventDefault();
    askToLogout(document.querySelector('[data-logout-form]'));
  });
  dialog.querySelectorAll('[data-logout-cancel]').forEach((button) => {
    button.addEventListener('click', () => { pendingForm = null; dialog.close(); });
  });
  dialog.addEventListener('cancel', () => { pendingForm = null; });
  dialog.querySelector('[data-logout-confirm]').addEventListener('click', () => {
    const form = pendingForm;
    if (!form) return;
    pendingForm = null;
    dialog.close();
    confirmedForm = form;
    try { form.requestSubmit(); } finally { confirmedForm = null; }
  });
})();
