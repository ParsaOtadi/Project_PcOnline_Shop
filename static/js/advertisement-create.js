(() => {
    const input = document.querySelector('[data-ad-price]');
    if (!input) return;

    const digits = /[0-9۰-۹٠-٩]/g;

    function formatPrice() {
        const cursor = input.selectionStart;
        const digitsBeforeCursor = (input.value.slice(0, cursor).match(digits) || []).length;
        const value = input.value.replace(/[,٬]/g, '');
        if (value && !/^[0-9۰-۹٠-٩]+$/.test(value)) {
            input.setCustomValidity('قیمت را به صورت عدد صحیح وارد کنید.');
            return;
        }

        input.setCustomValidity('');
        const persian = value.replace(digits, digit => {
            const code = digit.charCodeAt(0);
            const number = code >= 0x06F0 ? code - 0x06F0 : code >= 0x0660 ? code - 0x0660 : code - 48;
            return String.fromCharCode(0x06F0 + number);
        });
        input.value = persian.replace(/([۰-۹])(?=(?:[۰-۹]{3})+$)/g, '$1٬');

        let position = 0;
        let count = 0;
        while (position < input.value.length && count < digitsBeforeCursor) {
            if (input.value[position] !== '٬') count++;
            position++;
        }
        input.setSelectionRange(position, position);
    }

    input.addEventListener('input', formatPrice);
    formatPrice();
})();

(() => {
    const input = document.querySelector('[data-ad-images]');
    const preview = document.querySelector('[data-image-preview]');
    const status = document.querySelector('[data-image-status]');
    if (!input || !preview || !status) return;

    const maxImages = 6;
    const limitMessage = 'حداکثر ۶ تصویر برای هر آگهی مجاز است. برای افزودن عکس جدید، یکی از تصاویر را حذف کنید.';
    const maxSize = 5 * 1024 * 1024;
    const number = new Intl.NumberFormat('fa-IR');
    const removedInput = document.querySelector('[data-removed-images]');
    const removedIds = new Set(removedInput?.value.split(',').filter(Boolean) || []);
    let existing = Array.from(preview.querySelectorAll('[data-existing-image]'), image => ({
        id: image.dataset.existingImage, url: image.src, name: image.alt,
    }));
    let files = Array.from(input.files);
    let urls = [];

    function syncInput() {
        const selection = new DataTransfer();
        files.forEach(file => selection.items.add(file));
        input.files = selection.files;
    }

    function renderImages(message = '') {
        urls.forEach(url => URL.revokeObjectURL(url));
        urls = [];
        preview.replaceChildren();

        const total = existing.length + files.length;
        input.setCustomValidity(total ? '' : 'حداقل یک تصویر انتخاب کنید.');
        const count = total ? number.format(total) + ' از ۶ تصویر انتخاب شده است.' : '';
        status.textContent = [count, message].filter(Boolean).join(' ');

        [...existing, ...files].forEach((file, index) => {
            const url = file.url || URL.createObjectURL(file);
            if (!file.url) urls.push(url);
            const item = document.createElement('figure');
            item.className = 'relative aspect-[4/3] overflow-hidden rounded-xl border border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-950';
            const image = document.createElement('img');
            image.src = url;
            image.alt = file.name;
            image.className = 'size-full object-cover';
            item.append(image);

            const remove = document.createElement('button');
            remove.type = 'button';
            remove.dataset.removeImage = String(index);
            remove.setAttribute('aria-label', 'حذف تصویر ' + number.format(index + 1));
            remove.title = 'حذف تصویر';
            remove.className = 'absolute top-2 left-2 grid size-9 cursor-pointer place-items-center rounded-xl bg-slate-950/75 text-2xl leading-none text-white shadow-sm transition hover:scale-105 hover:bg-rose-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-400';
            remove.textContent = '×';
            item.append(remove);

            if (index === 0) {
                const badge = document.createElement('span');
                badge.className = 'absolute bottom-2 right-2 rounded-lg bg-slate-950/80 px-2 py-1 text-xs text-white';
                badge.textContent = 'تصویر اصلی';
                item.append(badge);
            }
            preview.append(item);
        });
    }

    input.addEventListener('click', event => {
        if (existing.length + files.length < maxImages) return;
        event.preventDefault();
        window.notify?.(limitMessage, 'error');
    });

    input.addEventListener('change', () => {
        const incoming = Array.from(input.files);
        const selected = new Set(files.map(file => [file.name, file.size, file.lastModified].join('|')));
        const additions = incoming.filter(file => {
            const key = [file.name, file.size, file.lastModified].join('|');
            if (selected.has(key)) return false;
            selected.add(key);
            return true;
        });

        let error = '';
        if (existing.length + files.length + additions.length > maxImages) {
            error = limitMessage;
            window.notify?.(limitMessage, 'error');
        } else if (additions.some(file => file.size > maxSize)) {
            error = 'حجم هر تصویر باید حداکثر ۵ مگابایت باشد.';
        } else if (additions.some(file => !/\.(jpe?g|png|webp)$/i.test(file.name))) {
            error = 'فرمت تصاویر باید JPG، PNG یا WEBP باشد.';
        } else {
            files = files.concat(additions);
        }

        syncInput();
        renderImages(error);
    });

    preview.addEventListener('click', event => {
        const remove = event.target.closest('[data-remove-image]');
        if (!remove) return;
        const index = Number(remove.dataset.removeImage);
        if (index < existing.length) {
            removedIds.add(existing[index].id);
            existing.splice(index, 1);
            removedInput.value = Array.from(removedIds).join(',');
        } else {
            files.splice(index - existing.length, 1);
        }
        syncInput();
        renderImages();
        input.focus();
    });

    input.addEventListener('invalid', () => {
        if (!existing.length && !files.length) status.textContent = 'حداقل یک تصویر انتخاب کنید.';
    });

    renderImages();
})();

