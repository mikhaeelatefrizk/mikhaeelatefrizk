(() => {
  const html = document.documentElement;
  const switches = document.querySelectorAll(".theme-switch");
  function applyTheme(theme) {
    html.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]').content =
      theme === "light" ? "#f3f1ec" : "#2b2b2f";
    for (const link of document.querySelectorAll("a[data-workspace]")) {
      const destination = new URL(link.href);
      destination.searchParams.set("theme", theme);
      link.href = destination.href;
    }
    for (const btn of switches) {
      btn.querySelector("span").textContent = theme;
      btn.setAttribute(
        "aria-label",
        (theme === "light" ? "Light" : "Dark") +
          " theme. Switch to " +
          (theme === "light" ? "dark" : "light") +
          " theme",
      );
      btn.title = btn.getAttribute("aria-label");
    }
  }
  applyTheme(html.dataset.theme);
  window.addEventListener("storage", ({ key, newValue }) => {
    if (key === "mr-theme" && (newValue === "light" || newValue === "dark"))
      applyTheme(newValue);
  });
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    try {
      const saved = localStorage.getItem("mr-theme");
      if (saved === "dark" || saved === "light") applyTheme(saved);
    } catch {}
  });
  switches.forEach((btn) =>
    btn.addEventListener("click", () => {
      html.classList.add("theme-changing");
      applyTheme(html.dataset.theme === "light" ? "dark" : "light");
      requestAnimationFrame(() =>
        requestAnimationFrame(() => html.classList.remove("theme-changing")),
      );
      try {
        localStorage.setItem("mr-theme", html.dataset.theme);
      } catch {}
    }),
  );
  const menu = document.querySelector("#mobile-index");
  const open = document.querySelector("#open-index");
  const close = document.querySelector("#close-index");
  const legacyLayout = !CSS.supports("inset", "0");
  if (legacyLayout) {
    // Older engines lack :has() and let the page scroll behind an open dialog.
    const syncDialog = () => html.classList.toggle(
      "folio-modal-open", Boolean(document.querySelector("dialog[open]")),
    );
    const observer = new MutationObserver(syncDialog);
    document.querySelectorAll("dialog").forEach((dialog) =>
      observer.observe(dialog, { attributes: true, attributeFilter: ["open"] }),
    );
  }
  open.addEventListener("click", () => {
    menu.showModal();
    menu.scrollTop = 0;
    close.focus({ preventScroll: true });
    open.setAttribute("aria-expanded", "true");
  });
  close.addEventListener("click", () => menu.close());
  menu.addEventListener("close", () =>
    open.setAttribute("aria-expanded", "false"),
  );
  menu.addEventListener("click", (e) => {
    const a = e.target.closest("a");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    menu.close();
    if (a.hash)
      requestAnimationFrame(() => {
        const target = document.getElementById(a.hash.slice(1));
        if (target) target.focus({ preventScroll: true });
      });
  });
  menu.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const all = menu.querySelectorAll("a,button");
    if (e.shiftKey && document.activeElement === all[0]) {
      e.preventDefault();
      all[all.length - 1].focus();
    } else if (!e.shiftKey && document.activeElement === all[all.length - 1]) {
      e.preventDefault();
      all[0].focus();
    }
  });
  const wide = matchMedia("(min-width:64rem)");
  function onMediaChange(query, callback) {
    if (query.addEventListener) query.addEventListener("change", callback);
    else query.addListener(callback);
  }
  onMediaChange(wide, () => {
    if (wide.matches && menu.open) menu.close();
  });
  const prefersReduced = matchMedia("(prefers-reduced-motion:reduce)");
  const mark = document.querySelector(".rail-brand");
  const chapters = [...document.querySelectorAll("main>.chapter")];
  const nav = document.querySelectorAll(".rail-links a,.index-page nav a");
  const strip = document.querySelector(".read-progress");
  const hero = document.querySelector(".hero");
  const art = hero.querySelector(".hero-art");
  // Keep the section entrance aligned across rotation without moving a reader
  // who has already scrolled into the cards or opened a dialog.
  const projects = document.getElementById("projects");
  let lastWidth = innerWidth;
  let wasLandscape = innerWidth > innerHeight;
  let atProjectEntry = false;
  let alignUntil = 0;
  function cancelAlignment() {
    alignUntil = 0;
  }
  for (const event of ["pointerdown", "touchstart", "wheel", "keydown", "pagehide"]) {
    window.addEventListener(event, cancelAlignment, { passive: true });
  }
  function trackProjectEntry() {
    const landscape = innerWidth > innerHeight;
    const rotated = landscape !== wasLandscape && innerWidth !== lastWidth;
    wasLandscape = landscape;
    lastWidth = innerWidth;
    if (location.hash !== "#projects" || document.querySelector("dialog[open]")) {
      atProjectEntry = false;
      cancelAlignment();
      return;
    }
    // The toolbar and text can reflow in several frames. Only follow those
    // changes briefly after rotation, stopping immediately on user input.
    const now = performance.now();
    if (rotated && atProjectEntry) alignUntil = now + 400;
    const inset = parseFloat(getComputedStyle(html).scrollPaddingTop) || 0;
    const top = projects.getBoundingClientRect().top;
    // Some early browsers ignore scroll-padding on an incoming fragment link.
    atProjectEntry = Math.abs(top - inset) <= 3 || (legacyLayout && Math.abs(top) <= 3);
    if (!atProjectEntry && now < alignUntil) {
      if (legacyLayout) {
        const prior = html.style.scrollBehavior;
        html.style.scrollBehavior = "auto";
        window.scrollTo(0, window.scrollY + top - inset);
        html.style.scrollBehavior = prior;
      } else projects.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }
  let pending = false;
  function measure() {
    pending = false;
    trackProjectEntry();
    const y = window.scrollY,
      max = Math.max(1, html.scrollHeight - innerHeight);
    const threshold = Math.min(260, innerHeight * 0.36);
    let active;
    for (const chapter of chapters) {
      if (chapter.getBoundingClientRect().top <= threshold) active = chapter.id;
    }
    if (y >= max - 3) active = "contact";
    const progress = Math.min(1, Math.max(0, y / max));
    const h = hero.offsetHeight;
    strip.style.transform = "scaleX(" + progress + ")";
    const past = progress > 0.015;
    mark.classList.toggle("in-view", past);
    mark.tabIndex = past ? 0 : -1;
    mark.setAttribute("aria-hidden", String(!past));
    nav.forEach((a) => {
      if (a.hash === "#" + active) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
    });
    if (!prefersReduced.matches && wide.matches && y < h * 1.2) {
      const r = Math.max(0, Math.min(y / h, 1));
      art.style.transform =
        "translateY(" + r * 8 + "%) scale(" + (1 + r * 0.062) + ")";
    } else art.style.removeProperty("transform");
  }
  function schedule() {
    if (!pending) {
      pending = true;
      requestAnimationFrame(measure);
    }
  }
  window.addEventListener("scroll", schedule, { passive: true });
  window.addEventListener("resize", schedule);
  window.addEventListener("pageshow", schedule);
  onMediaChange(prefersReduced, schedule);
  if (window.ResizeObserver)
    new ResizeObserver(schedule).observe(document.body);
  measure();
  html.classList.add("ready");
  if ("IntersectionObserver" in window && !prefersReduced.matches) {
    const reveals = new IntersectionObserver(
      (entries) =>
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add("entering");
            reveals.unobserve(e.target);
          }
        }),
      { rootMargin: "0px 0px 24px" },
    );
    document
      .querySelectorAll(".chapter-heading,.journey-list li,.film-text")
      .forEach((el) => reveals.observe(el));
  }
  const videos = [...document.querySelectorAll(".film video")];
  videos.forEach((v) => {
    v.addEventListener("play", () => {
      for (const other of videos)
        if (v !== other && !other.paused) other.pause();
    });
    v.addEventListener("error", () => {
      v.closest("figure").querySelector(".play-fallback").hidden = false;
    });
  });
})();

