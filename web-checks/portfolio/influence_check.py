"""Guest browser checks against the public study influence CSV, without network services."""

import csv
from hashlib import sha256
import io
from itertools import product
import json
import re

from playwright.sync_api import Page, expect

ROOT = "https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/"
PUBLIC = "https://mikhaeelwahba.vercel.app/influence.html"
CONTROLS = ("contrast", "paired-r", "method", "interval")
CONTRASTS = {"reappraisal": "reappraisal", "distraction": "distraction", "exposure": "exposure-only"}
CHOICES = [list(CONTRASTS), ["0", "0.25", "0.5", "0.75"], ["DL", "REML", "PM"], ["ci", "hk", "mkh"]]
DEFAULT = ("reappraisal", "0.5", "REML", "mkh")
EXAMPLE = ("exposure", "0.75", "PM", "hk")
STUDIES = ("kircanski2012", "tabibnia2008", "niles2015", "plaisted2022", "fitzpatrick2019", "matejka2013")


def fragment(revision, settings):
    c, r, method, interval = settings
    return f"#view=1&source={revision}&contrast={c}&r={r}&method={method}&interval={interval}"


def select_rows(rows, settings):
    c, r, method, _ = settings
    contrast = f"Kircanski 2012 (vs. {CONTRASTS[c]})"
    selected = [row for row in rows if (row["kircanski_contrast"], row["paired_r"], row["method"])
                == (contrast, r, method)]
    assert len(selected) == 6 and {row["omitted_study_id"] for row in selected} == set(STUDIES)
    return selected


def grid(rows, revision):
    """Prepare expected values from CSV strings, independently of the page's rendering code."""
    cases = []
    for settings in product(*CHOICES):
        chosen = {row["omitted_study_id"]: row for row in select_rows(rows, settings)}
        interval = settings[-1]
        expected = []
        for study in ("full", *STUDIES):
            full = study == "full"
            row = chosen[STUDIES[0] if full else study]
            prefix = "full_" if full else "without_"
            expected.append([study, row[prefix + "g"], row[prefix + interval + "_lo"],
                             row[prefix + interval + "_hi"], "—" if full else row["delta_g"]])
        def includes_zero(record):
            return float(record[2]) <= 0 <= float(record[3])

        baseline = includes_zero(expected[0])
        changed = [row[0] for row in expected[1:] if includes_zero(row) != baseline]
        largest = max(expected[1:], key=lambda row: abs(float(row[4])))
        cases.append([settings, fragment(revision, settings), expected, largest, changed, baseline])
    return cases


