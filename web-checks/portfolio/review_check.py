"""Guest-only notebook checks. Downloads and uploads use fictional notes."""

import csv
import io
import json
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from playwright.sync_api import Page, expect

from build_sources import REVISION as SOURCE_REVISION

COLUMNS = (Path(__file__).resolve().parents[2] / "review-record.csv").read_text(
    encoding="utf-8-sig"
).splitlines()[0].split(",")
GITHUB = "https://github.com/mikhaeelatefrizk/"
ORIGINAL_REVISION = "4f9f18e06c7be0bd48bb15244f11d8aa2fd01819"
OMISSION_REVISION = "7948207a06b5612f10db167f2a80267f3932b72b"
INTERVAL_REVISION = "5327d047a408ff657d7ba95c8aac231c6a2d49fa"
WEIGHT_REVISION = "04c332f5fda547db6b2cae3ee59f0e705483e7fd"
SENSITIVITY_REVISION = "99d865ec46366e5e2c6ab43524fd110e329c64d2"
SOURCES = {
    "paper": "https://doi.org/10.5281/zenodo.22306449",
    "contrasts": GITHUB + "affect-labeling-review/blob/{revision}/meta-analysis/contrast_sources.csv",
    "audit": GITHUB + "affect-labeling-review/blob/{revision}/data/screening/match_audit.csv",
    "sensitivity": GITHUB + "affect-labeling-review/blob/{revision}/meta-analysis/assumption_sensitivity.csv",
    "omission": GITHUB + "affect-labeling-review/blob/{revision}/meta-analysis/tabibnia_omission_v1.csv",
    "intervals": GITHUB + "affect-labeling-review/blob/{revision}/meta-analysis/estimator_intervals_v1.csv",
    "joint": GITHUB + "affect-labeling-review/blob/{revision}/meta-analysis/source_sensitivity_v1.csv",
    "weights": GITHUB + "affect-labeling-review/blob/{revision}/meta-analysis/study_weights_v1.csv",
    "evidarium": "https://evidarium.mikhaeelatef.chatgpt.site/guide#export-references",
    "checks": "https://dnase.vercel.app/files",
    "welcome": "https://bindsight-research.mikhaeelatef.chatgpt.site/",
    "viewer": GITHUB + "bindsight/blob/{revision}/docs/validation-status.md",
    "samples": GITHUB + "gulf-genomics-portfolio/tree/{revision}",
}
QUESTIONS = {
    "sensitivity": (SENSITIVITY_REVISION, "Assumption checks",
                    "Which of the 16 prediction intervals include zero? Check pi_lo and pi_hi for each paired_r and Kircanski comparison."),
    "omission": (OMISSION_REVISION, "Paired omissions",
                 "In which rows, if any, does omitting Tabibnia change whether the prediction interval includes zero?"),
    "intervals": (INTERVAL_REVISION, "Confidence intervals",
                  "At r = 0.5 with exposure only and Tabibnia omitted, which DL confidence intervals for the mean include zero? Record the bounds and explain what changes when you switch the interval method."),
    "joint": (SOURCE_REVISION, "Source sensitivity",
              "How does omitting the three studies with unresolved inputs change the mean and 95% interval? Record your settings, both rows and what remains uncertain."),
    "weights": (WEIGHT_REVISION, "Study weights",
                "Within each fit, which study has the largest weight_percent? What is the sum of g_contribution for that fit?"),
}

# Escaped spreadsheet cells are specified independently of the site's implementation.
PREFIX = {"reviewer_or_role", "project", "source_revision", "expected", "limitations", "next_step"}
ENTRY = {
    "reviewer_or_role": "@reviewer",
    "project": "=Demo",
    "source_url": "https://example.invalid/notes",
    "source_revision": "+12",
    "claim_or_question": 'هل يظهر العنوان "Café", مرتين؟',
    "source_location": "Appendix 3",
    "expected": "  -2",
    "observed": 'One line, "quoted"\nسطر ثانٍ — café',
    "check_type": "comparison",
    "decision": "unverified",
    "limitations": "\u200b=2+2",
    "next_step": "＝3+4",
}
PRIVATE_NOTE = 'draft-only-b80c72, "مراجعة"\n' + "x" * 180


@contextmanager
def confirm_once(page, prompt, *, accept=True):
    confirmations = []

    def answer(dialog):
        confirmations.append((dialog.type, dialog.message))
        if accept:
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", answer)
    try:
        yield
    finally:
        page.remove_listener("dialog", answer)
    assert len(confirmations) == 1
    kind, text = confirmations[0]
    assert kind == "confirm" and text.startswith(prompt)


def download(page, button, extension):
    with page.expect_download() as pending:
        page.get_by_role("button", name=button, exact=True).click()
    item = pending.value
    try:
        assert item.suggested_filename.endswith(extension)
        assert item.failure() is None
        return item.path().read_bytes()
    finally:
        item.delete()


def restore(page, raw):
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Open backup").click()
    chooser.value.set_files({"name": "review.json", "mimeType": "application/json", "buffer": raw})
    expect(page.locator("#restore")).to_be_enabled()


def check_layout(page, *, text_size=None):
    # Wait for the requested text size. A pending CSS transition can leave a
    # 200% text test measuring the original layout even after fonts are ready.
    page.evaluate("document.fonts.ready")
    if text_size is not None:
        expect(page.locator("html")).to_have_css("font-size", text_size)
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        assert page.evaluate("""() => ({
            width: innerWidth, height: innerHeight, font: getComputedStyle(document.documentElement).fontSize
        })""") == {**page.viewport_size, "font": text_size}
    assert page.evaluate("""() => {
        const nodes = document.querySelectorAll('main, header, section, aside, summary, dd, button, select');
        return document.documentElement.scrollWidth <= innerWidth + 1 && [...nodes].every(el => {
            const rect = el.getBoundingClientRect();
            return rect.left >= -1 && rect.right <= innerWidth + 1;
        });
    }"""), "Notebook content extends beyond the viewport"


def check_guide(target, revision):
    """The selected record and its interpretation must refer to the same revision."""
    guide = (Path(__file__).resolve().parents[2] / "RESEARCH.md").read_text(encoding="utf-8")
    assert f"]({target})" in guide, f"Missing or stale notebook reference in guide: {target}"
    if target.startswith(GITHUB):
        project = target.removeprefix(GITHUB).split("/")[0]
        versions = set(re.findall(re.escape(GITHUB + project) + r"/(?:blob|tree)/([\w.-]+)", guide))
        expected = {revision}
        if project == "affect-labeling-review":
            expected = {ORIGINAL_REVISION, SENSITIVITY_REVISION, OMISSION_REVISION, INTERVAL_REVISION, WEIGHT_REVISION,
                        SOURCE_REVISION}
            for key, (pin, label, _) in QUESTIONS.items():
                table = SOURCES[key].format(revision=pin)
                assert f"]({table})" in guide, f"Missing or stale {label} table"
                assert f"**Affect labeling · {label}**" in guide
        assert versions == expected, f"Unexpected guide revisions for {project}: {versions}"


