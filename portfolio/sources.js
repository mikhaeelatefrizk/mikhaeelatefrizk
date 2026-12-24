(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const root = document.documentElement;

  function applyTheme(value) {
    root.dataset.theme = value;
    document.querySelector('meta[name="theme-color"]').content = value === "dark" ? "#2b2b2f" : "#f3f1ec";
    el("theme").textContent = value === "dark" ? "Light theme" : "Dark theme";
    el("back").href = "/?theme=" + value + "#research";
    for (const [id, page] of [["influence", "influence"], ["estimates", "estimates"], ["notebook", "review"]]) {
      el(id).href = "/" + page + ".html?theme=" + value;
    }
  }
  applyTheme(root.dataset.theme);
  el("theme").hidden = false;
  el("theme").onclick = () => {
    const value = root.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(value);
    try { localStorage.setItem("mr-theme", value); } catch {}
  };

  const settings = ["contrast", "paired-r", "method", "interval"].map(el);
  // The three bits of omit follow the CSV header. A checked control omits the study.
  const studies = ["tabibnia2008", "niles2015", "matejka2013"];
  const switches = studies.map(el);
  const params = ["contrast", "r", "method", "interval", "omit"];
  const defaults = ["exposure", "0.5", "DL", "mkh", "111"];
  const intervals = ["ci", "hk", "mkh"];
  const numbers = ["g", "tau2", "q", "ci_lo", "ci_hi", "hk_lo", "hk_hi", "mkh_lo", "mkh_hi"];
  const fields = ["paired_r", "kircanski_contrast", ...studies, "method", "studies", "contrasts", ...numbers];
  const comparisons = new Map([
    ["Kircanski 2012 (vs. reappraisal)", "reappraisal"],
    ["Kircanski 2012 (vs. distraction)", "distraction"],
    ["Kircanski 2012 (vs. exposure-only)", "exposure"]
  ]);
  const allowed = settings.map(control => new Set(Array.from(control.options, option => option.value)));
  const index = new Map();
  let revision;

  function requireValid(test) {
    if (!test) throw new Error("Incomplete source sensitivity table");
  }
  function shape(record, keys) {
    return record && typeof record === "object" && !Array.isArray(record) &&
      Object.keys(record).length === keys.length && keys.every(key => Object.hasOwn(record, key));
  }
  function indexRows(data) {
    requireValid(shape(data, ["revision", "rows"]) && typeof data.revision === "string" &&
      /^[0-9a-f]{40}$/.test(data.revision) && Array.isArray(data.rows) && data.rows.length === 288);
    for (const row of data.rows) {
      requireValid(shape(row, fields) && fields.every(k => typeof row[k] === "string"));
      const contrast = comparisons.get(row.kircanski_contrast);
      requireValid(contrast && allowed[1].has(row.paired_r) && allowed[2].has(row.method));
      requireValid(studies.every(k => row[k] === "omitted" || row[k] === "included"));
      const mask = studies.map(k => row[k] === "omitted" ? "1" : "0").join("");
      const count = 6 - studies.filter(k => row[k] === "omitted").length;
      requireValid(row.studies === String(count) && row.contrasts === row.studies);
      requireValid(numbers.every(k => /^-?(0|[1-9][0-9]*)\.[0-9]{10}$/.test(row[k]) && Number.isFinite(+row[k])));
      requireValid(+row.tau2 >= 0 && +row.q > 0);
      for (const kind of intervals) {
        const lo = +row[kind + "_lo"], hi = +row[kind + "_hi"];
        requireValid(-1.5 <= lo && lo < +row.g && +row.g < hi && hi <= 1);
        requireValid(Math.abs(lo + hi - 2 * row.g) < 3e-10);
      }
      requireValid(+row.mkh_lo <= +row.hk_lo && +row.mkh_hi >= +row.hk_hi);
      const key = [contrast, row.paired_r, row.method, mask].join("|");
      requireValid(!index.has(key));
      index.set(key, row);
    }
    revision = data.revision;
  }

  function fragment(values) {
    return "#view=1&source=" + revision + params.map((name, i) => "&" + name + "=" + values[i]).join("");
  }
  function choose(values) {
    settings.forEach((control, i) => { control.value = values[i]; });
    switches.forEach((control, i) => { control.checked = values[4][i] === "1"; });
  }
  function selected() {
    return [...settings.map(c => c.value), switches.map(c => c.checked ? "1" : "0").join("")];
  }
  function label(tag, content, cls) {
    const element = document.createElement(tag);
    if (cls) element.className = cls;
    element.textContent = content;
    return element;
  }
  function number(value, sign = false) {
    const x = Number(value);
    const precision = x && Math.abs(x) < 0.0005 ? 6 : 3;
    return (x < 0 ? "−" : x > 0 && sign ? "+" : "") + Math.abs(x).toFixed(precision);
  }
  function graphic(g, lo, hi) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    const x = value => (+value + 1.5) * 40 + "%";
    function draw(tag, cls, attrs) {
      const node = document.createElementNS(svg.namespaceURI, tag);
      node.setAttribute("class", cls);
      for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
      svg.append(node);
    }
    draw("line", "rail", {x1: "0%", x2: "100%", y1: "50%", y2: "50%"});
    draw("line", "zero", {x1: x(0), x2: x(0), y1: "0%", y2: "100%"});
    draw("line", "range", {x1: x(lo), x2: x(hi), y1: "50%", y2: "50%"});
    for (const end of [lo, hi]) draw("line", "end", {x1: x(end), x2: x(end), y1: "35%", y2: "65%"});
    draw("circle", "mean", {cx: x(g), cy: "50%", r: 5.5});
    return svg;
  }
  function plot(row, fit, interval) {
    const lo = row[interval + "_lo"], hi = row[interval + "_hi"];
    const zero = +lo <= 0 && +hi >= 0;
    const title = (fit === "full" ? "Reference" : "Selection") + " · " + row.studies + " studies";
    const item = document.createElement("li");
    item.dataset.fit = fit;
    item.dataset.zero = String(zero);
    item.dataset.studies = row.studies;
    const values = label("div", "", "numbers");
    values.append(label("span", "Mean g ", "spoken"), label("span", number(row.g), "point"),
      label("span", "95% confidence interval ", "spoken"),
      label("span", "[" + number(lo) + ", " + number(hi) + "]", "bounds"));
    item.append(label("strong", title), graphic(row.g, lo, hi), values,
      label("span", zero ? "Includes 0" : "Excludes 0", "crossing"));
    el("chart").append(item);
    const entry = document.createElement("div"), list = document.createElement("dl");
    entry.dataset.fit = fit;
    for (const [term, value] of [["Mean g", row.g], ["Lower limit", lo], ["Upper limit", hi],
      ["Between-study variance τ²", row.tau2], ["Adjustment q", row.q]]) {
      list.append(label("dt", term), label("dd", value));
    }
    entry.append(label("h3", title), list);
    el("values").append(entry);
    return zero;
  }
  function render() {
    const values = selected();
    const [contrast, r, method, interval, mask] = values;
    const fit = flags => index.get([contrast, r, method, flags].join("|"));
    const full = fit("000"), choice = fit(mask);
    el("chart").replaceChildren();
    el("values").replaceChildren();
    const first = plot(full, "full", interval), second = plot(choice, "selected", interval);
    const shift = mask === "000" ? "The two rows are identical." :
      "The mean moves from " + number(full.g) + " to " + number(choice.g) +
      " (" + number(choice.g - full.g, true) + ").";
    const message = first === second ? "Both intervals " + (first ? "include" : "exclude") + " zero." :
      "The selected interval now " + (second ? "includes" : "excludes") + " zero.";
    el("summary").textContent = choice.studies + " of 6 studies retained. " + shift + " " + message;
    el("small-study-note").hidden = choice.studies !== "3";
    el("view-url").value = "https://mikhaeelwahba.vercel.app/sources.html" + fragment(values);
  }
  function restore() {
    el("address-warning").hidden = true;
    const hash = location.hash;
    const query = new URLSearchParams(hash.slice(1));
    const values = params.map(key => query.get(key));
    const valid = hash === fragment(values) && allowed.every((options, i) => options.has(values[i])) &&
      /^[01]{3}$/.test(values[4]);
    el("view-warning").hidden = !hash || hash === "#guide" || hash === "#main" || valid;
    choose(valid ? values : defaults);
    render();
  }
  function change() {
    el("view-warning").hidden = true;
    render();
    // Some browsers ignore frequent writes without throwing. Verify the resulting address.
    const hash = fragment(selected());
    try { history.replaceState(history.state, "", location.pathname + hash); } catch {}
    el("address-warning").hidden = location.hash === hash && !location.search;
  }
  function start() {
    indexRows(window.reviewSources);
    const base = "https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/" + revision + "/";
    el("csv").href = base + "meta-analysis/source_sensitivity_v1.csv";
    el("methods").href = base + "docs/methodology-deep-dive.md#source-sensitivity";
    el("revision").textContent = revision;
    for (const control of [...settings, ...switches]) control.addEventListener("change", change);
    el("reset").onclick = () => { choose(defaults); change(); };
    el("select-link").onclick = () => { el("view-url").focus(); el("view-url").select(); };
    restore();
    addEventListener("hashchange", () => {
      if (!["#guide", "#main", "#view-url"].includes(location.hash)) restore();
    });
    el("results").hidden = false;
    el("sources").hidden = false;
  }
  try { start(); } catch { el("error").hidden = false; }
})();