# Batch in one browser call. The CSV's unrounded limits determine zero inclusion,
# including intervals with endpoints closer to zero than the usual display precision.
CHECK_GRID = r"""
({controls, choices, cases, publicPage}) => {
    const el = id => document.getElementById(id);
    const entries = controls.map(el);
    const initial = history.length;
    let context = 'options', count = 0, narrow = 0;
    function check(ok, message) {
        if (!ok) throw Error('Influence ' + context + ': ' + message);
    }
    function format(raw, delta=false) {
        if (raw === '—') return raw;
        const n = Number(raw), small = n !== 0 && Math.abs(n) < 0.0005;
        if (small) narrow++;
        return (n < 0 ? '−' : delta && n > 0 ? '+' : '') + Math.abs(n).toFixed(small ? 6 : 3);
    }
    function coordinate(node, selector, attr, value) {
        const x = node.querySelector(selector).getAttribute(attr);
        check(x && x.endsWith('%') && Math.abs(parseFloat(x) - (Number(value) + 1.5) * 50) < 1e-7,
              selector + ' ' + attr + ' on fixed scale');
    }
    entries.forEach((control, i) => {
        const options = [...control.options].map(opt => opt.value);
        check(options.length === choices[i].length && choices[i].every(x=>options.includes(x)), control.id);
    });
    const name = id => id[0].toUpperCase() + id.slice(1,-4) + ' ' + id.slice(-4);
    for (const [settings, fragment, records, largest, changed, baseline] of cases) {
        context = settings.join('/');
        entries.forEach((control, index) => {
            if (control.value === settings[index]) return;
            control.value = settings[index];
            control.dispatchEvent(new Event('change', {bubbles: true}));
        });
        check(location.hash === fragment && !location.search && history.length === initial, 'URL or history');
        check(el('view-url').value === publicPage + fragment && el('view-warning').hidden, 'share link');
        const headline = 'Leaving out ' + name(largest[0]) + ' moves the mean most (' + format(largest[4],true) + '). ';
        const status = el('summary').innerText;
        check(status.startsWith(headline), 'largest signed change');
        const message = status.slice(headline.length);
        if (changed.length) {
            const direction = baseline ? 'excludes' : 'includes';
            check(message.startsWith('The interval ' + direction + ' zero if you leave out '), 'direction of change');
            const names = message.match(/[A-Z][a-z]+ [0-9]{4}/g);
            check(names && names.join('|') === changed.map(name).join('|'), 'studies changing zero inclusion');
        } else {
            check(message === 'No omission changes whether the interval includes zero.', 'spurious change');
        }
        const chart = document.querySelectorAll('#chart > li[data-study]');
        const source = document.querySelectorAll('#values > div');
        check(chart.length === 7 && source.length === 7, 'expected full and six omissions');
        records.forEach(([study,g,lo,hi,delta], i) => {
            const node = chart[i], zero = Number(lo) <= 0 && Number(hi) >= 0;
            check(node.dataset.study === study && node.offsetWidth > 0, 'missing or misplaced ' + study);
            const title = i ? 'Without ' + name(study) : 'All six studies';
            check(node.querySelector('strong').innerText === title && source[i].querySelector('h3').innerText === title,
                study + ' heading');
            check(node.dataset.zero === String(zero), study + ' zero comparison');
            for (const [cls, text] of Object.entries({
                point:format(g), bounds:'[' + format(lo) + ', ' + format(hi) + ']', delta:format(delta,true),
                crossing:zero ? 'Includes 0' : 'Excludes 0'
            })) {
                const label = node.querySelector('.' + cls);
                check(label && label.offsetWidth && label.innerText.trim() === text,
                      study + ' ' + cls + ' expected ' + text + ', got ' + label?.innerText);
            }
            const values = source[i].querySelectorAll(':scope > dl > dd');
            check(values.length === 4 && [g,lo,hi,delta].every((v,k)=>values[k].innerText.trim() === v &&
                values[k].offsetWidth > 0), study + ' exact CSV fields');
            check(node.querySelector('svg').getBoundingClientRect().width > 0, study + ' plot visibility');
            coordinate(node, 'svg .mean', 'cx', g);
            coordinate(node, 'svg .range', 'x1', lo);
            coordinate(node, 'svg .range', 'x2', hi);
            coordinate(node, 'svg .zero', 'x1', 0);
            coordinate(node, 'svg .zero', 'x2', 0);
            count++;
        });
    }
    return [count, narrow];
}
"""


def check_layout(page):
    page.evaluate("document.fonts.ready")
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
    issues = page.evaluate("""() => {
        const selectors = 'header,main,button,select,summary,textarea,#revision,#summary,#view-warning,' +
            '#chart > li,#values > div,#values dd,.bounds,.crossing,.point,.delta';
        const bad = [...document.querySelectorAll(selectors)].filter(el => {
            const r = el.getBoundingClientRect();
            return r.width && (r.left < -1 || r.right > innerWidth+1 ||
                (el.clientWidth && el.scrollWidth > el.clientWidth+1));
        }).map(el => el.id || el.className || el.tagName);
        if (document.documentElement.scrollWidth > innerWidth+1) bad.push('page');
        return bad;
    }""")
    assert not issues, f"Influence page overflow at {page.viewport_size}: {issues}"


def check_download(page, rows, settings):
    with page.expect_download() as pending:
        page.locator("#download").click()
    download = pending.value
    try:
        assert download.suggested_filename.endswith(".csv") and download.failure() is None
        text = download.path().read_bytes().decode("utf-8-sig")
        table = list(csv.reader(io.StringIO(text, newline=""), strict=True))
        expected = [[*row.values(), settings[-1]] for row in select_rows(rows, settings)]
        assert table[0] == [*rows[0], "selected_interval"]
        assert sorted(table[1:]) == sorted(expected), "Export changed, omitted or duplicated a CSV record"
    finally:
        download.delete()