def check_sources(page):
    # This tab was opened just before midnight UTC. Only picking a live
    # source should supply the new day, never opening an existing backup.
    page.clock.fast_forward(15 * 60 * 1000)
    link = page.locator("#visit")
    starter = page.locator("#starter")
    for index, (key, address) in enumerate(SOURCES.items()):
        if index:
            with confirm_once(page, "Replace the project"):
                starter.select_option(key)
        else:
            starter.select_option(key)
        revision = page.locator("[name=source_revision]").input_value()
        if "{revision}" in address:
            assert re.fullmatch("[0-9a-f]{40}", revision)
            assert len(set(revision)) > 1, "Replace the placeholder revision before publishing"
            if key in ("contrasts", "audit"):
                assert revision == ORIGINAL_REVISION
            if key in QUESTIONS:
                assert revision == QUESTIONS[key][0]
                expect(page.locator("[name=claim_or_question]")).to_have_value("")
                expect(page.locator("[name=observed]")).to_have_value(PRIVATE_NOTE)
        elif key == "paper":
            assert revision == "1.1.1"
        else:
            assert revision == "2026-12-23", (key, revision)
        if key in ("checks", "evidarium"):
            label = "Large files" if key == "checks" else "Export references from a personal review"
            expect(page.locator("[name=source_location]")).to_have_value(label)
        target = address.format(revision=revision)
        check_guide(target, revision)
        expect(page.locator("[name=source_url]")).to_have_value(target)
        expect(link).to_be_visible()
        expect(link).to_have_attribute("href", target)
        expect(link).to_have_attribute("target", "_blank")
        assert {"noopener", "noreferrer"} <= set(link.get_attribute("rel").split())
    page.locator("[name=source_url]").fill("http://example.invalid/notes")
    expect(link).to_be_hidden()
    assert link.get_attribute("href") is None


def check_csv(page, saved):
    exported = download(page, "Export CSV", ".csv")
    rows = list(csv.reader(io.StringIO(exported.decode("utf-8-sig"), newline=""), strict=True))
    assert rows == [COLUMNS, [("'" if k in PREFIX else "") + saved[k] for k in COLUMNS]]


def check_draft_limits(page, original):
    # A bulk insertion exercises native maxlength truncation. Assigning .value
    # programmatically would bypass that failure in some browser engines.
    observed = page.locator("[name=observed]")
    revision = page.locator("[name=source_revision]")
    source = page.locator("[name=source_url]")
    revision.fill("2024-04-09")
    full = "x" * 2998 + "; observation was withdrawn — سُحبت"
    observed.fill("")
    observed.focus()
    page.keyboard.insert_text(full)
    expect(observed).to_have_value(full)
    expect(observed).to_have_attribute("aria-invalid", "true")
    warning = page.locator("#length-observed")
    expect(warning).to_be_visible()
    expect(warning).to_contain_text("3000")
    expect(observed).to_have_attribute("aria-describedby", "length-observed")
    page.locator("#record").click()
    expect(observed).to_be_focused()
    expect(page.locator("#count")).to_have_text("1")
    check_layout(page)

    address = "https://example.invalid/" + "q" * 2048 + "/final"
    source.fill(address)
    expect(source).to_have_value(address)
    expect(page.locator("#visit")).to_be_hidden()
    expect(page.locator("#length-source_url")).to_contain_text("2048")
    raw = download(page, "Save backup", ".json")
    data = json.loads(raw)
    assert data["editing"] == 0 and data["rows"] == [original]
    assert data["draft"]["observed"] == full and data["draft"]["source_url"] == address
    with confirm_once(page, "Export the recorded version"):
        assert json.loads(download(page, "Share copy", "-entries.json"))["rows"] == [original]
    # Limits still apply to complete records, including records in imports.
    invalid = dict(data, rows=[dict(original, observed=full)])
    restore(page, json.dumps(invalid).encode())
    expect(page.locator("#notice")).to_contain_text("Could not open")
    expect(observed).to_have_value(full)
    observed.fill("Later edit")
    with confirm_once(page, "Replace the entries"):
        restore(page, raw)
    expect(observed).to_have_value(full)
    expect(warning).to_be_visible()
    expect(revision).to_have_value("2024-04-09")
    expect(source).to_have_value(address)
    expect(page.locator("#visit")).to_be_hidden()
    source.fill(original["source_url"])
    expect(page.locator("#visit")).to_be_visible()
    observed.fill("x" * 3000)
    expect(warning).to_be_hidden()
    assert page.locator("#entry").evaluate("form => form.checkValidity()")
    revision.fill(original["source_revision"])


