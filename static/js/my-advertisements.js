(() => {
    const dialog = document.querySelector('[data-ad-delete-dialog]');
    if (!dialog) return;

    const form = dialog.querySelector('[data-ad-delete-form]');
    const title = dialog.querySelector('[data-ad-delete-preview]');
    const confirm = dialog.querySelector('[data-ad-delete-confirm]');

    document.querySelectorAll('[data-ad-delete-url]').forEach(button => {
        button.addEventListener('click', () => {
            form.action = button.dataset.adDeleteUrl;
            title.textContent = button.dataset.adDeleteTitle;
            confirm.disabled = false;
            dialog.showModal();
        });
    });

    dialog.querySelectorAll('[data-ad-delete-cancel]').forEach(button => {
        button.addEventListener('click', () => dialog.close());
    });

    form.addEventListener('submit', event => {
        if (!dialog.open || !form.hasAttribute('action') || confirm.disabled) {
            event.preventDefault();
            return;
        }
        confirm.disabled = true;
    });

    dialog.addEventListener('close', () => {
        form.removeAttribute('action');
        title.textContent = '';
        confirm.disabled = false;
    });
    window.addEventListener('pageshow', () => {
        if (dialog.open) dialog.close();
        confirm.disabled = false;
    });
})();