def check_links(page, url, revision, share, chart):
    base = url + "influence.html"
    link = page.locator("#view-url")
    warning = page.locator("#view-warning")
    assert share == PUBLIC + fragment(revision, EXAMPLE)
    page.goto("about:blank")
    assert page.goto(share.replace(PUBLIC, base, 1)).ok
    expect(link).to_have_value(share)
    expect(warning).to_be_hidden()
    assert page.locator("#chart").inner_text() == chart, "The shared view changed a plotted result"
    assert tuple(page.locator("#" + key).input_value() for key in CONTROLS) == EXAMPLE
    page.locator("#select-link").press("Enter")
    expect(link).to_be_focused()
    assert link.evaluate("el=>[el.selectionStart,el.selectionEnd]") == [0, len(share)]
    page.locator("a[href='#guide']").click()
    expect(page).to_have_url(base + "#guide")
    expect(link).to_have_value(share)
    expect(warning).to_be_hidden()
    valid = fragment(revision, EXAMPLE)
    stale = ("1" if revision[0] != "1" else "0") + revision[1:]
    for wrong in (valid.replace(revision, stale), valid.replace("r=0.75", "r=0.8"),
                  valid + "&interval=ci", valid + "&notes=example"):
        page.evaluate("bad=>{location.hash=bad}", wrong)
        expect(warning).to_be_visible()
        expect(link).to_have_value(PUBLIC + fragment(revision, DEFAULT))
        assert tuple(page.locator("#" + key).input_value() for key in CONTROLS) == DEFAULT
        page.evaluate("hash=>{location.hash=hash}", valid)
        expect(warning).to_be_hidden()
        expect(link).to_have_value(share)


def check_errors(page, url, snapshot):
    script = url + "influence-data.js"
    lines = snapshot["csv"].splitlines(keepends=True)
    stale = ("0" if snapshot["sha256"][0] != "0" else "1") + snapshot["sha256"][1:]
    fixtures = {"unavailable": None, "wrong digest": dict(snapshot, sha256=stale)}
    # A new digest must not make an incomplete or duplicated collection usable.
    for label, altered in (("missing omission", lines[:-1]), ("duplicate omission", lines[:-1] + lines[1:2])):
        text = "".join(altered)
        fixtures[label] = dict(snapshot, csv=text, sha256=sha256(text.encode()).hexdigest())
    for label, data in fixtures.items():
        calls = []

        def intercept(route):
            calls.append(route.request.method)
            if data is None:
                route.abort("failed")
            else:
                route.fulfill(content_type="application/javascript",
                              body="window.influenceSnapshot = " + json.dumps(data) + ";")

        page.route(script, intercept)
        try:
            response = page.goto(url + "influence.html")
            assert response.ok and calls == ["GET"], label
            expect(page.locator("#error[role=alert]")).to_be_visible()
            expect(page.locator("#results")).to_be_hidden()
            expect(page.locator("#sources")).to_be_hidden()
            expect(page.locator("#download")).to_be_hidden()
            expect(page.locator("#error a")).to_have_attribute("href", ROOT.replace("/blob/", "/tree/main/meta-analysis"))
        finally:
            page.unroute(script, intercept)
    assert page.goto(url + "influence.html").ok
    expect(page.locator("#results")).to_be_visible()
    expect(page.locator("#error")).to_be_hidden()