def check_notes(page):
    # An incomplete first draft can be reopened before any row exists.
    observed = page.locator("[name=observed]")
    notice = page.locator("#notice")
    observed.fill(PRIVATE_NOTE)
    first = download(page, "Save backup", ".json")
    assert json.loads(first) == {
        "format": "review-notebook-v1", "rows": [], "editing": None,
        "draft": dict(dict.fromkeys(ENTRY, ""), observed=PRIVATE_NOTE),
    }
    observed.fill("Later text")
    with confirm_once(page, "Replace the entries"):
        restore(page, first)
    expect(notice).to_contain_text("Backup opened")
    expect(observed).to_have_value(PRIVATE_NOTE)
    expect(page.locator("#count")).to_have_text("0")
    expect(page.locator("#csv")).to_be_disabled()
    check_sources(page)
    expect(observed).to_have_value(PRIVATE_NOTE)
    for key, value in ENTRY.items():
        field = page.locator(f"#entry [name={key}]")
        if key in {"check_type", "decision"}:
            field.select_option(value)
        else:
            field.fill(value)
    expect(page.locator("#csv")).to_be_disabled()
    page.get_by_role("button", name="Add entry").click()
    expect(notice).to_contain_text("Entry added")
    expect(page.locator("#count")).to_have_text("1")
    page.locator("#list summary").click()
    expect(page.locator("#list dd").filter(has_text="سطر")).to_have_text(ENTRY["observed"])
    check_layout(page)
    page.get_by_role("button", name="Edit", exact=True).click()
    expect(page.locator("#entry-title")).to_be_focused()
    saved_row, = json.loads(download(page, "Save backup", ".json"))["rows"]
    check_draft_limits(page, saved_row)
    observed.fill(PRIVATE_NOTE)
    page.locator("[name=decision]").select_option("differs")
    draft = dict(ENTRY, observed=PRIVATE_NOTE, decision="differs")
    raw = download(page, "Save backup", ".json")
    backup = json.loads(raw)
    stamp = backup["rows"][0]["reviewed_utc"]
    assert stamp.endswith("Z")
    datetime.fromisoformat(stamp)
    original = dict(ENTRY, reviewed_utc=stamp)
    assert backup == {
        "format": "review-notebook-v1", "rows": [original], "editing": 0, "draft": draft,
    }
    # An unfinished edit belongs to the JSON backup only.
    with confirm_once(page, "Export the recorded version"):
        check_csv(page, original)
    damaged = dict(backup, rows=[dict(original, source_url="http://example.invalid/")])
    for invalid in (raw[:-1], json.dumps(damaged).encode()):
        restore(page, invalid)
        expect(notice).to_contain_text("Could not open")
        expect(observed).to_have_value(PRIVATE_NOTE)
        assert json.loads(download(page, "Save backup", ".json")) == backup

    observed.fill("This later change should disappear.")
    with confirm_once(page, "Replace the entries"):
        restore(page, raw)
    expect(notice).to_contain_text("Backup opened")
    for key, value in draft.items():
        expect(page.locator(f"#entry [name={key}]")).to_have_value(value)
    page.get_by_role("button", name="Update entry").click()
    expect(notice).to_contain_text("Entry updated")
    expect(page.locator("#summary")).to_have_text("0 matched · 1 differed · 0 unverified")
    expect(page.locator("#count")).to_have_text("1")
    page.locator("#list summary").click()
    expect(page.locator("#list dd").filter(has_text="draft-only")).to_have_text(PRIVATE_NOTE)
    check_layout(page)
    saved = download(page, "Save backup", ".json")
    state = json.loads(saved)
    assert state["editing"] is None and state["draft"] == dict.fromkeys(ENTRY, "")
    assert state["rows"] == [dict(draft, reviewed_utc=state["rows"][0]["reviewed_utc"])]
    check_csv(page, state["rows"][0])
    # Restore via the same UI so the page ends clean, including its unload guard.
    with confirm_once(page, "Replace the entries"):
        restore(page, saved)
    expect(notice).to_contain_text("Backup opened")
    expect(page.locator("#draft")).to_be_empty()


def compare(page, raw):
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Compare backup", exact=True).click()
    chooser.value.set_files({"name": "other.json", "mimeType": "application/json", "buffer": raw})
    expect(page.locator("#compare")).to_be_enabled()


def verify_copy(page, raw, expected):
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Verify backup", exact=True).click()
    chooser.value.set_files({"name": "saved.json", "mimeType": "application/json", "buffer": raw})
    expect(page.locator("#verify")).to_be_enabled()
    expect(page.locator("#notice")).to_contain_text(expected)


def check_saved_copy(page, before, incoming, question, open_question):
    """A damaged file must never replace a draft or hide a disagreement."""
    notice = page.locator("#notice")
    group = page.locator("#comparison-list > details")
    saved = json.dumps(before, sort_keys=True, indent=2, ensure_ascii=False).encode()
    for candidate, reason in (
        (dict(before, draft=dict(before["draft"], observed="stale")), "draft differs"),
        (dict(before, editing=None), "entry being edited differs"),
        (dict(before, rows=[dict(before["rows"][0], reviewed_utc="2020-01-01T00:00:00.000Z")]), "Entry 1 differs"),
        (json.loads(question), "number of entries differs"),
    ):
        verify_copy(page, json.dumps(candidate).encode(), reason)
        expect(group).to_have_attribute("data-status", "conflict")
    verify_copy(page, saved, "Backup verified")
    expect(group).to_have_attribute("data-status", "conflict")
    expect(page.get_by_role("button", name="Update entry")).to_be_visible()

    # JSON.parse keeps the last occurrence, including escaped names.
    # Include duplicates where the retained value would still match.
    repeated = saved.replace(b'"draft":', b'"dr\\u0061ft": {}, "draft":', 1)
    assert repeated != saved and json.loads(repeated) == before
    verify_copy(page, repeated, "repeats a field")
    restore(page, repeated)
    expect(notice).to_contain_text("repeats a field")
    hidden = question.replace(b'"observed":', b'"observed":"private","obs\\u0065rved":', 1)
    assert hidden != question and json.loads(hidden) == json.loads(question)
    open_question(hidden)
    expect(notice).to_contain_text("repeats a field")
    peer = json.dumps(incoming).replace('"decision": "matches"', '"decision":"matches","decis\\u0069on":"differs"', 1)
    assert json.loads(peer)["rows"][0]["decision"] == "differs"
    compare(page, peer.encode())
    expect(notice).to_contain_text("repeats a field")
    expect(group).to_have_attribute("data-status", "conflict")
    assert json.loads(download(page, "Save backup", ".json")) == before


