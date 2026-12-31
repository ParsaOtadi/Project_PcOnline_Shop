(() => {
    let pending = false;
    let navigation = null;
    let deferredHistory = false;
    const listSelector = '[data-ajax-list]';
    const favoriteSelector = '[data-ajax-favorite]';

    function renderMessages(page) {
        page.querySelectorAll('[data-toast]').forEach(message => {
            window.notify?.(message.textContent.trim(), message.dataset.toast);
        });
    }

    async function loadPage(url, options = {}) {
        const response = await fetch(url, { cache: 'no-store', ...options });
        if (!response.ok) throw new Error('درخواست انجام نشد. لطفاً دوباره تلاش کنید.');
        const page = new DOMParser().parseFromString(await response.text(), 'text/html');
        return { page, url: response.url };
    }

    function replaceList(page) {
        const current = document.querySelector(listSelector);
        const next = page.querySelector(listSelector);
        if (!current || !next) return false;
        current.replaceWith(next);
        window.lucide?.createIcons();
        document.dispatchEvent(new Event('advertisement-list-updated'));
        return true;
    }

    async function navigateList(url, push = true) {
        if (pending) return;
        navigation?.abort();
        const controller = new AbortController();
        navigation = controller;
        const current = document.querySelector(listSelector);
        current.setAttribute('aria-busy', 'true');
        try {
            const result = await loadPage(url, { signal: controller.signal });
            if (controller.signal.aborted) return;
            if (!replaceList(result.page)) {
                window.location.assign(result.url);
                return;
            }
            if (push && result.url !== window.location.href) history.pushState(null, '', result.url);
            renderMessages(result.page);
        } catch (error) {
            if (error.name === 'AbortError') return;
            if (!push) window.location.reload();
            else window.notify?.(error.message, 'error');
        } finally {
            if (navigation === controller) {
                navigation = null;
                current.removeAttribute('aria-busy');
            }
        }
    }

    async function submitMutation(form) {
        if (pending || navigation) return false;
        const list = form.closest(listSelector);
        const initialUrl = window.location.href;
        const button = form.querySelector('[type="submit"]');
        const body = new FormData(form);
        const hadFocus = document.activeElement === button;
        pending = true;
        button.disabled = true;
        try {
            const result = await loadPage(form.getAttribute('action') || window.location.href, { method: 'POST', body });
            if (list) {
                form.closest('dialog[open]')?.close();
                if (!replaceList(result.page)) {
                    window.location.assign(result.url);
                    return false;
                }
                if (window.location.href === initialUrl && result.url !== initialUrl) history.replaceState(null, '', result.url);
            } else {
                const replacement = result.page.querySelector(favoriteSelector);
                if (!replacement) throw new Error('به‌روزرسانی آگهی انجام نشد.');
                form.replaceWith(replacement);
                window.lucide?.createIcons();
                if (hadFocus) replacement.querySelector('[type="submit"]').focus({ preventScroll: true });
            }
            renderMessages(result.page);
            return true;
        } catch (error) {
            window.notify?.(error.message, 'error');
            return false;
        } finally {
            button.disabled = false;
            pending = false;
            if (deferredHistory) {
                deferredHistory = false;
                navigateList(window.location.href, false);
            }
        }
    }

    document.addEventListener('submit', event => {
        const form = event.target;
        if (event.defaultPrevented || !(form instanceof HTMLFormElement)) return;
        if (form.matches(favoriteSelector)) {
            event.preventDefault();
            submitMutation(form);
        } else if (form.matches('[data-ajax-list] .listing-controls')) {
            event.preventDefault();
            const url = new URL(form.action);
            url.search = new URLSearchParams(new FormData(form));
            navigateList(url);
        }
    });

    document.addEventListener('click', event => {
        const link = event.target.closest('[data-ajax-list] :is([data-ajax-pagination] a, .listing-reset, [data-ajax-list-link])');
        if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigateList(link.href);
    });

    window.addEventListener('popstate', () => {
        if (!document.querySelector(listSelector)) return;
        if (pending) deferredHistory = true;
        else navigateList(window.location.href, false);
    });

    window.advertisementActions = { submitMutation };
})();
