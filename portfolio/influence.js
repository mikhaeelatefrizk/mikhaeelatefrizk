(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const root = document.documentElement;
  function applyTheme(value) {
    root.dataset.theme = value;
    document.querySelector('meta[name="theme-color"]').content = value === "dark" ? "#2b2b2f" : "#f3f1ec";
    el("theme").textContent = value === "dark" ? "Light theme" : "Dark theme";
    el("back").href = "/?theme=" + value + "#research";
    for (const [id, page] of [["uncertain", "sources"], ["estimates", "estimates"], ["notebook", "review"]]) {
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

  const revision = "4b11aba1316d80272063dbfdd20b78a8af6c9242";
  const digest = "2c9a7774022f470f420a7a2bbd6121675052b1acd3c6fa1a1ff9301366d78424";
  const studies = new Map([
    ["kircanski2012", "Kircanski 2012"], ["tabibnia2008", "Tabibnia 2008"],
    ["niles2015", "Niles 2015"], ["plaisted2022", "Plaisted 2022"],
    ["fitzpatrick2019", "Fitzpatrick 2019"], ["matejka2013", "Matejka 2013"]
  ]);
  const controls = ["contrast", "paired-r", "method", "interval"].map(el);
  const defaults = ["reappraisal", "0.5", "REML", "mkh"];
  const params = ["contrast", "r", "method", "interval"];
  const groups = new Map();
  let header;

  function requireValid(valid) {
    if (!valid) throw new Error("Invalid study influence data");
  }

  async function index(snapshot) {
    requireValid(snapshot?.revision === revision && snapshot.sha256 === digest);
    const bytes = new TextEncoder().encode(snapshot.csv);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    requireValid(Array.from(hash, b => b.toString(16).padStart(2, "0")).join("") === digest);
    // This pinned file contains only numeric fields and controlled labels without commas.
    const lines = snapshot.csv.trimEnd().split(/\r?\n/);
    header = lines.shift();
    const fields = header.split(",");
    requireValid(fields.length === 27 && lines.length === 216);
    for (const line of lines) {
      const parts = line.split(",");
      requireValid(parts.length === fields.length && parts.every(Boolean));
      const row = Object.fromEntries(fields.map((name, i) => [name, parts[i]]));
      const match = /^Kircanski 2012 \(vs\. (reappraisal|distraction|exposure-only)\)$/.exec(row.kircanski_contrast);
      requireValid(match && studies.has(row.omitted_study_id));
      const settings = [match[1].replace("-only", ""), row.paired_r, row.method];
      requireValid(settings.every((value, i) => Array.from(controls[i].options).some(o => o.value === value)));
      requireValid(parts.slice(4, 8).join() === "6,5,6,5" && parts.slice(8).every(x => Number.isFinite(+x)));
      requireValid(Math.abs(row.without_g - row.full_g - row.delta_g) < 2e-11);
      for (const fit of ["full_", "without_"]) {
        for (const type of ["ci", "hk", "mkh"]) {
          const lo = +row[fit + type + "_lo"], hi = +row[fit + type + "_hi"];
          requireValid(-1.5 <= lo && lo <= +row[fit + "g"] && +row[fit + "g"] <= hi && hi <= 0.5);
        }
      }
      const key = settings.join("|");
      if (!groups.has(key)) groups.set(key, new Map());
      const group = groups.get(key);
      requireValid(!group.has(row.omitted_study_id));
      const first = group.values().next().value;
      if (first) requireValid(fields.filter(k => k.startsWith("full_")).every(k => row[k] === first.row[k]));
      group.set(row.omitted_study_id, {row, line});
    }
    requireValid(groups.size === 36 && [...groups.values()].every(group => group.size === studies.size));
  }

  const fragment = values => "#view=1&source=" + revision +
    params.map((name, i) => "&" + name + "=" + values[i]).join("");
  const selected = () => controls.map(c => c.value);
  const groupFor = values => groups.get(values.slice(0, 3).join("|"));
  function label(tag, text, cls) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.textContent = text;
    return node;
  }
  function number(value, sign = false) {
    const x = Number(value);
    const decimals = x && Math.abs(x) < 0.0005 ? 6 : 3;
    return (x < 0 ? "−" : x > 0 && sign ? "+" : "") + Math.abs(x).toFixed(decimals);
  }
  function intervalGraphic(g, lo, hi) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    const x = n => (+n + 1.5) * 50 + "%";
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

  function render() {
    const settings = selected(), group = groupFor(settings), interval = settings[3];
    el("chart").replaceChildren();
    el("values").replaceChildren();
    let largest = null;
    const changed = [];
    function plot(id, name, row, fit) {
      const g = row[fit + "g"], lo = row[fit + interval + "_lo"], hi = row[fit + interval + "_hi"];
      const delta = id === "full" ? "—" : row.delta_g;
      const zero = +lo <= 0 && +hi >= 0;
      const item = document.createElement("li");
      item.dataset.study = id;
      item.dataset.zero = String(zero);
      const values = label("div", "", "numbers");
      values.append(label("span", "Mean g ", "spoken"), label("span", number(g), "point"),
        label("span", "95% confidence interval ", "spoken"),
        label("span", "[" + number(lo) + ", " + number(hi) + "]", "bounds"));
      const shift = label("div", "", "shift");
      shift.append(label("span", "Change"), label("span", id === "full" ? delta : number(delta, true), "delta"));
      item.append(label("strong", name), intervalGraphic(g, lo, hi), values, shift,
        label("span", zero ? "Includes 0" : "Excludes 0", "crossing"));
      el("chart").append(item);
      const entry = document.createElement("div"), list = document.createElement("dl");
      for (const [term, value] of [["Mean g", g], ["Lower limit", lo], ["Upper limit", hi], ["Change in g", delta]]) {
        list.append(label("dt", term), label("dd", value));
      }
      entry.append(label("h3", name), list);
      el("values").append(entry);
      return zero;
    }
    const baseline = plot("full", "All six studies", group.values().next().value.row, "full_");
    for (const [id, name] of studies) {
      const {row} = group.get(id);
      const zero = plot(id, "Without " + name, row, "without_");
      if (!largest || Math.abs(row.delta_g) > Math.abs(largest.delta)) largest = {name, delta: row.delta_g};
      if (zero !== baseline) changed.push(name);
    }
    const message = changed.length === 0 ? "No omission changes whether the interval includes zero." :
      "The interval " + (baseline ? "excludes" : "includes") + " zero if you leave out " +
        new Intl.ListFormat("en", {type:"disjunction"}).format(changed) + ".";
    el("summary").textContent = "Leaving out " + largest.name + " moves the mean most (" +
      number(largest.delta, true) + "). " + message;
    el("view-url").value = "https://mikhaeelwahba.vercel.app/influence.html" + fragment(settings);
  }

  function choose(values) {
    controls.forEach((c, i) => { c.value = values[i]; });
  }
  function restore() {
    const hash = location.hash;
    if (["#main", "#guide"].includes(hash)) return;
    const query = new URLSearchParams(hash.slice(1));
    const values = params.map(key => query.get(key));
    const valid = hash === fragment(values) && values.every((value, i) =>
      Array.from(controls[i].options).some(option => option.value === value));
    el("view-warning").hidden = !hash || valid;
    choose(valid ? values : defaults);
    render();
  }
  function change() {
    el("view-warning").hidden = true;
    render();
    // Keep the explicit share field usable when a browser throttles history updates.
    try { history.replaceState(history.state, "", location.pathname + fragment(selected())); } catch {}
  }
  function download() {
    const settings = selected(), group = groupFor(settings);
    const text = [header + ",selected_interval",
      ...Array.from(studies.keys(), id => group.get(id).line + "," + settings[3])].join("\r\n") + "\r\n";
    const url = URL.createObjectURL(new Blob([text], {type:"text/csv;charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "study-influence-" + settings.join("-") + "-" + revision.slice(0, 10) + ".csv";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  async function start() {
    await index(window.influenceSnapshot);
    const base = "https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/" + revision + "/meta-analysis/";
    el("csv").href = base + "study_influence_v1.csv";
    el("methods").href = base + "README.md#check-whole-study-influence";
    el("checker").href = base + "check_intervals.py";
    el("revision").textContent = revision;
    for (const control of controls) control.addEventListener("change", change);
    el("reset").onclick = () => { choose(defaults); change(); };
    el("select-link").onclick = () => { el("view-url").focus(); el("view-url").select(); };
    el("download").onclick = download;
    if (["#main", "#guide"].includes(location.hash)) { choose(defaults); render(); }
    else restore();
    addEventListener("hashchange", restore);
    el("results").hidden = false;
    el("sources").hidden = false;
  }
  start().catch(() => { el("error").hidden = false; });
})();