(() => {
    const category = document.querySelector('#id_category');
    const groups = document.querySelectorAll('[data-preset-category]');
    const placeholder = document.querySelector('[data-preset-placeholder]');
    const list = document.querySelector('[data-specification-list]');
    const composer = document.querySelector('[data-custom-composer]');
    if (!category || !placeholder || !list || !composer) return;

    function showCategorySpecifications() {
        let hasSelectedGroup = false;
        groups.forEach(group => {
            const active = group.dataset.presetCategory === category.value;
            group.hidden = !active;
            group.querySelectorAll('input').forEach(input => {
                input.disabled = !active;
            });
            if (active) hasSelectedGroup = true;
        });
        placeholder.hidden = hasSelectedGroup;
        list.hidden = !hasSelectedGroup;
        composer.hidden = !hasSelectedGroup;
    }

    category.addEventListener('change', showCategorySpecifications);
    showCategorySpecifications();
})();

(() => {
    const section = document.querySelector('[data-custom-specifications]');
    if (!section) return;
    const rows = section.querySelector('[data-custom-specification-rows]');
    const template = section.querySelector('[data-custom-specification-template]');
    const add = section.querySelector('[data-add-specification]');
    const draftName = section.querySelector('[data-custom-draft-name]');
    const draftValue = section.querySelector('[data-custom-draft-value]');
    const composer = section.querySelector('[data-custom-composer]');
    const total = section.querySelector('input[name="specifications-TOTAL_FORMS"]');
    const max = Number(section.querySelector('input[name="specifications-MAX_NUM_FORMS"]').value);
    const status = section.querySelector('[data-custom-specification-status]');

    function updateRows() {
        const allRows = rows.querySelectorAll('[data-custom-specification-row]');
        allRows.forEach((row, index) => {
            row.querySelectorAll('[name], [id], [for], [aria-describedby]').forEach(element => {
                for (const attr of ['name', 'id', 'for', 'aria-describedby']) {
                    if (element.hasAttribute(attr)) {
                        element.setAttribute(attr, element.getAttribute(attr).replace(/specifications-(?:\d+|__prefix__)-/g, 'specifications-' + index + '-'));
                    }
                }
            });
        });
        total.value = allRows.length;
        add.disabled = allRows.length >= max;
        draftName.disabled = add.disabled;
        draftValue.disabled = add.disabled;
    }

    function addSpecification() {
        if (add.disabled || composer.hidden) return false;
        const name = draftName.value.trim();
        const value = draftValue.value.trim();
        if (!name || !value) {
            status.textContent = 'نام و مقدار مشخصه را وارد کنید.';
            (name ? draftValue : draftName).focus();
            return false;
        }

        const fragment = template.content.cloneNode(true);
        const row = fragment.querySelector('[data-custom-specification-row]');
        row.querySelector('input[name$="-name"]').value = name;
        row.querySelector('input[name$="-value"]').value = value;
        row.classList.add('custom-specification-added');
        rows.append(fragment);
        draftName.value = '';
        draftValue.value = '';
        updateRows();
        window.lucide?.createIcons();
        status.textContent = add.disabled
            ? 'مشخصه اضافه شد. حداکثر تعداد مشخصات دلخواه تکمیل شد.'
            : 'مشخصه به لیست بالا اضافه شد.';
        if (!add.disabled) draftName.focus();
        return true;
    }

    add.addEventListener('click', addSpecification);
    for (const draft of [draftName, draftValue]) {
        draft.addEventListener('keydown', event => {
            if (event.key === 'Enter') {
                event.preventDefault();
                addSpecification();
            }
        });
        draft.addEventListener('input', () => {
            status.textContent = '';
        });
    }

    rows.addEventListener('click', event => {
        const remove = event.target.closest('[data-remove-specification]');
        if (!remove) return;
        remove.closest('[data-custom-specification-row]').remove();
        updateRows();
        status.textContent = 'مشخصه حذف شد.';
        draftName.focus();
    });

    section.closest('form').addEventListener('submit', event => {
        if (composer.hidden || (!draftName.value.trim() && !draftValue.value.trim())) return;
        if (!addSpecification()) event.preventDefault();
    });

    updateRows();
    if (add.disabled) status.textContent = 'حداکثر تعداد مشخصات دلخواه اضافه شده است.';
})();