def check_exchange(page):
    # The earlier exercise leaves one recorded finding here. Start another
    # private edit, then export the recorded question and answers separately.
    blank = dict.fromkeys(ENTRY, "")
    notice = page.locator("#notice")
    page.locator("#list summary").click()
    page.get_by_role("button", name="Edit", exact=True).click()
    page.locator("[name=observed]").fill("unsaved local edit")
    before = json.loads(download(page, "Save backup", ".json"))
    row, = before["rows"]
    question = download(page, "Export question", "-question.json")
    public = ("project", "source_url", "source_revision", "source_location", "claim_or_question", "check_type")
    assert json.loads(question) == dict(before, editing=None, rows=[], draft={
        **blank, **{key: row[key] for key in public}
    })
    with confirm_once(page, "Export the recorded version"):
        share = download(page, "Share copy", "-entries.json")
    assert json.loads(share) == dict(before, editing=None, draft=blank)

    def open_question(raw):
        with page.expect_file_chooser() as chooser:
            page.locator("#question").click()
        chooser.value.set_files({"name": "question.json", "mimeType": "application/json", "buffer": raw})
        expect(page.locator("#question")).to_be_enabled()

    # A colleague may send the wrong file. Never import their answers as a question.
    open_question(share)
    expect(notice).to_contain_text("Could not open this question")
    contaminated = json.loads(question)
    contaminated["draft"]["expected"] = "This should never be imported."
    open_question(json.dumps(contaminated).encode())
    expect(notice).to_contain_text("Could not open this question")
    with confirm_once(page, "Replace your current draft", accept=False):
        open_question(question)
    expect(notice).to_contain_text("Open canceled")
    assert json.loads(download(page, "Save backup", ".json")) == before
    with confirm_once(page, "Replace your current draft"):
        open_question(question)
    expect(notice).to_contain_text("Question opened")
    assert json.loads(download(page, "Save backup", ".json")) == dict(json.loads(question), rows=[row])
    with confirm_once(page, "Replace the entries"):
        restore(page, json.dumps(before).encode())
    expect(notice).to_contain_text("Backup opened")

    peer_text = 'ملاحظة <em>plain text</em> ' + 'x' * 300
    other = dict(row, reviewer_or_role="Peer", decision="matches", observed=peer_text)
    incoming = dict(before, rows=[other], draft=dict(blank, observed="unsaved peer edit"))
    compare(page, json.dumps(incoming).encode())
    panel = page.locator("#comparison")
    groups = panel.locator("#comparison-list > details")
    expect(page.locator("#comparison-title")).to_be_focused()
    expect(groups).to_have_attribute("data-status", "conflict")
    groups.locator("summary").click()
    expect(groups.locator("[data-field=observed][data-side=other]")).to_have_text(peer_text)
    expect(groups.locator("[data-field=observed][data-side=here]")).to_have_text(row["observed"])
    expect(groups.locator("em, a")).to_have_count(0)
    expect(panel).not_to_contain_text("unsaved")
    check_layout(page)
    check_saved_copy(page, before, incoming, question, open_question)
    for invalid in (b"{", b"\xff", b"0" * (5 * 1024 * 1024 + 1)):
        compare(page, invalid)
        expect(notice).to_contain_text("Could not compare")
        expect(groups).to_have_attribute("data-status", "conflict")
    compare(page, question)
    expect(notice).to_contain_text("no completed entries")
    expect(groups).to_have_attribute("data-status", "conflict")
    assert json.loads(download(page, "Save backup", ".json")) == before
    with confirm_once(page, "Export the recorded version"):
        assert json.loads(download(page, "Share copy", "-entries.json")) == json.loads(share)
    with confirm_once(page, "Export the recorded version"):
        check_csv(page, row)

    # Check ambiguity, revision and missing records, including page boundaries.
    def rows_file(entries):
        return json.dumps(dict(before, rows=entries, editing=None, draft=blank)).encode()

    compare(page, rows_file([row, other]))
    expect(groups).to_have_attribute("data-status", "ambiguous")
    groups.locator("summary").click()
    expect(groups.locator("details")).to_have_count(3)
    compare(page, rows_file([dict(row, source_revision="different")]))
    expect(groups).to_have_attribute("data-status", "version")
    compare(page, rows_file([dict(row, decision="unverified")]))
    expect(groups).to_have_attribute("data-status", "unverified")
    expect(page.locator("#comparison-summary")).to_contain_text("No comparable findings")
    expect(page.locator("#comparison-filter option[value=observed]")).to_have_count(0)
    compare(page, rows_file([dict(row, check_type="other")]))
    expect(groups).to_have_attribute("data-status", "changed")
    compare(page, rows_file([dict(row, source_location=f"Other {n}") for n in range(20)]))
    expect(groups).to_have_count(20)
    page.locator("#comparison-next").click()
    expect(groups).to_have_count(1)
    expect(groups).to_have_attribute("data-status", "onlyOther")
    small_screen = page.viewport_size and page.viewport_size["width"] < 500
    if small_screen:
        previous = page.viewport_size
        page.set_viewport_size({"width": 320, "height": 568})
        page.locator("#comparison-filter").select_option("onlyOther")
        page.locator("html").evaluate("el => el.style.fontSize = '200%'")
        expect(page.locator("#comparison-filter")).to_have_value("onlyOther")
        check_layout(page, text_size="32px")
        # Firefox uses a native single-line control. Test bounds in all
        # engines and the WebKit-specific cause even after the grid settles.
        for selector in ("#starter", '[name="check_type"]', "#comparison-filter"):
            control = page.locator(selector)
            expect(control).to_be_visible()
            if page.context.browser.browser_type.name == "webkit":
                expect(control).to_have_css("white-space", "normal")
        page.locator("html").evaluate("el => el.style.removeProperty('font-size')")
        page.set_viewport_size(previous)
    page.locator("#comparison-filter").select_option("onlyHere")
    expect(groups).to_have_attribute("data-status", "onlyHere")
    check_layout(page, text_size="16px" if small_screen else None)
    compare(page, share)
    expect(groups).to_have_attribute("data-status", "same")
    identical = page.locator("#comparison-identical")
    expect(identical).to_be_visible()
    expect(identical).to_contain_text("The completed entries are identical")
    expect(identical).to_contain_text("independent")
    page.get_by_role("button", name="Update entry", exact=True).click()
    expect(groups).to_have_attribute("data-status", "changed")
    expect(identical).to_be_hidden()
    page.locator("#close-comparison").click()
    expect(panel).to_be_hidden()
    expect(groups).to_have_count(0)
    expect(page.locator("#compare")).to_be_focused()
    compare(page, share)
    with confirm_once(page, "Replace the entries"):
        restore(page, question)
    expect(panel).to_be_hidden()
    expect(groups).to_have_count(0)
    expect(page.locator("#share")).to_be_disabled()
    for key, value in json.loads(question)["draft"].items():
        expect(page.locator(f"#entry [name={key}]")).to_have_value(value)
    with confirm_once(page, "Replace the entries"):
        restore(page, share)
    expect(page.locator("#count")).to_have_text("1")
    expect(page.locator("#draft")).to_be_empty()


