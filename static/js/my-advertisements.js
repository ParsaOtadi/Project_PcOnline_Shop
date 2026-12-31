function initializeAdvertisementDelete() {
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
        event.preventDefault();
        if (!dialog.open || !form.hasAttribute('action') || confirm.disabled) {
            return;
        }
        window.advertisementActions.submitMutation(form);
    });

    dialog.addEventListener('close', () => {
        form.removeAttribute('action');
        title.textContent = '';
        confirm.disabled = false;
    });
}

initializeAdvertisementDelete();
document.addEventListener('advertisement-list-updated', initializeAdvertisementDelete);
window.addEventListener('pageshow', () => {
    const dialog = document.querySelector('[data-ad-delete-dialog]');
    if (dialog?.open) dialog.close();
});
