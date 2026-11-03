(() => {
  "use strict";
  const key = "elden-ring-color-theme";
  const valid = (value) => ["black", "navy", "original"].includes(value);
  let theme = "navy";
  try {
    const saved = window.localStorage.getItem(key);
    if (valid(saved)) theme = saved;
  } catch {}
  const apply = (value) => {
    document.documentElement.dataset.theme = value;
    const colors = { black: "#090909", navy: "#080e1b", original: "#10120f" };
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", colors[value]);
  };
  apply(theme);
  document.addEventListener("DOMContentLoaded", () => {
    const select = document.querySelector("#theme-select");
    select.value = theme;
    select.addEventListener("change", () => {
      if (!valid(select.value)) return;
      theme = select.value;
      apply(theme);
      try { window.localStorage.setItem(key, theme); } catch {}
    });
    window.addEventListener("storage", (event) => {
      if (event.key !== key) return;
      theme = valid(event.newValue) ? event.newValue : "navy";
      select.value = theme;
      apply(theme);
    });
  });
})();