def check_resolution_log(page, local, peer):
    """Two reviewers' saved answers stay intact while a separate log tracks follow-up."""
    panel = page.locator("#comparison")
    filters = panel.locator("#comparison-filter")
    groups = panel.locator("#comparison-list > details")
    close = panel.locator("#close-comparison")
    reminder = panel.locator("#log-reminder")
    message = panel.locator("#log-message")
    count = panel.locator("#log-count[role=status]")
    discard = "Discard the changes in your resolution log?"
    follow_up = "Check the weekday key.\nراجع جدول يوم الاثنين."
    settled = "The desk used a different timetable."

    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()

    def fingerprint(rows):
        return sha256(encode([[row[k] for k in COLUMNS] for row in rows])).hexdigest()

    def log_file(payload):
        return encode(dict(payload, checksum=sha256(encode(payload)).hexdigest()))

    def open_log(raw, *, merge=False):
        action = panel.get_by_role("button", name="Merge log" if merge else "Open log", exact=True)
        with page.expect_file_chooser() as chooser:
            action.press("Enter")
        assert chooser.value.element.get_attribute("id") == ("merge-file" if merge else "log-file")
        chooser.value.set_files({"name": "transit-resolutions.json", "mimeType": "application/json", "buffer": raw})
        expect(action).to_be_enabled()
        expect(action).to_be_focused()

    def fields(index):
        group = groups.nth(index)
        if not group.evaluate("el => el.open"):
            group.locator("summary").first.click()
        return group.locator(".resolution select"), group.locator(".resolution textarea")

    # The first visible group is Fir (#2). Filtering must not redirect it to Oak (#1).
    expect(filters).to_have_value("observed")
    expect(count).to_have_text("0 of 6 groups resolved · 0 flagged for recheck")
    state, reason = fields(0)
    expect(state).to_have_value("open")
    expect(state).to_have_accessible_name("Review outcome")
    expect(reason).to_have_accessible_name("Reason, evidence or next step")
    state.select_option("recheck")
    reason.fill(follow_up)
    expect(reminder).to_be_visible()
    filters.select_option("conflict")
    state, reason = fields(0)
    expect(reason).to_have_value("")
    state.select_option("resolved")
    expect(count).to_have_text("0 of 6 groups resolved · 1 flagged for recheck · 1 still needs a reason")
    # Preserve unfinished work without reporting a resolved finding in JSON.
    pending = download(page, "Save log", "-resolutions.json")
    staged = json.loads(pending)
    assert staged.pop("checksum") == sha256(encode(staged)).hexdigest()
    assert staged["format"] == "review-resolutions-v2"
    assert staged["groups"][0]["outcome"] == "needsReason" and staged["groups"][0]["reason"] == ""
    open_log(pending)
    expect(message).to_contain_text("incomplete drafts")
    reason.fill(settled)
    expect(count).to_have_text("1 of 6 groups resolved · 1 flagged for recheck")
    check_layout(page)

    # Build the expected file from the fixture, including hidden and ambiguous groups.
    # Byte equality also rules out any additional source text, roles, answers or drafts.
    records = [
        ("conflict", ["decision", "expected"], "resolved", settled),
        ("changed", ["observed"], "recheck", follow_up),
        ("conflict", ["decision", "observed"], "open", ""),
        ("unverified", ["decision", "observed"], "open", ""),
        ("version", [], "open", ""),
        ("ambiguous", [], "open", ""),
    ]
    expected = dict(format="review-resolutions-v1", here=fingerprint(local["rows"]),
                    second=fingerprint(peer["rows"]), groups=[
                        dict(here=[i], second=[i] if i != 6 else [6, 7], status=status,
                             differences=diff, outcome=outcome, reason=note)
                        for i, (status, diff, outcome, note) in enumerate(records, 1)
                    ])
    raw = download(page, "Save log", "-resolutions.json")
    assert raw == log_file(expected)
    assert json.loads(download(page, "Save backup", ".json")) == local
    # Requesting a download cannot prove it was saved. Closing still requires consent.
    with confirm_once(page, discard, accept=False):
        compare(page, encode(dict(peer, rows=peer["rows"][:1])))
    expect(filters).to_have_value("conflict")
    expect(groups).to_have_count(2)
    with confirm_once(page, discard, accept=False):
        close.click()
    expect(panel).to_be_visible()
    expect(reason).to_have_value(settled)
    open_log(raw)
    expect(message).to_contain_text("Log verified.")
    expect(reminder).to_be_hidden()

    # The second person worked on Pine, leaving Fir blank. Oak was already
    # identical. A successful union must preserve Fir, even behind a filter.
    parallel = json.loads(encode(expected))
    parallel["groups"][1].update(outcome="open", reason="")
    parallel["groups"][2].update(outcome="resolved", reason="Pine uses a weekday timetable.")
    combined = json.loads(encode(expected))
    combined["groups"][2] = parallel["groups"][2]
    second_choice, second_reason = fields(1)
    expect(second_choice).to_have_value("open")
    # Pasted control characters in an existing reason would prevent export.
    # A disjoint incoming note must remain unapplied until saving is possible.
    disjoint = json.loads(encode(parallel))
    disjoint["groups"][0].update(outcome="open", reason="")
    # Firefox's keyboard input filters DEL. Set the pasted value explicitly
    # and dispatch the same input event on the public field in every engine.
    reason.evaluate("""(field, value) => {
        field.value = value;
        field.dispatchEvent(new Event('input', {bubbles:true}));
    }""", settled + "\u007f")
    expect(reason).to_have_value(settled + "\u007f")
    open_log(log_file(disjoint), merge=True)
    expect(message).to_contain_text("Nothing merged. Remove unsupported control characters")
    expect(second_choice).to_have_value("open")
    expect(second_reason).to_have_value("")
    expect(reason).to_have_value(settled + "\u007f")
    expect(count).to_have_text("1 of 6 groups resolved · 1 flagged for recheck")
    expect(reminder).to_be_visible()
    reason.fill(settled)
    open_log(log_file(parallel), merge=True)
    expect(message).to_contain_text("Merged 1 new group")
    expect(count).to_have_text("2 of 6 groups resolved · 1 flagged for recheck")
    expect(filters).to_have_value("conflict")
    expect(reason).to_be_visible()
    expect(reason).to_have_value(settled)
    expect(second_reason).to_be_visible()
    expect(second_reason).to_have_value(parallel["groups"][2]["reason"])
    expect(second_choice).to_have_value("resolved")
    open_log(log_file(parallel), merge=True)
    expect(message).to_contain_text("No new notes")
    expect(reminder).to_be_visible()
    union = download(page, "Save log", "-resolutions.json")
    assert union == log_file(combined)
    open_log(union)
    expect(reminder).to_be_hidden()

    # Even a valid, compatible fourth note cannot be applied when another
    # group conflicts. Report the precise positions and both reasons as text.
    contested = json.loads(encode(parallel))
    contested["groups"][0].update(reason="<b>Different desk</b>")
    contested["groups"][3].update(outcome="recheck", reason="Check Elm")
    open_log(log_file(contested), merge=True)
    expect(message).to_contain_text("Nothing merged. 1 group")
    conflicts = panel.locator("#log-conflicts")
    conflicts.locator("summary").first.press("Enter")
    conflicts.get_by_text("Here #1 · Second #1", exact=True).press("Enter")
    expect(conflicts).to_contain_text(settled)
    expect(conflicts).to_contain_text("<b>Different desk</b>")
    expect(conflicts.locator("b")).to_have_count(0)
    check_layout(page)
    assert download(page, "Save log", "-resolutions.json") == union
    expect(reminder).to_be_hidden()
    with confirm_once(page, "Replace your resolution log with this file?"):
        open_log(raw)
    expect(conflicts).to_be_hidden()
    assert download(page, "Save log", "-resolutions.json") == raw

    # Clearing the last item is also an edit. An old log must not undo it silently.
    filters.select_option("all")
    for pos in [0, 1]:
        choice, note = fields(pos)
        choice.select_option("open")
        note.fill("")
    open_log(raw, merge=True)
    expect(message).to_contain_text("Nothing merged. 2 groups")
    expect(note).to_have_value("")
    expect(count).to_have_text("0 of 6 groups resolved · 0 flagged for recheck")
    with confirm_once(page, "Replace your resolution log with this file?", accept=False):
        open_log(raw)
    expect(reminder).to_be_visible()
    expect(note).to_have_value("")
    with confirm_once(page, discard):
        close.click()
    expect(panel).to_be_hidden()

    # A different private draft must not prevent resumption with the same recorded rows.
    compare(page, encode(dict(peer, draft=dict(peer["draft"], observed="Later station draft"))))
    # Legacy v1 used 'resolved' even when incomplete. Resume either format
    # safely and export incomplete outcomes only as drafts.
    legacy = json.loads(encode(staged))
    legacy.update(format="review-resolutions-v1")
    legacy["groups"][0].update(outcome="resolved")
    open_log(log_file(legacy))
    expect(message).to_contain_text("incomplete drafts")
    expect(count).to_contain_text("1 still needs a reason")
    assert download(page, "Save log", "-resolutions.json") == pending
    close.click()
    compare(page, encode(dict(peer, draft=dict(peer["draft"], observed="Later station draft"))))
    open_log(pending)
    expect(message).to_contain_text("Log opened.")
    state, reason = fields(0)
    expect(state).to_have_value("resolved")
    expect(reason).to_have_value("")
    expect(count).to_contain_text("0 of 6 groups resolved")
    with confirm_once(page, "Replace your resolution log with this file?"):
        open_log(raw)
    expect(message).to_contain_text("Log opened.")
    expect(count).to_have_text("1 of 6 groups resolved · 1 flagged for recheck")
    state, reason = fields(1)
    expect(state).to_have_value("recheck")
    expect(reason).to_have_value(follow_up)
    new_note = "Check both departure boards."
    reason.fill(new_note)
    expect(reminder).to_be_visible()
    # A fresh checksum over the wrong positions must not make them valid pairings.
    wrong_pair = json.loads(encode(expected))
    wrong_pair["groups"][0]["second"] = [2]
    duplicate = raw.replace(b'"here":', b'"here":[],"here":', 1)
    assert duplicate != raw and json.loads(duplicate) == json.loads(raw)
    for damaged in (raw[:-1], raw.replace(b"weekday", b"weekend"), duplicate, raw + b"\n", b"\xef\xbb\xbf" + raw,
                    raw.replace(b'{"format"', b'{ "format"', 1), log_file(wrong_pair)):
        open_log(damaged)
        expect(message).to_contain_text("Could not open this log.")
        expect(reason).to_have_value(new_note)
    with confirm_once(page, "Replace your resolution log with this file?", accept=False):
        open_log(raw)
    expect(message).to_contain_text("Open canceled.")
    expect(reason).to_have_value(new_note)
    expect(reminder).to_be_visible()
    with confirm_once(page, discard):
        close.click()

    # One reviewer role changed. Group positions, answers and decisions still coincide.
    changed = [dict(peer["rows"][0], reviewer_or_role="Evening desk"), *peer["rows"][1:]]
    compare(page, encode(dict(peer, rows=changed)))
    state, reason = fields(0)
    reason.fill(new_note)
    open_log(raw)
    expect(message).to_contain_text("Could not open this log.")
    open_log(raw, merge=True)
    expect(message).to_contain_text("Nothing merged.")
    expect(reason).to_have_value(new_note)
    expect(state).to_have_value("open")
    expect(reminder).to_be_visible()
    assert json.loads(download(page, "Save backup", ".json")) == local
    with confirm_once(page, discard):
        close.click()
    expect(panel).to_be_hidden()
    expect(groups).to_have_count(0)


