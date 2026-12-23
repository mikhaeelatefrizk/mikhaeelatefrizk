(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const form = el("entry");
  const input = name => form.elements.namedItem(name);
  const format = "review-notebook-v1";
  const limit = 4 * 1024 * 1024;
  const fields = {
    reviewer_or_role: "Reviewer role", project: "Project", source_url: "Source URL",
    source_revision: "Revision", claim_or_question: "Claim", source_location: "Location",
    expected: "Expected", observed: "Observed", check_type: "Check type", decision: "Finding",
    limitations: "Limitations", next_step: "Next check"
  };
  const names = Object.keys(fields);
  const columns = ["reviewed_utc", ...names];
  const sourceFields = ["project", "source_url", "source_revision", "source_location"];
  const github = "https://github.com/mikhaeelatefrizk/";
  const revised = "4f9f18e06c7be0bd48bb15244f11d8aa2fd01819";
  const samples = "647575b085c76c0511f7fa3e4c34eb284f9c28da";
  const validation = "0b5595b4de37eb49411f63ac18f92166e4ecd208";
  const today = new Date().toISOString().slice(0,10);
  const sources = {
    paper: ["Affect labeling", "https://doi.org/10.5281/zenodo.22306449", "1.1.1", ""],
    contrasts: ["Affect labeling", github + "affect-labeling-review/blob/" + revised + "/meta-analysis/contrast_sources.csv", revised, "meta-analysis/contrast_sources.csv"],
    audit: ["Affect labeling", github + "affect-labeling-review/blob/" + revised + "/data/screening/match_audit.csv", revised, "data/screening/match_audit.csv"],
    evidarium: ["Evidarium", "https://evidarium.mikhaeelatef.chatgpt.site/guide#export-references", today, "Export references from a personal review"],
    checks: ["DNAse", "https://dnase.vercel.app/files", today, "Large files"],
    viewer: ["Bindsight", github + "bindsight/blob/" + validation + "/docs/validation-status.md", validation, "docs/validation-status.md"],
    samples: ["Gulf genomics portfolio", github + "gulf-genomics-portfolio/tree/" + samples, samples, ""]
  };

  let rows = [];
  let editing = null;
  let hasChanges = false;
  let revision = 0;
  let loading = false;
  function announce(message, focus = true) {
    el("notice").textContent = message;
    if (focus) el("notice").focus();
  }
  function theme(value) {
    document.documentElement.dataset.theme = value;
    document.querySelector('meta[name="theme-color"]').content = value === "dark" ? "#2b2b2f" : "#f3f1ec";
    el("theme").textContent = value === "dark" ? "Light theme" : "Dark theme";
    el("back").href = "/?theme=" + value + "#research";
  }
  theme(document.documentElement.dataset.theme);
  el("theme").hidden = false;
  el("theme").onclick = () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    theme(next);
    try { localStorage.setItem("mr-theme", next); } catch {}
  };

  // A backup never opens a URL. A source link requires an explicit click.
  function sourceURL(raw) {
    if (!/^https:\/\//i.test(raw) || /[\s\\\u0000-\u001f\u007f]/u.test(raw)) return null;
    try {
      const url = new URL(raw);
      return url.protocol === "https:" && !url.username && !url.password ? url : null;
    } catch { return null; }
  }
  function refreshLink() {
    const url = sourceURL(input("source_url").value);
    const link = el("visit");
    link.hidden = !url;
    if (url) {
      link.href = url.href;
      link.textContent = "View source on " + url.host + " ↗";
    } else {
      link.removeAttribute("href");
      link.textContent = "";
    }
  }
  const readDraft = () => Object.fromEntries(names.map(key => [key, input(key).value]));
  function fill(data) {
    form.reset();
    for (const key of names) {
      input(key).value = data?.[key] ?? "";
      input(key).setCustomValidity("");
    }
    el("record").textContent = editing === null ? "Add entry" : "Update entry";
    el("entry-title").textContent = editing === null ? "Identify the source" : "Edit entry " + (editing + 1);
    el("cancel").hidden = editing === null;
    refreshLink();
  }
  function update() {
    const draft = editing !== null || names.some(k => input(k).value !== "");
    el("backup").disabled = !(draft || rows.length);
    el("csv").disabled = !rows.length;
    const reminder = !hasChanges ? "" : "Save a backup before leaving.";
    el("draft").textContent = (draft ? "This draft is excluded from CSV. " : "") + reminder;
  }
  function changed() {
    revision++;
    hasChanges = rows.length > 0 || editing !== null || names.some(k => input(k).value !== "");
    el("notice").textContent = "";
    update();
  }
  form.addEventListener("input", event => {
    if (!event.target.name) return;
    event.target.setCustomValidity("");
    if (event.target === input("source_url")) refreshLink();
    changed();
  });
  el("starter").onchange = event => {
    const source = sources[event.target.value];
    event.target.value = "";
    if (!source) return;
    if (sourceFields.some(k => input(k).value) &&
        !confirm("Replace the project, URL, revision and location? Your other notes will stay.")) return;
    sourceFields.forEach((key, index) => {
      input(key).value = source[index];
      input(key).setCustomValidity("");
    });
    refreshLink();
    changed();
    input("source_location").focus();
  };
  const state = () => ({format, rows, editing, draft: readDraft()});
  const encode = value => new Blob([JSON.stringify(value)], {type: "application/json"});
  const exact = (obj, keys) => !!obj && typeof obj === "object" && !Array.isArray(obj) &&
    Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k));
  function problem(key, value, complete) {
    const field = input(key);
    if (typeof value !== "string" || /[\u0000-\u0008\u000b-\u001f\u007f]/u.test(value) ||
        (field.maxLength > 0 && value.length > field.maxLength)) return "Check the length and characters in this field.";
    if (field.tagName === "SELECT" && !Array.from(field.options).some(o => o.value === value))
      return "Choose a listed option.";
    if (field.tagName === "INPUT" && /[\r\n]/.test(value)) return "Use one line of text.";
    if (complete && field.required && !value.trim()) return "Enter a value for this field.";
    if (key === "source_url" && (value.trim() !== value || (complete && !sourceURL(value))))
      return "Enter a public HTTPS link without login details.";
    return "";
  }
  function validBackup(value) {
    if (!exact(value, ["format", "rows", "editing", "draft"]) || value.format !== format ||
        !Array.isArray(value.rows) || value.rows.length > 1000 ||
        !(value.editing === null || (Number.isInteger(value.editing) && value.editing >= 0 && value.editing < value.rows.length)) ||
        !exact(value.draft, names) || names.some(k => problem(k, value.draft[k], false))) return false;
    if (encode(value.rows).size > limit) return false;
    return value.rows.every(row => {
      if (!exact(row, columns) || names.some(k => problem(k, row[k], true))) return false;
      const date = new Date(row.reviewed_utc);
      return Number.isFinite(date.valueOf()) && date.toISOString() === row.reviewed_utc;
    });
  }
  function node(tag, text, css) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (css) item.className = css;
    return item;
  }
  function render() {
    const counts = {matches: 0, differs: 0, unverified: 0};
    const list = el("list");
    list.replaceChildren();
    el("count").textContent = String(rows.length);
    for (let i = rows.length - 1; i >= 0; --i) {
      const row = rows[i];
      counts[row.decision]++;
      const block = node("li");
      const details = node("details");
      const heading = node("summary", row.claim_or_question);
      heading.dir = "auto";
      details.append(heading);
      const dl = node("dl");
      details.addEventListener("toggle", () => {
        if (!details.open || dl.childElementCount) return;
        for (const key of columns) {
          if (!row[key] || key === "claim_or_question") continue;
          const dd = node("dd", row[key]);
          dd.dir = "auto";
          dl.append(node("dt", fields[key] || "Last recorded (UTC)"), dd);
        }
      });
      const actions = node("div", "", "actions");
      const edit = node("button", "Edit");
      const remove = node("button", "Remove");
      edit.onclick = () => {
        if (editing === i) { el("entry-title").focus(); return; }
        if ((editing !== null || names.some(k => input(k).value)) &&
            !confirm("Replace your current draft with this entry?")) return;
        editing = i;
        fill(row);
        changed();
        el("entry-title").focus();
      };
      remove.onclick = () => {
        if (!confirm("Remove entry " + (i+1) + (editing === i ? " and its open draft" : "") + "?")) return;
        rows.splice(i, 1);
        if (editing === i) { editing = null; fill(); }
        else if (editing !== null && editing > i) {
          editing--;
          el("entry-title").textContent = "Edit entry " + (editing+1);
        }
        changed();
        render();
        el("records-title").focus();
      };
      actions.append(edit,remove);
      details.append(dl, actions);
      block.append(node("p", (i+1) + " · " + row.project + " · " + row.decision, "flag"), details);
      list.append(block);
    }
    el("summary").textContent = rows.length ? counts.matches + " matched · " + counts.differs +
        " differed · " + counts.unverified + " unverified" : "Your first entry will appear here.";
    update();
  }
  form.onsubmit = event => {
    event.preventDefault();
    const draft = readDraft();
    for (const key of names) {
      const message = problem(key, draft[key], true);
      if (message) {
        input(key).setCustomValidity(message);
        input(key).reportValidity();
        return;
      }
    }
    const index = editing ?? rows.length;
    const next = rows.slice();
    next[index] = {reviewed_utc: new Date().toISOString(), ...draft};
    if (next.length > 1000 || encode(next).size > limit) {
      announce("This notebook is full. Export your entries and keep this tab open to copy the draft to a new notebook.");
      return;
    }
    const message = editing === null ? "Entry added." : "Entry updated.";
    rows = next;
    editing = null;
    fill();
    changed();
    render();
    announce(message + " Download a backup to keep your work.");
  };
  el("cancel").onclick = () => {
    if (!confirm("Discard these edits and keep the recorded entry?")) return;
    editing = null;
    fill();
    changed();
    el("entry-title").focus();
  };

  function download(blob, name) {
    const link = document.createElement("a");
    const href = URL.createObjectURL(blob);
    link.href = href;
    link.download = "review-" + new Date().toISOString().replace(/[:.]/g, "-") + name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 60000);
  }
  el("backup").onclick = () => {
    const value = state();
    if (!validBackup(value)) {
      announce("Some draft text cannot be saved. Check for unsupported control characters.");
      return;
    }
    download(encode(value), ".json");
    // Browsers cannot tell us whether the user kept the file.
    announce("Backup requested. Check your downloads before closing this tab.");
  };
  el("restore").onclick = () => el("file").click();
  el("file").onchange = async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (loading || !file) return;
    loading = true;
    el("restore").disabled = true;
    const start = revision;
    try {
      if (file.size > limit + 1024 * 1024) throw new Error();
      const raw = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer());
      const data = JSON.parse(raw);
      if (!validBackup(data)) throw new Error();
      if (revision !== start) {
        announce("You made changes while the backup was opening. Nothing was replaced. Open it again when ready.");
        return;
      }
      if (!el("backup").disabled && !confirm("Replace the entries and draft in this tab? Save a backup first if you need them.")) return;
      rows = data.rows;
      editing = data.editing;
      fill(data.draft);
      hasChanges = false;
      revision++;
      render();
      announce("Backup opened. " + rows.length + " recorded. Any unfinished work is in the form.");
    } catch {
      announce("Could not open that backup. Use an original notebook JSON file. Your current entries and draft are unchanged.");
    } finally {
      loading = false;
      el("restore").disabled = false;
    }
  };
  // Quote every cell and prefix potentially active spreadsheet values.
  // The JSON backup keeps the original text, including leading punctuation.
  function cell(text) {
    if (/^[\s\p{Cf}]*[=+@\-＝＋－＠]/u.test(text) || /^[\t\r\n]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  }
  el("csv").onclick = () => {
    const text = [columns.join(","), ...rows.map(row => columns.map(key => cell(row[key])).join(","))].join("\r\n");
    download(new Blob(["\ufeff", text, "\r\n"], {type:"text/csv;charset=utf-8"}), ".csv");
    announce("CSV requested for " + rows.length + " completed entries. Save a backup to keep your draft and original formatting.");
  };
  window.addEventListener("beforeunload", event => {
    if (hasChanges) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  el("restore").disabled = false;
  document.querySelector(".desk").hidden = false;
  render();
})();
