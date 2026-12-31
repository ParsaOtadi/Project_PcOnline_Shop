(() => {
    document.querySelector('[data-contact-chat]')?.addEventListener('click', () => {
        window.notify('فعلا در دسترس نیست');
    });

    const copy = document.querySelector('[data-copy-phone]');
    const number = document.querySelector('[data-contact-number]');
    if (!copy || !number) return;

    let resetTimer;
    copy.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(number.textContent.trim());
            window.clearTimeout(resetTimer);
            copy.setAttribute('data-copied', '');
            copy.setAttribute('aria-label', 'شماره کپی شد');
            copy.title = 'شماره کپی شد';
            window.notify?.('شماره تماس کپی شد.', 'success');
            resetTimer = window.setTimeout(() => {
                copy.removeAttribute('data-copied');
                copy.setAttribute('aria-label', 'کپی شماره تماس');
                copy.title = 'کپی شماره تماس';
            }, 2000);
        } catch {
            const selection = window.getSelection();
            const range = document.createRange();
            range.selectNodeContents(number);
            selection.removeAllRanges();
            selection.addRange(range);
            window.notify?.('شماره را انتخاب کردیم؛ می‌توانید آن را کپی کنید.', 'warning');
        }
    });
})();
