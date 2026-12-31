(() => {
    const reportDialog = document.querySelector('[data-report-dialog]');
    if (reportDialog) {
        const reportOpen = document.querySelector('[data-report-open]');
        const reportForm = reportDialog.querySelector('[data-report-form]');
        reportOpen.addEventListener('click', () => reportDialog.showModal());
        reportDialog.querySelectorAll('[data-report-close]').forEach(button => {
            button.addEventListener('click', () => reportDialog.close());
        });
        reportDialog.addEventListener('click', event => {
            if (event.target === reportDialog) reportDialog.close();
        });
        if (reportForm) {
            const description = reportForm.elements.description;
            const hint = reportForm.querySelector('[data-report-description-hint]');
            const submit = reportForm.querySelector('[type="submit"]');
            const error = reportForm.querySelector('[data-report-error]');
            const updateRequirement = () => {
                description.required = reportForm.elements.reason.value === 'other';
                hint.textContent = description.required ? '(الزامی)' : '(اختیاری)';
            };
            reportForm.addEventListener('change', updateRequirement);
            updateRequirement();
            reportForm.addEventListener('submit', async (event) => {
                event.preventDefault();
                if (submit.disabled) return;
                submit.disabled = true;
                error.hidden = true;
                try {
                    const response = await fetch(reportForm.action, {
                        method: 'POST',
                        headers: { Accept: 'application/json' },
                        body: new FormData(reportForm),
                    });
                    const result = await response.json();
                    if (!response.ok) throw new Error(result.message);
                    reportDialog.close();
                    reportOpen.remove();
                    document.querySelector('[data-report-status]').hidden = false;
                    reportDialog.remove();
                    window.notify?.(result.message, result.created ? 'success' : 'info');
                } catch (failure) {
                    error.textContent = failure instanceof SyntaxError || failure instanceof TypeError
                        ? 'ارسال گزارش ناموفق بود. لطفاً دوباره تلاش کنید.' : failure.message;
                    error.hidden = false;
                } finally {
                    submit.disabled = false;
                }
            });
        }
        if (reportDialog.hasAttribute('data-report-auto-open')) reportDialog.showModal();
    }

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
