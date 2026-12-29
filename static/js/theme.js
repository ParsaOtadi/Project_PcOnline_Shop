(() => {
  let theme = 'dark';
  try { theme = localStorage.getItem('pc-theme') === 'light' ? 'light' : 'dark'; } catch (_) {}
  document.documentElement.dataset.theme = theme;
})();
