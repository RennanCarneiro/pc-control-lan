// Aplica a preferência antes da renderização para evitar um flash de cor.
(() => {
  let saved = null;
  try { saved = localStorage.getItem('pc-control-theme'); } catch (_) {}
  const systemDark = window.matchMedia &&
    window.matchMedia('(prefers-color-scheme: dark)').matches;
  const theme = saved === 'dark' || saved === 'light'
    ? saved : (systemDark ? 'dark' : 'light');
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')
    .setAttribute('content', theme === 'dark' ? '#111315' : '#f8f8f6');
})();