def check_transit_exchange(page):
    """Decisions are relative to expectations. Compare the observed text separately."""
    blank = dict.fromkeys(ENTRY, "")
    packet = dict(format="review-notebook-v1", rows=[], editing=None, draft=blank)
    base = dict(
        project="Fictional transit", source_url="https://example.invalid/transit",
        source_revision="R1", source_location="Monday timetable", check_type="comparison",
        reviewed_utc="2026-12-22T12:00:00.000Z", reviewer_or_role="Timetable desk",
        expected="08:00", observed="08:00", decision="matches",
        limitations="Monday only", next_step="Check the weekend timetable",
    )
    rows = [dict(base, claim_or_question=f"First departure from {stop}?")
            for stop in ("Oak", "Fir", "Pine", "Elm", "Ash", "Willow")]
    rows[1].update(observed="08:01", decision="differs")
    local = dict(packet, rows=rows, editing=0, draft=dict(blank, observed="Unfinished Oak edit"))
    with confirm_once(page, "Replace the entries"):
        restore(page, json.dumps(local).encode())
    expect(page.locator("#count")).to_have_text("6")
    peer = [dict(row, reviewer_or_role="Station desk", observed="08:02", decision="differs")
            for row in rows]
    peer[0].update(expected="08:05", observed="08:00")  # Same time, opposite decisions.
    # Fir records different times despite both finding a departure later than expected.
    # Pine differs on both axes. Unverified, stale and ambiguous pairs must not count.
    peer[3].update(decision="unverified")
    peer[4].update(source_revision="R2")
    peer.append(dict(peer[5]))
    other = dict(packet, rows=peer, draft=dict(blank, observed="Unfinished station draft"))
    compare(page, json.dumps(other).encode())
    summary = page.locator("#comparison-summary")
    expect(summary).to_contain_text("3 comparable pairs")
    expect(summary).to_contain_text("Different decisions: 2")
    expect(summary).to_contain_text("Different observations: 2")
    expect(page.locator("#comparison-identical")).to_be_hidden()
    select = page.locator("#comparison-filter")
    groups = page.locator("#comparison-list > details")
    expect(groups.nth(0).locator(".comparison-flag")).to_have_text("Different decisions")
    expect(groups.nth(1).locator(".comparison-flag")).to_contain_text("Different observations")
    expect(groups.nth(2).locator(".comparison-flag")).to_have_text("Different decisions · Different observations")
    for key, label, indexes in (("conflict", "Different decisions", (0, 2)),
                                ("observed", "Different observations", (1, 2))):
        expect(select.locator(f"option[value={key}]")).to_have_text(label + " (2)")
        select.select_option(key)
        expect(groups.locator("summary bdi")).to_have_text([rows[i]["claim_or_question"] for i in indexes])
        first = groups.first
        first.locator("summary").click()
        for field in ("expected", "observed", "decision"):
            cells = first.locator(f"[data-field={field}]")
            expect(cells).to_have_text([rows[indexes[0]][field], peer[indexes[0]][field]])
        check_layout(page)

    # Cancel a second comparison and decline replacing the notebook while filtered.
    with page.expect_file_chooser() as chooser:
        page.locator("#compare").click()
    chooser.value.set_files([])
    expect(page.locator("#compare")).to_be_enabled()
    expect(select).to_have_value("observed")
    with confirm_once(page, "Replace the entries", accept=False):
        restore(page, json.dumps(dict(packet, rows=[rows[1]])).encode())
    expect(page.locator("#notice")).to_contain_text("Open canceled")
    expect(select).to_have_value("observed")
    expect(groups).to_have_count(2)
    check_resolution_log(page, local, other)

    # Select by claim, not DOM position. The most recent entry is listed first.
    page.locator("#list summary").filter(has_text=rows[0]["claim_or_question"]).click()
    with confirm_once(page, "Export the recorded version"):
        finding = download(page, "Export this finding", "-finding.json")
    assert json.loads(finding) == dict(packet, rows=[rows[0]])
    assert json.loads(download(page, "Save backup", ".json")) == local
    # A reviewer can import their own finding by accident. Count copies once
    # even if repeated, reordered or mixed with another reviewer's work.
    duplicate = page.locator("#comparison-identical")
    for data, count in (
        (finding, 1),
        (json.dumps(dict(packet, rows=rows[::-1])).encode(), 6),
        (json.dumps(dict(packet, rows=[rows[0], rows[0], peer[1]])).encode(), 1),
    ):
        compare(page, data)
        expect(duplicate).to_be_visible()
        expect(duplicate).to_contain_text(f"{count} completed")
        expect(duplicate).to_contain_text("independent")
    page.locator("#close-comparison").click()
    assert json.loads(download(page, "Save backup", ".json")) == local
    warning = page.locator("#export-warning")
    expect(warning).to_contain_text("Editing entry 1")
    with confirm_once(page, "Export the recorded version", accept=False):
        page.get_by_role("button", name="Export question", exact=True).click()
    expect(page.locator("#notice")).to_contain_text("Export canceled")
    with confirm_once(page, "Discard these edits"):
        page.locator("#cancel").click()
    expect(warning).to_be_hidden()
    item = page.locator("#list li").filter(has_text=rows[0]["claim_or_question"])
    if not item.locator("details").evaluate("d => d.open"):
        item.locator("summary").click()
    item.get_by_role("button", name="Edit", exact=True).click()
    page.locator("[name=reviewer_or_role]").fill("")
    expect(warning).to_contain_text("including any text you removed")
    saved_edit = download(page, "Save backup", ".json")
    with confirm_once(page, "Replace the entries"):
        restore(page, saved_edit)
    expect(warning).to_be_visible()
    item.locator("summary").click()
    received = []
    def track(item):
        received.append(item)
    page.on("download", track)
    try:
        with confirm_once(page, "Export the recorded version", accept=False):
            item.get_by_role("button", name="Export this finding").click()
        expect(page.locator("#notice")).to_contain_text("Export canceled")
        assert not received
    finally:
        page.remove_listener("download", track)
    page.locator("#record").click()
    expect(warning).to_be_hidden()
    item.locator("summary").click()
    redacted = download(page, "Export this finding", "-finding.json")
    result, = json.loads(redacted)["rows"]
    assert result == dict(rows[0], reviewed_utc=result["reviewed_utc"], reviewer_or_role="")
    assert b"Timetable desk" not in redacted


