(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const root = document.documentElement;
  function applyTheme(value) {
    root.dataset.theme = value;
    document.querySelector('meta[name="theme-color"]').content = value === "dark" ? "#2b2b2f" : "#f3f1ec";
    el("theme").textContent = value === "dark" ? "Light theme" : "Dark theme";
    el("back").href = "/?theme=" + value + "#research";
    el("uncertain").href = "/sources.html?theme=" + value;
    el("influence").href = "/influence.html?theme=" + value;
    el("notebook").href = "/review.html?theme=" + value;
  }
  applyTheme(root.dataset.theme);
  el("theme").hidden = false;
  el("theme").onclick = () => {
    const value = root.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(value);
    try { localStorage.setItem("mr-theme", value); } catch {}
  };

  const methods = ["DL", "REML", "PM"];
  const intervals = [
    ["normal", "Normal", "ci_lo", "ci_hi"],
    ["hk", "HK", "hk_lo", "hk_hi"],
    ["mkh", "Modified HK", "mkh_lo", "mkh_hi"]
  ];
  const controls = ["contrast", "paired-r", "tabibnia"].map(el);
  const publicPage = "https://mikhaeelwahba.vercel.app/estimates.html";
  const key = (contrast, r, status, method) => [contrast, r, status, method].join("|");
  const fits = new Map();
  // Keep one scale across selections so changing a filter never stretches an interval.
  let left = -0.25;
  let right = 0.25;
  function index(data) {
    if (!data || typeof data.revision !== "string" || !/^[a-f0-9]{40}$/.test(data.revision) ||
        !Array.isArray(data.rows) || data.rows.length !== 96) return false;
    for (const row of data.rows) {
      if (!row) return false;
      const { kircanski_contrast: contrast, paired_r: r, tabibnia, method, studies, contrasts, g, tau2 } = row;
      const shared = contrast === "all_three";
      const id = key(contrast, r, tabibnia, method);
      if (fits.has(id) || !methods.includes(method) || ![0, 0.25, 0.5, 0.75].includes(r) ||
          !Array.from(controls[0].options).some(option => option.value === contrast) ||
          !["included", "omitted"].includes(tabibnia) || studies !== (tabibnia === "included" ? 6 : 5) ||
          contrasts !== studies + (shared ? 2 : 0) || !Number.isFinite(g) || !Number.isFinite(tau2) ||
          tau2 < 0 || (shared ? row.q !== null : !Number.isFinite(row.q) || row.q < 0)) return false;
      for (const [kind, , low, high] of intervals) {
        const lo = row[low], hi = row[high];
        if (shared && kind !== "normal") {
          if (lo !== null || hi !== null) return false;
          continue;
        }
        if (!Number.isFinite(lo) || !Number.isFinite(hi) || lo > g || hi < g) return false;
        left = Math.min(left, Math.floor(lo * 4) / 4);
        right = Math.max(right, Math.ceil(hi * 4) / 4);
      }
      fits.set(id, row);
    }
    return Number.isFinite(right - left);
  }

  function node(tag, text, name) {
    const item = document.createElement(tag);
    if (name) item.className = name;
    if (text !== undefined) item.textContent = text;
    return item;
  }
  function rounded(value) {
    const text = value !== 0 && Math.abs(value) < 0.0005 ? value.toExponential(2) : value.toFixed(3);
    return text.replace(/^-/, "−");
  }
  function graphic(lo, mean, hi) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    const x = n => (100 * (n - left) / (right - left)) + "%";
    function draw(tag, name, attrs) {
      const shape = document.createElementNS(ns, tag);
      shape.setAttribute("class", name);
      for (const [key, value] of Object.entries(attrs)) shape.setAttribute(key, value);
      svg.append(shape);
    }
    draw("line", "rail", { x1: "0%", x2: "100%", y1: "50%", y2: "50%" });
    draw("line", "zero", { x1: x(0), x2: x(0), y1: "0%", y2: "100%" });
    draw("line", "range", { x1: x(lo), x2: x(hi), y1: "50%", y2: "50%" });
    for (const end of [lo, hi]) draw("line", "end", { x1: x(end), x2: x(end), y1: "30%", y2: "70%" });
    draw("circle", "mean", { cx: x(mean), cy: "50%", r: 5 });
    return svg;
  }
  function interval(row, [kind, label, low, high]) {
    const lo = row[low], hi = row[high];
    const zero = lo <= 0 && hi >= 0;
    const item = node("li");
    item.dataset.interval = kind;
    item.dataset.lo = lo;
    item.dataset.hi = hi;
    item.dataset.zero = zero;
    item.append(node("strong", label), graphic(lo, row.g, hi),
      node("span", rounded(lo) + " to " + rounded(hi), "bounds"),
      node("span", zero ? "Includes zero" : "Excludes zero", "crossing"));
    return item;
  }
  function exactValues(row, shown) {
    const group = node("div");
    group.dataset.method = row.method;
    const list = node("dl");
    function add(name, field) {
      const value = node("dd", String(row[field]));
      value.dataset.field = field;
      list.append(node("dt", name), value);
    }
    add("Pooled g", "g");
    add("Variance τ²", "tau2");
    if (row.q !== null) add("HK multiplier q", "q");
    for (const [, label, low, high] of shown) {
      add(label + " lower", low);
      add(label + " upper", high);
    }
    group.append(node("h3", row.method), list);
    return group;
  }
  function render() {
    const [comparison, correlation, study] = controls;
    const rows = methods.map(method => fits.get(key(comparison.value, correlation.value, study.value, method)));
    const shared = comparison.value === "all_three";
    const shown = shared ? intervals.slice(0, 1) : intervals;
    const { studies, contrasts } = rows[0];
    const fragment = "#view=" + [data.revision, comparison.selectedOptions[0].dataset.view,
      correlation.value, study.value].join("/");
    el("view-url").value = publicPage + fragment;
    el("shared").hidden = !shared;
    if (shared) comparison.setAttribute("aria-describedby", "shared");
    else comparison.removeAttribute("aria-describedby");
    el("summary").textContent = studies + " studies · " + contrasts + " contrasts · " +
      (shared ? "Normal intervals only" : "Normal, HK and modified HK");
    // The counts alone may be unchanged when switching two single comparisons.
    el("summary").append(node("span", ". " + comparison.selectedOptions[0].text +
      ", r = " + correlation.value + ", Tabibnia " + study.value + ". " +
      rows.map(row => row.method + " mean " + rounded(row.g)).join(", "), "spoken"));
    el("chart").replaceChildren();
    el("values").replaceChildren();
    for (const row of rows) {
      const group = node("section");
      group.dataset.method = row.method;
      const heading = node("h3", row.method);
      heading.id = "heading-" + row.method;
      group.setAttribute("aria-labelledby", heading.id);
      const label = node("div", undefined, "estimate");
      label.append(heading, node("span", "g = " + rounded(row.g)), node("span", "τ² = " + rounded(row.tau2)));
      const list = node("ul");
      list.setAttribute("role", "list");
      for (const choice of shown) list.append(interval(row, choice));
      group.append(label, list);
      el("chart").append(group);
      el("values").append(exactValues(row, shown));
    }
    return fragment;
  }

  function defaults() {
    for (const control of controls) {
      const initial = Array.from(control.options).findIndex(option => option.defaultSelected);
      control.selectedIndex = Math.max(initial, 0);
    }
  }
  function replaceFragment(fragment) {
    if (location.hash === fragment) return;
    const next = new URL(location.href);
    next.hash = fragment;
    try { history.replaceState(history.state, "", next); }
    catch { location.replace(fragment || "#"); }
  }
  function changeView() {
    el("view-warning").hidden = true;
    replaceFragment(render());
  }
  function restoreView() {
    const hash = location.hash;
    if (hash !== "#view" && !hash.startsWith("#view=")) return false;
    const warning = el("view-warning");
    const parts = hash.slice(6).split("/");
    const [revision, slug, r, study] = parts;
    const option = Array.from(controls[0].options).find(item => item.dataset.view === slug);
    // Match complete keys literally. Numeric coercion could turn a missing r into zero.
    if (parts.length !== 4 || revision !== data.revision || !option ||
        !fits.has(key(option.value, r, study, "DL"))) {
      defaults();
      warning.textContent = (/^[a-f0-9]{40}$/.test(revision) && revision !== data.revision
        ? "This link uses a different source revision."
        : "This view link is incomplete or invalid.") +
        " Showing the default settings for the current revision instead.";
      warning.hidden = false;
      replaceFragment("");
    } else {
      warning.hidden = true;
      controls[0].value = option.value;
      controls[1].value = r;
      controls[2].value = study;
    }
    render();
    return true;
  }

  const data = window.reviewEstimates;
  if (!index(data)) {
    el("error").hidden = false;
    return;
  }
  const base = "https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/" + data.revision + "/";
  el("csv").href = base + "meta-analysis/estimator_intervals_v1.csv";
  el("methods").href = base + "meta-analysis/README.md#compare-estimators-and-confidence-intervals";
  el("kircanski").href = base + "docs/methodology-deep-dive.md#what-the-kircanski-comparisons-measure";
  el("revision").textContent = data.revision;
  el("scale").textContent = "Fixed scale from " + String(left).replace("-", "−") + " to +" + right + ".";
  for (const control of controls) control.addEventListener("change", changeView);
  el("reset").onclick = () => {
    defaults();
    changeView();
  };
  el("select-link").onclick = () => {
    const field = el("view-url");
    field.focus();
    field.select();
  };
  if (!restoreView()) {
    defaults();
    render();
  }
  addEventListener("hashchange", restoreView);
  el("results").hidden = false;
  el("sources").hidden = false;
})();
