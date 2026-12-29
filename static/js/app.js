const themeButtons = document.querySelectorAll('[data-theme-toggle]');
function renderTheme() {
  const dark = document.documentElement.dataset.theme === 'dark';
  themeButtons.forEach((button) => {
    button.setAttribute('aria-label', dark ? 'تغییر به تم روشن' : 'تغییر به تم تاریک');
    button.setAttribute('aria-pressed', String(!dark));
    button.querySelector('[data-sun]')?.classList.toggle('hidden', !dark);
    button.querySelector('[data-moon]')?.classList.toggle('hidden', dark);
    const label = button.querySelector('[data-theme-label]');
    if (label) label.textContent = dark ? 'حالت روشن' : 'حالت تاریک';
  });
}
themeButtons.forEach((button) => button.addEventListener('click', () => {
  const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem('pc-theme', theme); } catch (_) {}
  renderTheme();
}));
renderTheme();
window.lucide?.createIcons();

(() => {
  const toggle = document.querySelector('[data-menu-toggle]');
  const menu = document.querySelector('[data-mobile-menu]');
  const backdrop = document.querySelector('[data-menu-backdrop]');
  const nav = toggle?.closest('nav');
  const brand = nav?.querySelector('a');
  if (!toggle || !menu || !backdrop || !nav || !brand) return;
  let isOpen = false;
  let previousOverflow = '';
  let backgroundState = [];
  const sizeDrawer = () => {
    menu.style.setProperty('--mobile-menu-width', `${Math.min(320, Math.max(0, brand.getBoundingClientRect().left - 16))}px`);
  };
  const setOpen = (open, restoreFocus = false) => {
    if (open === isOpen) return;
    isOpen = open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'بستن منو' : 'باز کردن منو');
    menu.inert = !open;
    menu.setAttribute('aria-hidden', String(!open));
    menu.classList.toggle('is-open', open);
    backdrop.classList.toggle('is-open', open);
    if (open) {
      sizeDrawer();
      previousOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      const header = nav.closest('header');
      backgroundState = [nav, ...Array.from(document.body.children).filter((element) => element !== header && element.tagName !== 'SCRIPT' && element.tagName !== 'DIALOG')].map((element) => [element, element.inert]);
      backgroundState.forEach(([element]) => { element.inert = true; });
      menu.querySelector('[data-menu-close]').focus({ preventScroll: true });
    } else {
      document.body.style.overflow = previousOverflow;
      backgroundState.forEach(([element, inert]) => { element.inert = inert; });
      backgroundState = [];
      if (restoreFocus) toggle.focus({ preventScroll: true });
    }
  };
  toggle.addEventListener('click', () => setOpen(!isOpen));
  backdrop.addEventListener('click', () => setOpen(false, true));
  menu.addEventListener('click', (event) => {
    if (event.target.closest('a, [data-menu-close]')) setOpen(false, true);
  });
  document.addEventListener('keydown', (event) => {
    if (!isOpen) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      setOpen(false, true);
    }
    if (event.key === 'Tab') {
      const items = Array.from(menu.querySelectorAll('a[href], button:not([disabled])'));
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault(); last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault(); first.focus();
      }
    }
  });
  window.addEventListener('resize', () => { if (isOpen) sizeDrawer(); });
  window.matchMedia('(min-width: 1024px)').addEventListener('change', (event) => {
    if (event.matches) setOpen(false);
  });
})();

(() => {
  const header = document.querySelector('.site-header');
  if (!header) return;
  const updateHeader = () => header.classList.toggle('is-scrolled', window.scrollY > 16);
  window.addEventListener('scroll', updateHeader, { passive: true });
  window.addEventListener('pageshow', updateHeader);
  updateHeader();
})();