(() => {
    const form = document.querySelector('[data-ad-form]');
    const dialog = form?.querySelector('[data-ad-confirm-dialog]');
    if (!form || !dialog) return;

    const submit = form.querySelector('[data-ad-submit]');
    const title = form.querySelector('#id_title');
    const previewTitle = dialog.querySelector('[data-ad-confirm-title]');
    const confirm = dialog.querySelector('[data-ad-confirm-submit]');
    const errorPanel = form.querySelector('[data-ad-ajax-errors]');
    let confirmed = false;
    let submitting = false;

    const phone = form.querySelector('[data-contact-phone]');
    const chat = form.querySelector('[data-contact-chat]');
    const disclosure = form.querySelector('[data-phone-disclosure]');
    const contactError = form.querySelector('[data-contact-error]');
    function syncContact() {
        const invalid = !phone.checked && !chat.checked;
        disclosure.hidden = !phone.checked;
        contactError.textContent = invalid ? 'حداقل یک روش ارتباط را انتخاب کنید.' : '';
        phone.setAttribute('aria-invalid', String(invalid));
        chat.setAttribute('aria-invalid', String(invalid));
        return !invalid;
    }
    phone.addEventListener('change', syncContact);
    chat.addEventListener('change', syncContact);
    syncContact();

    async function saveAdvertisement() {
        submitting = true;
        submit.disabled = true;
        errorPanel.hidden = true;
        let saved = false;
        try {
            const response = await fetch(form.action, {
                method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' },
            });
            const result = await response.json();
            if (response.ok && result.redirect) {
                saved = true;
                window.location.replace(result.redirect);
                return;
            }
            if (!result.errors?.length) throw new Error('ذخیره آگهی انجام نشد.');
            const list = errorPanel.querySelector('ul');
            list.replaceChildren();
            result.errors.forEach(error => {
                const item = document.createElement('li');
                item.textContent = error.label ? `${error.label}: ${error.message}` : error.message;
                list.append(item);
            });
            errorPanel.hidden = false;
            errorPanel.focus();
        } catch {
            window.notify?.('ذخیره آگهی انجام نشد. لطفاً دوباره تلاش کنید.', 'error');
        } finally {
            if (!saved) {
                submitting = false;
                submit.disabled = false;
            }
        }
    }

    form.addEventListener('submit', event => {
        if (event.defaultPrevented) return;
        if (!syncContact()) {
            event.preventDefault();
            phone.focus();
            return;
        }
        if (submitting) {
            event.preventDefault();
            return;
        }
        if (confirmed) {
            event.preventDefault();
            saveAdvertisement();
            return;
        }

        event.preventDefault();
        previewTitle.textContent = title.value.trim();
        if (!dialog.open) dialog.showModal();
    });

    dialog.querySelectorAll('[data-ad-confirm-cancel]').forEach(button => {
        button.addEventListener('click', () => dialog.close());
    });

    confirm.addEventListener('click', () => {
        if (!dialog.open || submitting) return;
        dialog.close();
        confirmed = true;
        try {
            form.requestSubmit(submit);
        } finally {
            confirmed = false;
        }
    });

    // A restored page should allow a new submission after back navigation.
    window.addEventListener('pageshow', () => {
        submitting = false;
        submit.disabled = false;
    });
})();
