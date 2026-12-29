const themeButton = document.querySelector('[data-theme-toggle]');
function renderTheme() {
  const dark = document.documentElement.dataset.theme === 'dark';
  themeButton?.setAttribute('aria-label', dark ? 'تغییر به تم روشن' : 'تغییر به تم تاریک');
  themeButton?.setAttribute('aria-pressed', String(!dark));
  document.querySelector('[data-sun]')?.classList.toggle('hidden', !dark);
  document.querySelector('[data-moon]')?.classList.toggle('hidden', dark);
}
themeButton?.addEventListener('click', () => {
  const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem('pc-theme', theme); } catch (_) {}
  renderTheme();
});
renderTheme();
window.lucide?.createIcons();