(() => {
  const button = document.getElementById("copy-citation");
  const citation = document.getElementById("review-citation");
  const status = document.getElementById("citation-status");
  if (!button || !citation || !status) return;

  const label = button.textContent;
  let timer;
  let busy = false;
  function reset() {
    clearTimeout(timer);
    button.textContent = label;
    delete button.dataset.done;
    status.textContent = "";
  }
  button.hidden = false;
  button.setAttribute("aria-live", "polite");
  button.addEventListener("click", async () => {
    if (busy) return;
    busy = true;
    reset();
    try {
      await navigator.clipboard.writeText(citation.textContent.trim());
      button.textContent = "Citation copied";
      button.dataset.done = "true";
      timer = setTimeout(reset, 2200);
    } catch {
      status.textContent =
        "Clipboard unavailable. Select the citation below and choose Copy.";
      if (document.activeElement === button) {
        const selection = window.getSelection();
        if (selection) selection.selectAllChildren(citation);
      }
    } finally {
      busy = false;
    }
  });
})();

(() => {
  const gallery = document.querySelector(".pj-gallery");
  if (!gallery) return;
  const grid = gallery.querySelector(".pj-grid");
  const filters = gallery.querySelector(".pj-filters");
  const buttons = [...filters.querySelectorAll("button")];
  const cards = [...grid.querySelectorAll(".pj-card")];
  const status = gallery.querySelector(".pj-status");
  const matches = (card, category) =>
    category === "all" || category === card.dataset.kind;

  if (new Set(cards.map((card) => card.dataset.kind)).size > 1) {
    filters.hidden = false;
    for (const button of buttons) {
      const category = button.dataset.filter;
      const count = cards.filter((card) => matches(card, category)).length;
      button.querySelector("span").textContent = count;
      button.addEventListener("click", () => {
        if (button.getAttribute("aria-pressed") === "true") return;
        for (const item of buttons)
          item.setAttribute("aria-pressed", String(item === button));
        for (const card of cards) card.hidden = !matches(card, category);
        status.textContent =
          count === 1 ? "1 project shown" : count + " projects shown";
        grid.classList.remove("pj-updated");
        requestAnimationFrame(() => grid.classList.add("pj-updated"));
      });
    }
  }

  // Without modal support the cards remain direct links to the repositories.
  if (!window.HTMLDialogElement || !HTMLDialogElement.prototype.showModal) return;
  for (const card of cards) {
    const link = card.querySelector("a[data-sheet]");
    const dialog = document.getElementById(link.dataset.sheet);
    if (!dialog) continue;
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.textContent = link.textContent;
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-controls", dialog.id);
    trigger.setAttribute("aria-label", link.textContent + " — read project");
    link.replaceWith(trigger);
    card.querySelector(".pj-cue").textContent = "Read project";
    if (card.classList.contains("pj-featured")) {
      const preview = dialog.querySelector(".pj-diagram").cloneNode(true);
      preview.setAttribute("aria-hidden", "true");
      card.append(preview);
    }

    const close = dialog.querySelector(".pj-close");
    const film = dialog.querySelector('a[href^="#repo-film-"]');
    const actions = [...dialog.querySelectorAll("button, a[href]")];
    let leavingForFilm = false;
    trigger.addEventListener("click", () => {
      if (dialog.open) return;
      leavingForFilm = false;
      dialog.showModal();
      dialog.scrollTop = 0;
      close.focus({ preventScroll: true });
    });
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener("keydown", (event) => {
      if (event.key !== "Tab") return;
      const first = actions[0];
      const last = actions[actions.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });
    dialog.addEventListener("close", () => {
      if (
        !dialog.open &&
        !leavingForFilm &&
        trigger.isConnected &&
        !card.hidden
      ) {
        trigger.focus({ preventScroll: true });
      }
    });
    film.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
        return;
      const player = document.getElementById(film.hash.slice(1));
      if (!player) return;
      leavingForFilm = true;
      dialog.close();
      // Preserve native fragment history and the browser's reduced-motion behavior.
      requestAnimationFrame(() => player.focus({ preventScroll: true }));
    });
  }
})();
