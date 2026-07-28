/* Tema claro/escuro persistido + helpers compartilhados. */
(function () {
  const KEY = "osc-theme";
  const saved = localStorage.getItem(KEY);
  const prefDark = window.matchMedia &&
    window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initial = saved || (prefDark ? "dark" : "light");
  document.documentElement.setAttribute("data-theme", initial);

  window.OSC = window.OSC || {};

  window.OSC.toggleTheme = function () {
    const cur = document.documentElement.getAttribute("data-theme");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(KEY, next);
    document.dispatchEvent(new CustomEvent("themechange", { detail: next }));
  };

  window.OSC.theme = () => document.documentElement.getAttribute("data-theme");

  // lê uma custom property do tema atual (para passar cores ao Chart.js)
  window.OSC.cssVar = (name) =>
    getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // formata número com sinal e cor
  window.OSC.pct = (v, nd = 2) =>
    (v == null || isNaN(v)) ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(nd)}%`;

  window.OSC.setupThemeButton = function (btn) {
    if (!btn) return;
    const paint = () => { btn.textContent = window.OSC.theme() === "dark" ? "☀︎" : "☾"; };
    btn.addEventListener("click", window.OSC.toggleTheme);
    document.addEventListener("themechange", paint);
    paint();
  };
})();