def check_table_starters(page):
    before = download(page, "Save backup", ".json")
    saved = json.loads(before)
    assert saved["rows"] and saved["draft"] == dict.fromkeys(ENTRY, "")
    starter = page.locator("#starter")
    claim = page.locator("[name=claim_or_question]")
    observed = page.locator("[name=observed]")
    replace = "Replace the project, URL, revision, location and suggested question"
    for i, (key, (revision, label, prompt)) in enumerate(QUESTIONS.items()):
        expect(starter.locator(f"option[value={key}]")).to_have_text("Affect labeling · " + label)
        if i:
            with confirm_once(page, replace):
                starter.select_option(key)
        else:
            starter.select_option(key)
        target = SOURCES[key].format(revision=revision)
        expect(page.locator("#visit")).to_have_attribute("href", target)
        expect(claim).to_have_value(prompt)
        draft = dict(saved["draft"], project="Affect labeling", source_url=target,
                     source_revision=revision, source_location=target.split(revision + "/")[1],
                     claim_or_question=prompt)
        latest = download(page, "Save backup", ".json")
        assert json.loads(latest) == dict(saved, draft=draft)

    # Cancelling preserves the entire draft. A change of table must never
    # attribute the generated question to a different source, even after notes.
    with confirm_once(page, replace, accept=False):
        starter.select_option("omission")
    assert download(page, "Save backup", ".json") == latest
    expect(starter).to_have_value("")
    observed.fill(PRIVATE_NOTE)
    with confirm_once(page, replace):
        starter.select_option("omission")
    expect(claim).to_have_value("")
    expect(observed).to_have_value(PRIVATE_NOTE)
    expect(page.locator("#notice")).to_contain_text("Check your existing notes")
    observed.fill("")
    with confirm_once(page, "Replace the project"):
        starter.select_option("weights")
    expect(claim).to_have_value(QUESTIONS["weights"][2])
    page.locator("[name=source_revision]").fill("A different revision")
    expect(claim).to_have_value("")
    with confirm_once(page, "Replace the project"):
        starter.select_option("omission")
    with confirm_once(page, replace):
        starter.select_option("audit")
    expect(claim).to_have_value("")

    # Typed, restored and recorded questions belong to the reviewer.
    claim.fill("My own question")
    with confirm_once(page, "Replace the project"):
        starter.select_option("weights")
    expect(claim).to_have_value("My own question")
    with confirm_once(page, "Replace the entries"):
        restore(page, latest)
    with confirm_once(page, "Replace the project"):
        starter.select_option("omission")
    expect(claim).to_have_value(QUESTIONS["weights"][2])
    expect(page.locator("#notice")).to_contain_text("Check your existing notes")
    with confirm_once(page, "Replace the entries"):
        restore(page, before)
    page.locator("#list summary").click()
    page.get_by_role("button", name="Edit", exact=True).click()
    with confirm_once(page, "Replace the project"):
        starter.select_option("weights")
    expect(claim).to_have_value(saved["rows"][0]["claim_or_question"])
    with confirm_once(page, "Export the recorded version"):
        assert json.loads(download(page, "Share copy", "-entries.json")) == saved
    with confirm_once(page, "Discard these edits"):
        page.locator("#cancel").click()

    # Record one new answer. Nothing from it should leak into a future draft.
    starter.select_option("omission")
    for field in ("expected", "observed", "limitations", "next_step"):
        page.locator(f"[name={field}]").fill("Only this table · " + field)
    page.locator("[name=check_type]").select_option("comparison")
    page.locator("[name=decision]").select_option("unverified")
    page.locator("#record").click()
    recorded = json.loads(download(page, "Save backup", ".json"))
    assert recorded["rows"][:-1] == saved["rows"]
    assert recorded["rows"][-1]["claim_or_question"] == QUESTIONS["omission"][2]
    assert recorded["draft"] == saved["draft"]
    starter.select_option("weights")
    assert json.loads(download(page, "Save backup", ".json")) == dict(recorded, draft=draft)
    assert json.loads(download(page, "Share copy", "-entries.json")) == recorded
    with confirm_once(page, "Replace the entries"):
        restore(page, before)
    expect(page.locator("#draft")).to_be_empty()