def exercise(page, url):
    assert page.goto(url + "influence.html?theme=dark").ok
    expect(page.locator("#results")).to_be_visible()
    expect(page.locator("#error")).to_be_hidden()
    expect(page.get_by_role("heading", level=1, name="Study influence")).to_be_visible()
    expect(page.locator("#summary[role=status]")).to_have_attribute("aria-atomic", "true")
    expect(page.locator("#summary")).to_have_text(re.compile(r"\S"))
    expect(page.locator("#guide")).to_contain_text("independent replications would overstate the evidence")
    snapshot = page.evaluate("window.influenceSnapshot")
    revision = snapshot["revision"]
    assert re.fullmatch(r"[0-9a-f]{40}", revision) and len(set(revision)) > 1
    assert sha256(snapshot["csv"].encode()).hexdigest() == snapshot["sha256"]
    rows = list(csv.DictReader(io.StringIO(snapshot["csv"], newline=""), strict=True))
    assert len(rows) == 216 and all(len(row) == 27 for row in rows)
    expect(page.locator("#csv")).to_have_attribute("href", ROOT + revision + "/meta-analysis/study_influence_v1.csv")
    expect(page.locator("#revision")).to_have_text(revision)
    for link_id, target in [("methods", "README.md#check-whole-study-influence"), ("checker", "check_intervals.py")]:
        anchor = page.locator("#" + link_id)
        expect(anchor).to_be_visible()
        expect(anchor).to_have_attribute("href", ROOT + revision + "/meta-analysis/" + target)
    # The default reading-guide example must be reproducible in the visible chart.
    expect(page.locator("#chart [data-study=full] .crossing")).to_have_text("Excludes 0")
    matejka = page.locator("#chart [data-study=matejka2013]")
    expect(matejka.locator(".crossing")).to_have_text("Includes 0")
    expect(matejka.locator(".delta")).to_have_text("−0.011")
    expect(page.locator("#guide")).to_contain_text("leaving out Matejka shifts the mean by about −0.011")
    for theme in ("dark", "light"):
        expect(page.locator("html")).to_have_attribute("data-theme", theme)
        expect(page.locator("#back")).to_have_attribute("href", f"/?theme={theme}#research")
        expect(page.locator("#notebook")).to_have_attribute("href", f"/review.html?theme={theme}")
        expect(page.locator("#estimates")).to_have_attribute("href", f"/estimates.html?theme={theme}")
        if theme == "dark":
            page.locator("#theme").click()

    link = page.locator("#view-url")
    expect(link).to_have_accessible_name("Link to this view")
    expect(page.locator("#select-link")).to_have_accessible_name("Select link")
    expect(link).to_have_js_property("readOnly", True)
    expect(link).to_have_value(PUBLIC + fragment(revision, DEFAULT))
    for key, value in zip(CONTROLS, DEFAULT):
        control = page.locator("#" + key)
        expect(control).to_be_enabled()
        expect(control).to_have_accessible_name(re.compile(r"\S"))
        expect(control).to_have_value(value)
    for key, value in zip(CONTROLS, EXAMPLE):
        page.locator("#" + key).select_option(value)
    share = link.input_value()
    chart = page.locator("#chart").inner_text()
    page.locator("#exact > summary").press("Enter")
    expect(page.locator("#exact")).to_have_js_property("open", True)
    check_layout(page)
    check_download(page, rows, EXAMPLE)
    cases = grid(rows, revision)
    count = narrow = 0
    # Keep the number of history updates within WebKit's per-document limit.
    for batch in (cases[:54], cases[54:]):
        if count:
            assert page.goto(url + "influence.html?theme=light").ok
            expect(page.locator("#results")).to_be_visible()
            page.locator("#exact > summary").press("Enter")
            expect(page.locator("#exact")).to_have_js_property("open", True)
        checked, tiny = page.evaluate(CHECK_GRID, {"controls": CONTROLS, "choices": CHOICES,
                                                   "cases": batch, "publicPage": PUBLIC})
        count += checked
        narrow += tiny
        assert page.evaluate("window.influenceSnapshot") == snapshot
    assert count == 756 and narrow > 0
    page.locator("#reset").press("Enter")
    expect(link).to_have_value(PUBLIC + fragment(revision, DEFAULT))
    assert tuple(page.locator("#" + key).input_value() for key in CONTROLS) == DEFAULT
    check_download(page, rows, DEFAULT)
    if page.viewport_size and page.viewport_size["width"] < 500:
        before = page.viewport_size
        try:
            page.set_viewport_size({"width": 320, "height": 568})
            page.evaluate("document.documentElement.style.setProperty('font-size','200%','important')")
            expect(page.locator("html")).to_have_css("font-size", "32px")
            check_layout(page)
        finally:
            page.set_viewport_size(before)
    check_links(page, url, revision, share, chart)
    check_errors(page, url, snapshot)


def check_influence(page: Page, url: str) -> None:
    """Require static guest assets only, even while sharing, exporting or handling bad fragments."""
    assets = {url + name for name in (
        "influence.html", "influence.html?theme=dark", "influence.html?theme=light", "influence.js", "influence-data.js",
        "theme.js", "portfolio.css", "influence.css", "estimates.css", "mark.svg",
        "fonts/newsreader.woff2", "fonts/hanken.woff2",
    )}
    unexpected = []
    pages = page.context.pages

    def guard(route):
        request = route.request
        if (request.method == "GET" and request.post_data_buffer is None
                and (request.url.split("#", 1)[0] in assets or request.url.startswith("blob:"))):
            route.fallback()
        else:
            unexpected.append(request.resource_type)
            route.abort()

    def socket(_):
        unexpected.append("websocket")

    page.route("**/*", guard)
    page.on("websocket", socket)
    try:
        exercise(page, url)
        assert not unexpected, f"Unexpected influence traffic: {unexpected}"
        assert page.context.pages == pages
    finally:
        page.remove_listener("websocket", socket)
        page.unroute("**/*", guard)
