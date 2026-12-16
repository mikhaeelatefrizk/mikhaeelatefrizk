// Set the colour before first paint, even when persistent storage is unavailable.
(() => {
  const url = new URL(location.href);
  // Return directly to the gallery. Keep smooth scrolling for in-page links.
  if (url.hash === "#projects") {
    const root = document.documentElement;
    root.classList.add("arriving");
    addEventListener("load", () => {
      requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove("arriving")));
    }, { once: true });
  }
  const incoming = url.searchParams.get("theme");
  const shared = incoming === "dark" || incoming === "light";
  let theme = shared ? incoming : "light";
  try {
    if (shared) localStorage.setItem("mr-theme", theme);
    else if (localStorage.getItem("mr-theme") === "dark") theme = "dark";
  } catch {}
  document.documentElement.dataset.theme = theme;
  const color = document.querySelector('meta[name="theme-color"]');
  if (color) color.content = theme === "dark" ? "#2b2b2f" : "#f3f1ec";
  if (shared) {
    url.searchParams.delete("theme");
    try { history.replaceState(history.state, "", url); } catch {}
  }
})();
