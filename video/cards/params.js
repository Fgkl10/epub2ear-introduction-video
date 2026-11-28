// Cards take their timings from the URL (?a=8.8&b=10.6 ...), so they follow the narration when it changes.
// Every [data-at="a"] element gets --at: <a>s; a number in data-at is used as is; "a+0.4" adds an offset.
document.body.classList.add('hold');
(() => {
  const q = new URLSearchParams(location.search);
  const val = (expr) => expr.split('+').reduce((s, p) => s + (isNaN(+p) ? +(q.get(p) || 0) : +p), 0);
  document.querySelectorAll('[data-at]').forEach(el => el.style.setProperty('--at', val(el.dataset.at) + 's'));
  document.querySelectorAll('[data-text]').forEach(el => { if (q.get(el.dataset.text)) el.textContent = q.get(el.dataset.text); });
})();
