(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const form = el("entry");
  const input = name => form.elements.namedItem(name);
  const format = "review-notebook-v1";
  const limit = 4 * 1024 * 1024;
  const backupLimit = limit + 1024 * 1024;
  const fields = {
    reviewer_or_role: "Reviewer role", project: "Project", source_url: "Source URL",
    source_revision: "Revision", claim_or_question: "Claim", source_location: "Location",
    expected: "Expected", observed: "Observed", check_type: "Check type", decision: "Finding",
    limitations: "Limitations", next_step: "Next check"
  };
  const names = Object.keys(fields);
  const columns = ["reviewed_utc", ...names];
  const sourceFields = ["project", "source_url", "source_revision", "source_location"];
  const questionFields = [...sourceFields, "claim_or_question", "check_type"];
  const github = "https://github.com/mikhaeelatefrizk/";
  const revised = "4f9f18e06c7be0bd48bb15244f11d8aa2fd01819";
  const sensitivityRevision = "99d865ec46366e5e2c6ab43524fd110e329c64d2";
  const omissionRevision = "7948207a06b5612f10db167f2a80267f3932b72b";
  const weightRevision = "04c332f5fda547db6b2cae3ee59f0e705483e7fd";
  const intervalRevision = "5327d047a408ff657d7ba95c8aac231c6a2d49fa";
  const sourceRevision = "7cc81623262463ccfc60bed96b3555442b024dd4";
  const questions = {
    joint: "How does omitting the three studies with unresolved inputs change the mean and 95% interval? Record your settings, both rows and what remains uncertain.",
    welcome: "At your usual text size and again at 200%, what can you read on the welcome screen? Try opening the menu, visiting a section, then returning. Record any cropping or overlaps, your device and browser, and how you changed the text size.",
    sensitivity: "Which of the 16 prediction intervals include zero? Check pi_lo and pi_hi for each paired_r and Kircanski comparison.",
    omission: "In which rows, if any, does omitting Tabibnia change whether the prediction interval includes zero?",
    intervals: "At r = 0.5 with exposure only and Tabibnia omitted, which DL confidence intervals for the mean include zero? Record the bounds and explain what changes when you switch the interval method.",
    weights: "Within each fit, which study has the largest weight_percent? What is the sum of g_contribution for that fit?"
  };
  const samples = "02b8d368035463740d3a537729aa4bebd7a67b72";
  const validation = "0b5595b4de37eb49411f63ac18f92166e4ecd208";
  // A tab can span multiple days. Only a newly selected live source gets today's date.
  const today = () => new Date().toISOString().slice(0, 10);
  const sources = {
    joint: ["Affect labeling", github + "affect-labeling-review/blob/" + sourceRevision + "/meta-analysis/source_sensitivity_v1.csv", sourceRevision, "meta-analysis/source_sensitivity_v1.csv"],
    paper: ["Affect labeling", "https://doi.org/10.5281/zenodo.22306449", "1.1.1", ""],
    contrasts: ["Affect labeling", github + "affect-labeling-review/blob/" + revised + "/meta-analysis/contrast_sources.csv", revised, "meta-analysis/contrast_sources.csv"],
    audit: ["Affect labeling", github + "affect-labeling-review/blob/" + revised + "/data/screening/match_audit.csv", revised, "data/screening/match_audit.csv"],
    sensitivity: ["Affect labeling", github + "affect-labeling-review/blob/" + sensitivityRevision + "/meta-analysis/assumption_sensitivity.csv", sensitivityRevision, "meta-analysis/assumption_sensitivity.csv"],
    omission: ["Affect labeling", github + "affect-labeling-review/blob/" + omissionRevision + "/meta-analysis/tabibnia_omission_v1.csv", omissionRevision, "meta-analysis/tabibnia_omission_v1.csv"],
    intervals: ["Affect labeling", github + "affect-labeling-review/blob/" + intervalRevision + "/meta-analysis/estimator_intervals_v1.csv", intervalRevision, "meta-analysis/estimator_intervals_v1.csv"],
    weights: ["Affect labeling", github + "affect-labeling-review/blob/" + weightRevision + "/meta-analysis/study_weights_v1.csv", weightRevision, "meta-analysis/study_weights_v1.csv"],
    evidarium: ["Evidarium", "https://evidarium.mikhaeelatef.chatgpt.site/guide#export-references", today, "Export references from a personal review"],
    checks: ["DNAse", "https://dnase.vercel.app/files", today, "Large files"],
    welcome: ["Bindsight", "https://bindsight-research.mikhaeelatef.chatgpt.site/", today, "Welcome page and section menu"],
    viewer: ["Bindsight", github + "bindsight/blob/" + validation + "/docs/validation-status.md", validation, "docs/validation-status.md"],
    samples: ["Gulf genomics portfolio", github + "gulf-genomics-portfolio/tree/" + samples, samples, ""]
  };

  let rows = [];
  let editing = null;
  let hasChanges = false;
  let revision = 0;
  let loading = false;
  let suggestedQuestion = false;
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
  // Native maxlength can silently discard the end of pasted evidence. Keep
  // the full draft and apply the existing limits to completed records only.
  for (const field of form.querySelectorAll("[data-limit]")) {
    const label = field.closest("label");
    const wrapper = node("div", "", "limited-field");
    const warning = node("p", "", "field-warning");
    warning.id = "length-" + field.name;
    warning.setAttribute("role", "status");
    field.setAttribute("aria-describedby", warning.id);
    label.before(wrapper);
    wrapper.append(label, warning);
  }
  function lengthProblem(field, value) {
    if (!field.dataset.limit) return "";
    const max = Number(field.dataset.limit);
    return value.length > max
      ? "Entry limit is " + max + " characters. Some symbols count as two. Shorten this field before recording. Your draft keeps the full text."
      : "";
  }
  function validateLength(field) {
    const message = lengthProblem(field, field.value);
    field.setCustomValidity(message);
    const warning = el("length-" + field.name);
    if (!warning) return;
    if (warning.textContent !== message) warning.textContent = message;
    if (message) field.setAttribute("aria-invalid", "true");
    else field.removeAttribute("aria-invalid");
  }
  function refreshLink() {
    const field = input("source_url");
    const url = !lengthProblem(field, field.value) && sourceURL(field.value);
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
    suggestedQuestion = false;
    form.reset();
    for (const key of names) {
      input(key).value = data?.[key] ?? "";
      validateLength(input(key));
    }
    el("record").textContent = editing === null ? "Add entry" : "Update entry";
    el("entry-title").textContent = editing === null ? "Identify the source" : "Edit entry " + (editing + 1);
    el("cancel").hidden = editing === null;
    refreshLink();
  }
  function update() {
    const draft = editing !== null || names.some(k => input(k).value !== "");
    el("backup").disabled = !(draft || rows.length);
    el("verify").disabled = loading || el("backup").disabled;
    el("share").disabled = el("csv").disabled = !rows.length;
    const warning = el("export-warning");
    const caution = editing === null ? "" : "Editing entry " + (editing + 1) + ". Comparisons and exports use the recorded entry, including any text you removed. Choose Update entry to apply your changes. A backup keeps both versions.";
    warning.hidden = !caution;
    if (warning.textContent !== caution) warning.textContent = caution;
    const reminder = !hasChanges ? "" : "Save a backup before leaving.";
    el("draft").textContent = (draft ? "Only a backup includes this draft. " : "") + reminder;
  }
  function changed() {
    revision++;
    hasChanges = rows.length > 0 || editing !== null || names.some(k => input(k).value !== "");
    el("notice").textContent = "";
    update();
  }
  form.addEventListener("input", event => {
    const key = event.target.name;
    if (!key) return;
    // A note doesn't turn the suggested question into a reviewer-written one.
    // Once typed, restored or opened for editing, the question is theirs.
    if (key === "claim_or_question") suggestedQuestion = false;
    // Live-page checks can happen on a different date. Pinned table
    // questions still depend on the exact source revision.
    const dateCorrection = key === "source_revision" && input("claim_or_question").value === questions.welcome;
    const removed = suggestedQuestion && sourceFields.includes(key) && !dateCorrection;
    if (removed) {
      input("claim_or_question").value = "";
      suggestedQuestion = false;
    }
    validateLength(event.target);
    if (event.target === input("source_url")) refreshLink();
    changed();
    if (removed) announce("Source changed. The suggested question was removed. Your own notes remain.", false);
  });
  el("starter").onchange = event => {
    const key = event.target.value;
    event.target.value = "";
    startFromSource(key, true);
  };
  function startFromSource(key, focusField) {
    const source = sources[key];
    if (!source) return;
    const keepNotes = names.some(k => !sourceFields.includes(k) &&
      !(k === "claim_or_question" && suggestedQuestion) && input(k).value);
    const replace = suggestedQuestion
      ? "Replace the project, URL, revision, location and suggested question?"
      : "Replace the project, URL, revision and location?";
    const warning = keepNotes ? " Your own text will stay. Check that it fits the new source." : "";
    if (sourceFields.some(k => input(k).value) && !confirm(replace + warning)) return;
    if (suggestedQuestion) input("claim_or_question").value = "";
    suggestedQuestion = !!questions[key] && editing === null && !keepNotes;
    if (suggestedQuestion) input("claim_or_question").value = questions[key];
    validateLength(input("claim_or_question"));
    sourceFields.forEach((key, index) => {
      const value = source[index];
      input(key).value = typeof value === "function" ? value() : value;
      validateLength(input(key));
    });
    refreshLink();
    changed();
    if (keepNotes) announce("Check your existing notes and question against the selected source before recording.", false);
    if (focusField) input("source_location").focus();
  }
  const state = () => ({format, rows, editing, draft: readDraft()});
  const encode = value => new Blob([JSON.stringify(value)], {type: "application/json"});
  const exact = (obj, keys) => !!obj && typeof obj === "object" && !Array.isArray(obj) &&
    Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k));
  function problem(key, value, complete) {
    const field = input(key);
    if (typeof value !== "string" || /[\u0000-\u0008\u000b-\u001f\u007f]/u.test(value))
      return "Check the characters in this field.";
    const overLimit = complete && lengthProblem(field, value);
    if (overLimit) return overLimit;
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
  // The native parser keeps only the last value of a repeated key. For
  // valid JSON each colon outside a string denotes exactly one member.
  // Count them before accepting the parsed notebook. A duplicate (even an
  // escaped spelling) always leaves fewer members in the validated shape.
  function hasRepeatedKeys(raw, data) {
    const expected = Object.keys(data).length + names.length + data.rows.length * columns.length;
    let quoted = false;
    let members = 0;
    for (let i = 0; i < raw.length; i++) {
      if (quoted && raw[i] === "\\") i++;
      else if (raw[i] === '"') quoted = !quoted;
      else if (!quoted && raw[i] === ":" && ++members > expected) return true;
    }
    return members !== expected;
  }

  // Require all fields, exact order, timestamps and editing position. Key
  // order and formatting in the JSON itself do not change the notebook.
  function completedDifference(entries) {
    if (entries.length !== rows.length) return "The number of entries differs.";
    for (let i = 0; i < rows.length; i++) {
      if (columns.some(k => rows[i][k] !== entries[i][k])) {
        return "Entry " + (i + 1) + " differs or is in another position.";
      }
    }
    return "";
  }
  // Export this finding, reordering or adding a row shouldn't hide a copied
  // entry. Count full records, including timestamp and role, at most once each.
  function overlappingEntries(entries) {
    const key = row => JSON.stringify(columns.map(k => row[k]));
    const copies = new Map();
    for (const row of rows) {
      const id = key(row);
      copies.set(id, (copies.get(id) || 0) + 1);
    }
    let matches = 0;
    for (const row of entries) {
      const id = key(row);
      if (copies.get(id)) {
        copies.set(id, copies.get(id) - 1);
        matches++;
      }
    }
    return matches;
  }
  function backupDifference(data) {
    const difference = completedDifference(data.rows);
    if (difference) return difference;
    if (data.editing !== editing) return "The entry being edited differs.";
    const draft = readDraft();
    if (names.some(k => draft[k] !== data.draft[k])) return "The draft differs.";
    return "";
  }

  function node(tag, text, css) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (css) item.className = css;
    return item;
  }
  // Keep the second notebook outside state(), exports and the editing form.
  // Only the completed rows survive parsing. Neither backup's draft enters the join.
  const comparisonLabels = {
    all: "All groups", conflict: "Different decisions", observed: "Different observations", changed: "Different answers",
    unverified: "Unverified", version: "Different versions", ambiguous: "Ambiguous",
    onlyHere: "Only here", onlyOther: "Only in second backup", same: "Same answers"
  };
  const comparisonFields = [
    "decision", "observed", "expected", "check_type", "limitations", "next_step",
    "reviewer_or_role", "reviewed_utc", "source_revision", "project", "source_location",
    "source_url", "claim_or_question"
  ];
  const filter = el("comparison-filter");
  const pageSize = 20;
  let secondRows = null;
  let groups = [];
  let offset = 0;

  // A third, private file for the discussion. It never changes either notebook.
  // Index by group object so filtering and paging cannot move a note to another claim.
  const outcomes = new Map([
    ["open", "Open"], ["recheck", "Needs another check"], ["resolved", "Resolved"]
  ]);
  const decisions = new Map();
  // An explicit deletion in this session is not an empty slot for a merge.
  const cleared = new Set();
  // Only the displayed page. Merging must not collapse other groups or
  // destroy focus if the reader moved into a note while a file was opening.
  const visibleOutcomes = new Map();
  const logLimit = 8 * 1024 * 1024;
  let logRevision = 0;
  let logChanged = false;
  let logBusy = false;
  const logMessage = text => {
    el("log-message").textContent = text;
    el("log-conflicts").hidden = true;
    el("log-conflicts").open = false;
    el("log-conflict-list").replaceChildren();
  };
  const needsReason = item => item?.outcome === "resolved" && !/[^\s\p{Cf}]/u.test(item.reason);
  const unsupportedReason = ({reason}) => /[\u0000-\u0008\u000b-\u001f\u007f]/u.test(reason);
  const resolutionLabel = item => needsReason(item) ? "Reason needed" : outcomes.get(item.outcome);
  const sameNote = (a, b) => a?.outcome === b?.outcome && a?.reason === b?.reason;
  function progress() {
    let resolved = 0, recheck = 0, incomplete = 0;
    for (const item of decisions.values()) {
      if (item.outcome === "resolved") needsReason(item) ? incomplete++ : resolved++;
      if (item.outcome === "recheck") recheck++;
    }
    el("log-count").textContent = resolved + " of " + groups.length +
      (groups.length === 1 ? " group resolved · " : " groups resolved · ") + recheck + " flagged for recheck" +
      (incomplete ? " · " + incomplete + (incomplete === 1 ? " still needs a reason" : " still need a reason") : "");
    el("log-reminder").hidden = !logChanged;
  }
  function resetLog() {
    logRevision++;
    logChanged = false;
    decisions.clear();
    cleared.clear();
    logMessage("");
  }
  function mayDiscardLog(changingEntries = false) {
    if (changingEntries && !logChanged && decisions.size) {
      return confirm("Changing the entries resets the resolution log. Keep the earlier notebooks and log together. Continue?");
    }
    return !logChanged || confirm("Discard the changes in your resolution log? Cancel to save the log separately first.");
  }
  function addResolution(details, group, badge) {
    const section = node("div", "", "resolution");
    const select = node("select");
    const notes = node("textarea");
    notes.rows = 2;
    notes.dir = "auto";
    notes.autocomplete = select.autocomplete = "off";
    notes.spellcheck = false;
    for (const [key, text] of outcomes) select.append(new Option(text, key));
    const size = node("label", "Review outcome");
    const label = node("label", "Reason, evidence or next step");
    size.append(select);
    label.append(notes);
    const hint = node("p", "", "comparison-help");
    section.append(size, label, hint);
    details.append(section);
    function renderOutcome() {
      const item = decisions.get(group);
      badge.textContent = !item ? "" : " · " + resolutionLabel(item);
      hint.textContent = needsReason(item) ? "Add a reason to count this group as resolved. The log saves this as a draft." :
        "Saved only in the separate resolution log. Leave out names and private details.";
    }
    function syncOutcome() {
      const item = decisions.get(group);
      select.value = item?.outcome ?? "open";
      notes.value = item?.reason ?? "";
      renderOutcome();
    }
    function record() {
      if (!section.isConnected || !groups.includes(group)) return;
      if (select.value === "open" && !notes.value) {
        if (decisions.delete(group)) cleared.add(group);
      } else {
        cleared.delete(group);
        decisions.set(group, {outcome: select.value, reason: notes.value});
      }
      logChanged = true;
      logRevision++;
      logMessage("");
      renderOutcome();
      progress();
    }
    select.onchange = notes.oninput = record;
    visibleOutcomes.set(group, syncOutcome);
    syncOutcome();
  }

  // SHA-256 binds the ordered completed fields, including timestamps and roles.
  // Drafts and JSON key order have no bearing on the pairing. An integrity
  // check detects accidental changes. It does not establish who wrote a note.
  async function digest(value) {
    const bytes = new TextEncoder().encode(JSON.stringify(value));
    const result = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(result), n => n.toString(16).padStart(2, "0")).join("");
  }
  function fingerprint(entries) {
    return digest(entries.map(row => columns.map(field => row[field])));
  }
  async function resolutionFile(current, records, legacy = false) {
    const [here, second] = await Promise.all([fingerprint(rows), fingerprint(secondRows)]);
    // Keep ordinary v1 exports byte-compatible. Older clients cannot represent
    // a pending selection without labelling it resolved. Version only those files.
    let format = "review-resolutions-v1";
    const groups = current.map(group => {
      const item = records.get(group) || {outcome: "open", reason: ""};
      const pending = !legacy && needsReason(item);
      if (pending) format = "review-resolutions-v2";
      return {
        here: group.here.map(i => i+1), second: group.other.map(i => i+1),
        status: group.status, differences: group.changes,
        outcome: pending ? "needsReason" : item.outcome, reason: item.reason
      };
    });
    const payload = {format, here, second, groups};
    return {...payload, checksum: await digest(payload)};
  }
  function showConflicts(conflicts) {
    logMessage("Nothing merged. " + conflicts.length + (conflicts.length === 1 ? " group has" : " groups have") +
      " competing notes. Review both versions below and keep the original files.");
    const list = el("log-conflict-list");
    for (const {group, incoming} of conflicts) {
      const block = node("details");
      const label = (side, positions) => positions.length ? side + " #" + positions.map(i => i+1).join(", #") : "";
      const source = [label("Here", group.here), label("Second", group.other)].filter(Boolean).join(" · ");
      block.append(node("summary", source));
      for (const [title, note] of [["Current", decisions.get(group)], ["Incoming", incoming]]) {
        block.append(node("strong", title + " · " + (note ? resolutionLabel(note) : "Cleared here")));
        if (note?.reason) {
          const text = node("p", note.reason);
          text.dir = "auto";
          block.append(text);
        }
      }
      list.append(block);
    }
    el("log-conflicts").hidden = false;
  }
  async function transferLog(file, merge = false) {
    if (loading) return logMessage("Wait for the notebook file to finish opening, then try again.");
    if (logBusy || !secondRows) return;
    const current = groups;
    let start = logRevision;
    const stale = () => current !== groups || start !== logRevision;
    const control = el(merge ? "merge-log" : file ? "open-log" : "save-log");
    const returnFocus = control === document.activeElement;
    logBusy = el("save-log").disabled = el("open-log").disabled = el("merge-log").disabled = true;
    logMessage(file ? "Checking the log…" : "Preparing the log…");
    try {
      if (!file) {
        const result = await resolutionFile(current, new Map(decisions));
        if (stale()) return;
        if (result.groups.some(unsupportedReason)) {
          return logMessage("Remove unsupported control characters from the notes before saving.");
        }
        const blob = encode(result);
        if (blob.size > logLimit) return logMessage("Log exceeds 8 MiB. Keep this tab open. Copy long notes elsewhere before shortening them.");
        download(blob, "-resolutions.json");
        const draft = result.format === "review-resolutions-v2"
          ? " Missing reasons are saved as drafts. Use this version of the notebook to reopen them." : "";
        return logMessage("Download requested. Choose Open log and select the saved file to verify it." + draft);
      }
      if (file.size > logLimit) throw new Error();
      const raw = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true}).decode(await file.arrayBuffer());
      if (stale()) return;
      const data = JSON.parse(raw);
      const legacy = data?.format === "review-resolutions-v1";
      if ((!legacy && data?.format !== "review-resolutions-v2") || !Array.isArray(data.groups) ||
          data.groups.length !== current.length) throw new Error();
      const incoming = new Map();
      data.groups.forEach(({outcome, reason}, i) => {
        if (!legacy && outcome === "needsReason") outcome = "resolved";
        if (!outcomes.has(outcome) || typeof reason !== "string" || unsupportedReason({reason})) throw new Error();
        if (outcome !== "open" || reason) incoming.set(current[i], {outcome, reason});
      });
      // Rebuild each pairing from the current notebooks. Comparing the entire
      // original file also rejects extra fields and repeated JSON members.
      const expected = await resolutionFile(current, incoming, legacy);
      if (stale()) return;
      if (raw !== JSON.stringify(expected)) throw new Error();
      if (merge) {
        // Validate the entire union before applying a single note. No silent
        // replacement, partial merges or combined logs too large to export.
        const combined = new Map(decisions);
        const conflicts = [];
        for (const [group, item] of incoming) {
          if (sameNote(decisions.get(group), item)) continue;
          if (decisions.has(group) || cleared.has(group)) conflicts.push({group, incoming: item});
          else combined.set(group, item);
        }
        if (conflicts.length) return showConflicts(conflicts);
        const added = combined.size - decisions.size;
        if (!added) return logMessage("No new notes to merge. Your log is unchanged.");
        const merged = await resolutionFile(current, combined);
        if (stale()) return;
        if (merged.groups.some(unsupportedReason))
          return logMessage("Nothing merged. Remove unsupported control characters from your notes before merging.");
        if (encode(merged).size > logLimit)
          return logMessage("Nothing merged. A combined log would exceed 8 MiB. Keep both originals.");
        for (const [group, item] of combined) {
          if (decisions.has(group)) continue;
          decisions.set(group, item);
          visibleOutcomes.get(group)?.();
        }
        start = ++logRevision;
        logChanged = true;
        progress();
        return logMessage("Merged " + added + (added === 1 ? " new group." : " new groups.") +
          " Save and reopen the combined log before leaving. Keep both originals.");
      }
      const caution = [...incoming.values()].some(needsReason)
        ? " Missing reasons are incomplete drafts. Add reasons before marking them resolved." : "";
      if (incoming.size === decisions.size && [...incoming].every(([g, item]) => sameNote(decisions.get(g), item))) {
        logChanged = false;
        progress();
        return logMessage("Log verified. Both sets of entries and all resolution notes match." + caution);
      }
      if ((logChanged || decisions.size || cleared.size) && !confirm("Replace your resolution log with this file? This replaces all current notes, including any missing from the file. Cancel and choose Merge log to combine separate work.")) {
        return logMessage("Open canceled. Your log is unchanged.");
      }
      decisions.clear();
      cleared.clear();
      for (const [g, item] of incoming) decisions.set(g, item);
      start = ++logRevision;
      logChanged = false;
      progress();
      showPage(offset);
      logMessage("Log opened. Both sets of completed entries match. Review the reasons before relying on them." + caution);
    } catch {
      if (!stale()) logMessage(merge
        ? "Nothing merged. Use an original log for the same two notebooks in the same order. Your notes are unchanged."
        : file
        ? "Could not open this log. Use the original file and the same two notebooks in the same order. Your notes are unchanged."
        : "Could not save this log. Keep the tab open and copy your notes before closing.");
    } finally {
      if (current === groups && stale()) logMessage("Your notes changed. Try again to include your latest edits.");
      logBusy = el("save-log").disabled = el("open-log").disabled = el("merge-log").disabled = false;
      if (returnFocus && current === groups && document.activeElement === document.body)
        control.focus({preventScroll: true});
    }
  }
  el("save-log").onclick = () => transferLog();
  el("open-log").onclick = () => el("log-file").click();
  el("log-file").onchange = event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (file) transferLog(file);
  };
  el("merge-log").onclick = () => el("merge-file").click();
  el("merge-file").onchange = event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (file) transferLog(file, true);
  };

  function showAnswers(parent, left, right, changes) {
    // Keep corresponding fields aligned on desktop. Label both sides so
    // the reading order still makes sense when columns stack on a phone.
    const sides = [];
    if (left !== undefined) sides.push(["here", "Here", left, rows[left]]);
    if (right !== undefined) sides.push(["other", "Second", right, secondRows[right]]);
    for (const key of comparisonFields) {
      const pair = node("div", "", sides.length === 2 ? "comparison-field pair" : "comparison-field");
      const different = changes.includes(key);
      if (different) pair.classList.add("different");
      for (const [side, label, index, row] of sides) {
        const dl = node("dl");
        const title = fields[key] || "Last recorded (UTC)";
        const dt = node("dt", title + " · " + label + " #" + (index + 1));
        if (different) dt.append(node("strong", " · Different"));
        const dd = node("dd", row[key] || "Not provided");
        dd.dir = key === "source_url" ? "ltr" : "auto";
        dd.dataset.side = side;
        dd.dataset.field = key;
        dl.append(dt, dd);
        pair.append(dl);
      }
      parent.append(pair);
    }
  }
  function comparisonGroup(group) {
    const details = node("details");
    details.dataset.status = group.status;
    const row = rows[group.here[0]] || secondRows[group.other[0]];
    const summary = node("summary");
    const extra = matchesFilter(group, "observed") ? " · Different observations" :
      group.unverified && group.status !== "unverified" ? " · Unverified" : "";
    summary.append(node("span", comparisonLabels[group.status] + extra, "comparison-flag"),
      node("bdi", row.claim_or_question));
    const badge = node("span", "", "resolution-badge");
    function syncBadge() {
      const item = decisions.get(group);
      badge.textContent = item ? " · " + resolutionLabel(item) : "";
    }
    visibleOutcomes.set(group, syncBadge);
    syncBadge();
    summary.append(badge);
    details.append(summary);
    details.ontoggle = () => {
      if (!details.isConnected || !details.open || details.childElementCount > 1) return;
      if (group.status === "ambiguous") {
        details.append(node("p", "Multiple candidates. Review each entry separately. No pair was chosen."));
        for (const side of ["here", "other"]) {
          const here = side === "here";
          for (const index of group[side]) {
            const item = node("details", "", "candidate");
            const header = node("summary", (here ? "Here" : "Second") + " #" + (index + 1) + " · ");
            const candidate = (here ? rows : secondRows)[index];
            header.append(node("bdi", candidate.source_revision), node("span", " · " + candidate.decision));
            item.append(header);
            item.ontoggle = () => {
              if (item.isConnected && item.open && item.childElementCount === 1) {
                showAnswers(item, here ? index : undefined, here ? undefined : index, []);
              }
            };
            details.append(item);
          }
        }
      } else {
        const changes = group.status === "version" ? ["source_revision"] : group.changes;
        showAnswers(details, group.here[0], group.other[0], changes);
      }
      addResolution(details, group, badge);
    };
    return details;
  }
  function matchesFilter(group, status) {
    // Observation text can differ whether the decisions agree or disagree.
    if (status === "observed") return (group.status === "changed" || group.status === "conflict") &&
      group.changes.includes("observed");
    return status === "all" || (status === "unverified" ? group.unverified : group.status === status);
  }
  function showPage(start, focus = false) {
    const visible = groups.filter(group => matchesFilter(group, filter.value));
    offset = start;
    const end = Math.min(start + pageSize, visible.length);
    visibleOutcomes.clear();
    el("comparison-list").replaceChildren(...visible.slice(start, end).map(comparisonGroup));
    el("comparison-page").textContent = "Showing " + (start + 1) + "–" + end + " of " +
      visible.length + (visible.length === 1 ? " group" : " groups");
    el("comparison-paging").hidden = visible.length <= pageSize;
    el("comparison-prev").disabled = start === 0;
    el("comparison-next").disabled = end === visible.length;
    if (focus) el("comparison-page").focus();
  }
  function refreshComparison(reset = false) {
    if (!secondRows) return;
    resetLog();
    groups = compareReviewRows(rows, secondRows);
    progress();
    const previous = reset ? "all" : filter.value;
    filter.replaceChildren();
    const counts = {};
    for (const [status, label] of Object.entries(comparisonLabels)) {
      const count = counts[status] = groups.filter(group => matchesFilter(group, status)).length;
      if (!count) continue;
      const option = node("option", label + " (" + count + ")");
      option.value = status;
      filter.append(option);
      if (previous === status) filter.value = status;
    }
    const comparable = counts.same + counts.changed + counts.conflict;
    const findingSummary = comparable
      ? comparable + (comparable === 1 ? " comparable pair" : " comparable pairs") +
        " · Different decisions: " + counts.conflict + " · Different observations: " + counts.observed
      : "No comparable findings";
    el("comparison-summary").textContent = rows.length + " here · " + secondRows.length +
      " in second backup · " + findingSummary;
    const warning = el("comparison-identical");
    const copies = overlappingEntries(secondRows);
    warning.hidden = !copies;
    warning.textContent = !copies ? "" : !completedDifference(secondRows)
      ? "The completed entries are identical, including roles, timestamps and order. You may have opened the same file twice. This cannot establish independent review."
      : copies + (copies === 1 ? " completed entry is" : " completed entries are") +
        " identical across the two files, including roles and timestamps. Check for copied entries. They cannot establish independent review.";
    showPage(0);
  }
  filter.onchange = () => showPage(0);
  el("comparison-prev").onclick = () => showPage(offset - pageSize, true);
  el("comparison-next").onclick = () => showPage(offset + pageSize, true);
  function clearComparison() {
    resetLog();
    secondRows = null;
    groups = [];
    offset = 0;
    el("comparison").hidden = el("comparison-jump").hidden = true;
    visibleOutcomes.clear();
    el("comparison-list").replaceChildren();
    filter.replaceChildren();
    el("comparison-identical").hidden = true;
    el("comparison-identical").textContent = "";
    el("comparison-summary").textContent = el("comparison-page").textContent = "";
  }
  el("close-comparison").onclick = () => {
    if (!mayDiscardLog()) return;
    clearComparison();
    el("compare").focus();
  };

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
        if (!mayDiscardLog(true)) return;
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
      const question = node("button", "Export question");
      question.type = "button";
      question.setAttribute("aria-describedby", "export-warning exchange-note");
      question.onclick = () => {
        if (!allowRecordedExport(i, questionFields)) return;
        // Start a fresh notebook. Use an allowlist so new answer fields stay private.
        const packet = exchange([]);
        for (const key of questionFields) {
          packet.draft[key] = row[key];
        }
        download(encode(packet), "-question.json");
        announce("Question requested. It includes the source, claim and check type only. Check those fields before sharing.");
      };
      const finding = node("button", "Export this finding");
      finding.type = "button";
      finding.setAttribute("aria-describedby", "export-warning exchange-note");
      finding.onclick = () => {
        if (!allowRecordedExport(i)) return;
        download(encode(exchange([row])), "-finding.json");
        announce("Finding requested for entry " + (i + 1) + " only, including its notes and role. Check the file before sharing. Nothing was sent.");
      };
      actions.append(edit, question, finding, remove);
      details.append(dl, actions);
      block.append(node("p", (i+1) + " · " + row.project + " · " + row.decision, "flag"), details);
      list.append(block);
    }
    el("summary").textContent = rows.length ? counts.matches + " matched · " + counts.differs +
        " differed · " + counts.unverified + " unverified" : "Your first entry will appear here.";
    update();
    refreshComparison();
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
    if (!mayDiscardLog(true)) return;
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
  // Keep the backup schema so a colleague can open a question or compare the
  // recorded results. Neither operation reads a private draft or a peer's data.
  function exchange(entries) {
    return {format, rows: entries, editing: null, draft: Object.fromEntries(names.map(key => [key, ""]))};
  }
  function allowRecordedExport(index = editing, fields = names) {
    if (editing === null || index !== editing || fields.every(k => rows[index][k] === input(k).value)) return true;
    if (confirm("Export the recorded version of entry " + (editing + 1) +
        "? It may include text you removed. Cancel and choose Update entry first to export your changes.")) return true;
    announce("Export canceled. Update the entry to use your changes.");
    return false;
  }
  el("share").onclick = () => {
    if (!allowRecordedExport()) return;
    download(encode(exchange(rows)), "-entries.json");
    announce("Copy requested for all " + rows.length + " completed entries, including notes and roles. Check the file before sharing. Nothing was sent.");
  };
  el("backup").onclick = () => {
    const value = state();
    if (!validBackup(value)) {
      announce("Some draft text cannot be saved. Check for unsupported control characters.");
      return;
    }
    const file = encode(value);
    if (file.size > backupLimit) {
      announce("This backup would exceed 5 MiB. Keep this tab open and copy your full draft elsewhere before shortening it.");
      return;
    }
    download(file, ".json");
    // Browsers cannot tell us whether the user kept the file.
    announce("Backup requested. Choose Verify backup and select the saved file before closing this tab.");
  };
  el("verify").onclick = () => el("verify-file").click();
  el("restore").onclick = () => el("file").click();
  el("compare").onclick = () => el("compare-file").click();
  el("question").onclick = () => el("question-file").click();
  async function openFile(event) {
    const verifying = event.target === el("verify-file");
    const question = event.target === el("question-file");
    const comparing = event.target === el("compare-file");
    const file = event.target.files[0];
    event.target.value = "";
    if (loading || !file) return;
    loading = true;
    el("verify").disabled = el("question").disabled = el("restore").disabled =
      el("compare").disabled = el("close-comparison").disabled = true;
    const failed = verifying ? "Could not verify this backup." : question ? "Could not open this question."
      : comparing ? "Could not compare this file." : "Could not open that backup.";
    const start = revision;
    const logStart = logRevision;
    const canceled = "Open canceled. Your entries, draft and comparison are unchanged.";
    announce(verifying ? "Checking backup…" : "Reading file…", false);
    try {
      if (file.size > backupLimit) throw new Error();
      let bytes;
      try {
        bytes = await file.arrayBuffer();
      } catch {
        announce(failed + " Your browser could not read the file. Keep this tab open and try a local copy. Your work is unchanged.", revision === start);
        return;
      }
      if (revision !== start || logStart !== logRevision) {
        announce("You made changes while the file was opening. Nothing was replaced. Choose the file again when ready.", false);
        return;
      }
      const raw = new TextDecoder("utf-8", {fatal:true}).decode(bytes);
      const data = JSON.parse(raw);
      if (!validBackup(data)) throw new Error();
      if (hasRepeatedKeys(raw, data)) {
        announce(failed + " The file repeats a field. Ask for a fresh export or try an earlier copy. Your work is unchanged.");
        return;
      }
      if (verifying) {
        const difference = backupDifference(data);
        if (difference) {
          announce("Backup does not match. " + difference + " Keep this tab open and save a new backup.");
        } else {
          hasChanges = false;
          update();
          announce("Backup verified. All entries and the current draft match this tab. Keep this file and any second reviewer’s file separately.");
        }
        return;
      }
      if (question) {
        // Reject completed notebooks and any answers hidden in a question.
        if (data.rows.length || names.some(key => questionFields.includes(key)
            ? problem(key, data.draft[key], true) : data.draft[key] !== "")) throw new Error();
        if ((editing !== null || names.some(k => input(k).value)) &&
            !confirm("Replace your current draft with this question? Completed entries will stay.")) return announce(canceled);
        editing = null;
        fill(data.draft);
        changed();
        announce("Question opened in a new draft. Check the source before visiting it. Your completed entries are unchanged.");
        return;
      }
      if (comparing) {
        if (!data.rows.length) {
          announce("This file has no completed entries to compare. Your notebook is unchanged.");
          return;
        }
        if (!mayDiscardLog()) return announce(canceled);
        secondRows = data.rows;
        el("notice").textContent = "";
        el("comparison").hidden = el("comparison-jump").hidden = false;
        refreshComparison(true);
        el("comparison-title").focus();
        return;
      }
      const prompt = secondRows
        ? "Replace the entries and draft in this tab and close the comparison? Save a backup first if you need them."
        : "Replace the entries and draft in this tab? Save a backup first if you need them.";
      if ((secondRows || !el("backup").disabled) && !confirm(prompt)) return announce(canceled);
      if (!mayDiscardLog()) return announce(canceled);
      clearComparison();
      rows = data.rows;
      editing = data.editing;
      fill(data.draft);
      hasChanges = false;
      revision++;
      render();
      announce("Backup opened. " + rows.length + " recorded. Any unfinished work is in the form.");
    } catch {
      const hint = question ? "Choose a file made with Export question." : "Choose an original notebook JSON backup.";
      announce(failed + " " + hint + " Your entries, draft and comparison are unchanged.");
    } finally {
      loading = false;
      el("question").disabled = el("restore").disabled = el("close-comparison").disabled = false;
      el("compare").disabled = typeof compareReviewRows !== "function";
      el("verify").disabled = el("backup").disabled;
    }
  }
  for (const id of ["file", "question-file", "verify-file", "compare-file"]) el(id).onchange = openFile;
  // Quote every cell and prefix potentially active spreadsheet values.
  // The JSON backup keeps the original text, including leading punctuation.
  function cell(text) {
    if (/^[\s\p{Cf}]*[=+@\-＝＋－＠]/u.test(text) || /^[\t\r\n]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  }
  el("csv").onclick = () => {
    if (!allowRecordedExport()) return;
    const text = [columns.join(","), ...rows.map(row => columns.map(key => cell(row[key])).join(","))].join("\r\n");
    download(new Blob(["\ufeff", text, "\r\n"], {type:"text/csv;charset=utf-8"}), ".csv");
    announce("CSV requested for " + rows.length + " completed entries. Save a backup to keep your draft and original formatting.");
  };
  window.addEventListener("beforeunload", event => {
    if (hasChanges || logChanged) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  el("question").disabled = el("restore").disabled = false;
  el("compare").disabled = typeof compareReviewRows !== "function";
  if (el("compare").disabled) el("compare-note").textContent = "Comparison could not load. Save your backup before reloading.";
  document.querySelector(".desk").hidden = false;
  render();

  // A shared exercise links to one built-in question. Never read free text
  // or a destination from the URL, or replace an existing draft on navigation.
  if (location.hash === "#try-bindsight" && el("backup").disabled) {
    // A shared link must not open a keyboard or scroll to a field on the way in.
    startFromSource("welcome", false);
    hasChanges = false;
    update();
    announce("Bindsight practice. Write your expectation first, then use View source to visit the welcome page. No answer has been filled in.", false);
    const notice = el("notice");
    notice.focus({preventScroll: true});
    function positionInstructions() {
      const box = notice.getBoundingClientRect();
      // Start at the first line when enlarged text needs more than one screen.
      const gap = Math.max(0, (innerHeight - box.height) / 2);
      window.scrollBy({top: box.top - gap, behavior: "instant"});
    }
    positionInstructions();
    // Loading the typefaces can reflow the whole header. Never pull a reader
    // back after they start interacting, even if the fonts arrive much later.
    if (document.fonts && document.fonts.status === "loading") {
      const pending = new AbortController();
      for (const type of ["pointerdown", "touchstart", "wheel", "keydown", "blur", "hashchange"]) {
        window.addEventListener(type, () => pending.abort(),
          {signal: pending.signal, passive: true, capture: true});
      }
      document.fonts.ready.then(() => {
        if (!pending.signal.aborted && document.activeElement === notice &&
            location.hash === "#try-bindsight") positionInstructions();
        pending.abort();
      });
    }
  }
})();
