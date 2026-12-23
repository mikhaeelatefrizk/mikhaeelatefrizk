"use strict";

// Only validated, completed rows enter this function. Results reference original
// positions, never copies of notes or drafts. Keep every occurrence, even duplicates.
function compareReviewRows(here, other) {
  const answers = ["decision", "check_type", "expected", "observed", "limitations", "next_step"];
  const claims = new Map();
  function index(rows, side) {
    rows.forEach((row, position) => {
      // An array key avoids delimiter collisions in quoted or multiline claims.
      const key = JSON.stringify([row.project, row.source_url, row.source_location, row.claim_or_question]);
      if (!claims.has(key)) claims.set(key, new Map());
      const versions = claims.get(key);
      if (!versions.has(row.source_revision)) versions.set(row.source_revision, {here: [], other: []});
      versions.get(row.source_revision)[side].push(position);
    });
  }
  index(here, "here");
  index(other, "other");

  const groups = [];
  function add(left, right, status) {
    const unverified = left.some(i => here[i].decision === "unverified") ||
      right.some(i => other[i].decision === "unverified");
    let changes = [];
    if (!status) {
      // A shared answer is not evidence that the check itself succeeded.
      const a = here[left[0]], b = other[right[0]];
      changes = answers.filter(key => a[key] !== b[key]);
      if (unverified) status = "unverified";
      else if (a.decision !== b.decision) status = "conflict";
      else status = changes.length ? "changed" : "same";
    }
    groups.push({here: left, other: right, status, unverified, changes});
  }

  for (const versions of claims.values()) {
    const left = [], right = [];
    // Reserve exact versions first, independently of file order. A duplicate
    // group cannot supply a spare candidate for a different revision.
    for (const pair of versions.values()) {
      if (pair.here.length && pair.other.length) {
        const unique = pair.here.length === 1 && pair.other.length === 1;
        add(pair.here, pair.other, unique ? null : "ambiguous");
      } else {
        left.push(...pair.here);
        right.push(...pair.other);
      }
    }
    if (left.length && right.length) {
      add(left, right, left.length === 1 && right.length === 1 ? "version" : "ambiguous");
    } else {
      for (const position of left) add([position], [], "onlyHere");
      for (const position of right) add([], [position], "onlyOther");
    }
  }
  return groups;
}

if (typeof module !== "undefined" && module.exports) module.exports = compareReviewRows;