def check_welcome_exercise(page, url):
    # The public link should not open another website or provide an answer.
    link = "review.html#try-bindsight"
    guide = (Path(__file__).resolve().parents[2] / "RESEARCH.md").read_text(encoding="utf-8")
    assert "https://mikhaeelwahba.vercel.app/" + link in guide
    pages = page.context.pages
    # Focusing a text field during startup can open a software keyboard and
    # leave an earlier smooth scroll running after the notice gains focus.
    page.add_init_script("""if (location.hash === '#try-bindsight') {
        window.exerciseFocus = [];
        document.addEventListener('focusin', event => {
            window.exerciseFocus.push(event.target.id || event.target.tagName);
        });
    }""")
    response = page.goto(url + link)
    assert response and response.ok
    expect(page.locator("#notice")).to_contain_text("Bindsight practice")
    expect(page.locator("#notice")).to_be_focused()
    assert page.evaluate("window.exerciseFocus") == ["notice"]
    page.evaluate("document.fonts.ready")
    expect(page.locator("#notice")).to_be_in_viewport(ratio=1)
    expect(page.locator("#visit")).to_have_attribute("href", SOURCES["welcome"])
    # The next stop after the address must be its link, even where WebKit
    # normally skips anchors. Tab must never open the external source.
    address = page.locator('[name="source_url"]')
    address.focus()
    page.keyboard.press("Tab")
    expect(page.locator("#visit")).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(address).to_be_focused()
    assert page.context.pages == pages
    starter = json.loads(download(page, "Save backup", ".json"))
    blank = dict.fromkeys(ENTRY, "")
    question = 'At your usual text size and again at 200%, what can you read on the welcome screen? Try opening the menu, visiting a section, then returning. Record any cropping or overlaps, your device and browser, and how you changed the text size.'
    assert starter == dict(format="review-notebook-v1", rows=[], editing=None, draft=dict(
        blank, project="Bindsight", source_revision="2026-12-22", source_url=SOURCES["welcome"],
        source_location="Welcome page and section menu", claim_or_question=question,
    ))
    assert page.context.pages == pages
    field = page.locator("[name=claim_or_question]")
    notes = {"expected": "توقّع تجريبي", "observed": "ملاحظة تجريبية"}
    for key, text in notes.items():
        page.locator(f"[name={key}]").fill(text)
    page.locator("[name=source_revision]").fill("2026-12-21")
    expect(field).to_have_value(question)
    corrected = json.loads(download(page, "Save backup", ".json"))
    assert corrected["draft"] == dict(starter["draft"], source_revision="2026-12-21", **notes)
    # Changing the fragment after typing must never refill, submit or clear the form.
    field.fill("My own check")
    page.evaluate("location.hash = 'records'")
    page.evaluate("location.hash = 'try-bindsight'")
    expect(field).to_have_value("My own check")
    page.locator("[name=check_type]").select_option("other")
    page.locator("[name=decision]").select_option("unverified")
    page.locator("[name=limitations]").fill("تجربة محلية")
    page.locator("[name=next_step]").fill("فحص مستقل")
    page.get_by_role("button", name="Add entry").click()
    result = download(page, "Save backup", ".json")
    rows = json.loads(result)["rows"]
    assert len(rows) == 1 and all(rows[0][k] == v for k, v in notes.items())
    assert rows[0]["source_revision"] == "2026-12-21"
    assert rows[0]["claim_or_question"] == "My own check"
    verify_copy(page, result, "Backup verified")


def check_review(page: Page, url: str) -> None:
    """Exercise the notebook in a fresh, network-guarded guest page."""
    page.clock.install(time=datetime(2026, 12, 22, 23, 55, tzinfo=timezone.utc))
    check_welcome_exercise(page, url)
    response = page.goto(url + "review.html?theme=dark")
    assert response and response.ok
    expect(page.get_by_role("heading", name="Review notebook", exact=True)).to_be_visible()
    expect(page.locator("#backup")).to_be_disabled()
    expect(page.locator("#verify")).to_be_disabled()
    expect(page.locator("#csv")).to_be_disabled()
    expect(page.locator("#count")).to_have_text("0")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    expect(page.locator("#back")).to_have_attribute("href", "/?theme=dark#research")
    page.get_by_role("button", name="Light theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    expect(page.locator("#back")).to_have_attribute("href", "/?theme=light#research")
    check_layout(page)

    # The static interface is now loaded. Block and fail any network traffic
    # while typing, restoring or exporting. Keep browser-local blob downloads.
    traffic = []
    pages = page.context.pages

    def record_socket(_):
        traffic.append("websocket")

    def block_request(route):
        if route.request.url.startswith("blob:"):
            return route.fallback()
        traffic.append(route.request.resource_type)
        route.abort()

    page.route("**/*", block_request)
    page.on("websocket", record_socket)
    try:
        check_notes(page)
        check_exchange(page)
        check_table_starters(page)
        check_transit_exchange(page)
        expect(page).to_have_url(url + "review.html")
        assert page.context.pages == pages
        assert page.evaluate("""() => [localStorage, sessionStorage].every(storage =>
            !JSON.stringify(storage).includes('draft-only-b80c72'))""")
        assert not traffic, f"Unexpected requests during local editing: {traffic}"
    finally:
        page.remove_listener("websocket", record_socket)
        page.unroute("**/*", block_request)
