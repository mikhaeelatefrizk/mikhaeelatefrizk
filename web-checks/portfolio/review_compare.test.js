"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const compare = require("../../portfolio/review-compare.js");

function note(overrides = {}) {
  return Object.freeze({
    reviewed_utc: "2026-01-01T00:00:00.000Z", reviewer_or_role: "First reader",
    project: "Notebook example", source_url: "https://example.invalid/item#table",
    source_revision: "1", source_location: "Table 1", claim_or_question: "Is the footnote present?",
    check_type: "source", expected: "A note", observed: "A note",
    decision: "matches", limitations: "One page", next_step: "Read the appendix",
    ...overrides
  });
}

function check(here, other) {
  const result = compare(Object.freeze(here), Object.freeze(other));
  for (const [side, rows] of Object.entries({here, other})) {
    const seen = result.flatMap(group => group[side]).sort((a, b) => a - b);
    assert.deepEqual(seen, rows.map((_, index) => index), "Every entry must appear exactly once");
  }
  return result;
}

test("answers are exact, with reviewer and timestamp kept out of the verdict", () => {
  const a = note(), b = note({reviewed_utc: "2026-01-02T00:00:00.000Z", reviewer_or_role: "قارئ"});
  assert.equal(check([a], [b])[0].status, "same");
  for (const [field, value] of Object.entries({
    check_type: "comparison", expected: "a note", observed: "ملاحظة\nثانية",
    limitations: "One page ", next_step: "Check the index"
  })) {
    const [item] = check([a], [note({[field]: value})]);
    assert.equal(item.status, "changed");
    assert.deepEqual(item.changes, [field]);
  }
  assert.equal(check([note({decision: "differs"})], [note({decision: "differs"})])[0].status, "same");
});

test("a conflict requires two explicit findings, never an unverified answer", () => {
  const yes = note(), no = note({decision: "differs", observed: "Missing"});
  const unknown = note({decision: "unverified"});
  const [conflict] = check([yes], [no]);
  assert.equal(conflict.status, "conflict");
  assert.deepEqual(conflict.changes, ["decision", "observed"]);
  for (const [a, b] of [[yes, unknown], [unknown, no], [unknown, unknown]]) {
    const [group] = check([a], [b]);
    assert.equal(group.status, "unverified");
    assert.equal(group.unverified, true);
  }
});

test("a different source, location or claim never becomes a disagreement", () => {
  assert.deepEqual(check([], []), []);
  for (const field of ["project", "source_url", "source_location", "claim_or_question"]) {
    const second = note({[field]: note()[field] + "2", decision: "unverified"});
    const [a, b] = check([note()], [second]);
    assert.equal(a.status, "onlyHere");
    assert.equal(b.status, "onlyOther");
    assert.equal(b.unverified, true);
  }
  // Literal delimiters, quotation marks and newlines must not collapse distinct claims.
  const first = note({source_location: "Table|A", claim_or_question: '"B"\nملاحظة'});
  const other = note({source_location: "Table", claim_or_question: 'A|"B"\nملاحظة'});
  assert.equal(check([first], [other]).length, 2);
});

test("version matching precedes comparisons, independent of capture order", () => {
  const one = note(), two = note({source_revision: "2"});
  const three = note({source_revision: "3", decision: "differs"});
  const [pair, mismatch] = check([one, two], [three, one]);
  assert.deepEqual([pair.status, pair.here, pair.other], ["same", [0], [1]]);
  assert.deepEqual([mismatch.status, mismatch.here, mismatch.other], ["version", [1], [0]]);
  assert.deepEqual(mismatch.changes, []);
  assert.equal(check([one, two], [three])[0].status, "ambiguous");
  assert.equal(check([three], [two, one])[0].status, "ambiguous");
});

test("duplicates remain unpaired, without obscuring a unique match at another revision", () => {
  const one = note(), two = note({source_revision: "2"});
  const pending = note({decision: "unverified"});
  const [many, pair] = check([one, two, pending], [two, one]);
  assert.equal(many.status, "ambiguous");
  assert.equal(many.unverified, true);
  assert.deepEqual(many.here, [0, 2]);
  assert.deepEqual(many.other, [1]);
  assert.equal(pair.status, "same");
  assert.equal(check([one], [one, one])[0].status, "ambiguous");
  assert.equal(check([one, one], [one, one]).length, 1);
});

test("the full notebook limit retains every row without a Cartesian product", () => {
  const rows = Array.from({length: 1000}, () => note());
  const groups = check(rows, rows);
  assert.equal(groups.length, 1);
  assert.equal(groups[0].status, "ambiguous");
  const other = rows.map((_, i) => note({source_location: "Appendix " + i}));
  assert.equal(check(rows, other).length, 2000);
});
