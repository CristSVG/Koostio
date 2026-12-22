// The server reads the "theme" cookie and renders data-theme, so pages never flash.
(() => {
  const root = document.documentElement;
  const button = document.querySelector(".theme-toggle");
  const frame = document.querySelector("iframe[data-themed]");
  const device = matchMedia("(prefers-color-scheme: dark)");

  const saved = () => document.cookie.match(/(?:^|; )theme=(light|dark)(?:;|$)/)?.[1];
  const isDark = () => (root.dataset.theme ?? (device.matches ? "dark" : "light")) === "dark";

  const label = () => {
    const text = isDark() ? "Vaihda vaaleaan tilaan" : "Vaihda tummaan tilaan";
    button.setAttribute("aria-label", text);
    button.title = text;
  };

  const apply = (theme) => {
    root.dataset.theme = theme;
    label();
    if (!frame) return;
    // replace() keeps the extra load out of the back button's history.
    const src = new URL(frame.src);
    src.searchParams.set("theme", theme);
    frame.contentWindow.location.replace(src.href);
  };

  button.addEventListener("click", () => {
    const theme = isDark() ? "light" : "dark";
    document.cookie = `theme=${theme}; path=/; max-age=31536000; samesite=lax`;
    apply(theme);
  });
  device.addEventListener("change", label);

  // A page restored by the back button may predate a change made on another page.
  addEventListener("pageshow", () => {
    const theme = saved();
    if (theme && theme !== root.dataset.theme) apply(theme);
  });

  label();
  button.hidden = false;
})();
