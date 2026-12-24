"""Guest-only regression tests for the portfolio's saved interval estimates."""

import copy
import json
import re
from pathlib import Path

from playwright.sync_api import Page, expect

REPO = "https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/"
CSV = "meta-analysis/estimator_intervals_v1.csv"
CONTRASTS = [
    "all_three", "Kircanski 2012 (vs. reappraisal)", "Kircanski 2012 (vs. distraction)",
    "Kircanski 2012 (vs. exposure-only)",
]
DEFAULTS = ["all_three", "0.5", "included"]
PUBLIC = "https://mikhaeelwahba.vercel.app/estimates.html"
VALUES = "() => [...document.querySelectorAll('#results select')].map(el => el.value)"


def check_sources(page, revision):
    guide = (Path(__file__).resolve().parents[2] / "RESEARCH.md").read_text(encoding="utf-8")
    pins = set(re.findall(re.escape(REPO) + r"([0-9a-f]{40})/" + re.escape(CSV) + r"(?=[)\s>])", guide))
    assert pins == {revision}, "Explorer data revision disagrees with the research guide"
    expect(page.locator("#revision")).to_have_text(revision)
    for name, path in {
        "csv": CSV,
        "methods": "meta-analysis/README.md#compare-estimators-and-confidence-intervals",
        "kircanski": "docs/methodology-deep-dive.md#what-the-kircanski-comparisons-measure",
    }.items():
        link = page.locator("#" + name)
        expect(link).to_be_visible()
        expect(link).to_have_attribute("href", REPO + revision + "/" + path)
        expect(link).to_have_accessible_name(re.compile(r"\S"))


def check_layout(page):
    page.evaluate("document.fonts.ready")
    page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    outside = page.evaluate("""() => {
        const selector = 'header, main, h1, h2, a:not(.skip), button, select, summary, [data-method], ' +
            '[data-field], [data-interval], #revision, #summary, #shared, #guide p, #view-url, #view-warning';
        const problems = [...document.querySelectorAll(selector)].filter(el => {
            const r = el.getBoundingClientRect();
            return r.width > 0 && (r.left < -1 || r.right > innerWidth + 1 ||
                (el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1));
        }).map(el => el.id || el.dataset.field || el.tagName);
        if (document.documentElement.scrollWidth > innerWidth + 1) problems.push('page');
        return problems;
    }""")
    assert not outside, f"Explorer overflow at {page.viewport_size}: {outside}"


# Run the full grid synchronously in the browser. Each reference is looked up by
# its source key, never by the order in which the app renders or indexes rows.
GRID = r"""
({source, contrasts, publicPage}) => {
    const {rows} = source;
    const byId = id => document.getElementById(id);
    const ids = ['contrast', 'paired-r', 'tabibnia'];
    const choices = [contrasts, ['0', '0.25', '0.5', '0.75'], ['included', 'omitted']];
    const methods = ['DL', 'REML', 'PM'];
    const slugs = ['all', 'reappraisal', 'distraction', 'exposure'];
    const before = history.length;
    const visible = el => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
    let state = 'options', checked = 0, lines = 0;
    function check(ok, message) {
        if (!ok) throw Error('Interval explorer ' + state + ': ' + message);
    }
    check(rows.length === 96, 'expected 96 records');
    ids.forEach((id, i) => {
        const values = [...byId(id).options].map(opt => opt.value);
        check(values.length === choices[i].length && choices[i].every(x => values.includes(x)), id);
    });

    // Compare the SVG against the published fixed axis and the *unrounded* data.
    const scale = byId('scale').innerText;
    const [left, right] = scale.replaceAll('−', '-').match(/[+-]?\d+(?:\.\d+)?/g).map(Number);
    check(left < 0 && right > 0, 'axis must span zero');
    function rounded(text, value) {
        const n = Number(text.replaceAll('−', '-'));
        return text.trim() && Math.sign(n) === Math.sign(value) && Math.abs(n - value) <= 0.00050001;
    }
    function graph(el, attr, value) {
        const x = el.getAttribute(attr);
        check(x.endsWith('%') && value >= left && value <= right &&
            Math.abs(left + parseFloat(x) / 100 * (right - left) - value) < 1e-9, 'wrong ' + el.classList + ' mark');
    }
    for (const c of contrasts) for (const r of choices[1]) for (const t of choices[2]) {
        state = [c, r, t].join(' / ');
        [c, r, t].forEach((value, i) => {
            const control = byId(ids[i]);
            if (control.value === value) return;
            control.value = value;
            control.dispatchEvent(new Event('change', {bubbles: true}));
        });
        const fragment = '#view=' + [source.revision, slugs[contrasts.indexOf(c)], r, t].join('/');
        check(location.hash === fragment && !location.search && history.length === before, 'view address or history');
        check(byId('view-url').value === publicPage + fragment && !visible(byId('view-warning')), 'share link');
        const shared = c === 'all_three';
        const studies = t === 'included' ? 6 : 5;
        const count = studies + (shared ? 2 : 0);
        const summary = byId('summary').textContent;
        check(summary.includes(studies + ' studies') && summary.includes(count + ' contrasts') &&
            summary.includes(shared ? 'Normal intervals only' : 'Normal, HK and modified HK'), 'wrong study counts or intervals');
        const selected = byId('contrast').selectedOptions[0].text;
        check(summary.includes(selected + ', r = ' + r + ', Tabibnia ' + t), 'status omits the current settings');
        check(visible(byId('shared')) === shared &&
            byId('contrast').getAttribute('aria-describedby') === (shared ? 'shared' : null), 'shared-group warning');
        check(byId('scale').innerText === scale, 'scale changed');
        for (const area of ['chart', 'exact']) {
            check(byId(area).querySelectorAll('[data-method]').length === 3, area + ' method count');
        }
        for (const m of methods) {
            const found = rows.filter(x => x.kircanski_contrast === c && x.paired_r === Number(r)
                && x.tabibnia === t && x.method === m);
            check(found.length === 1, m + ' missing or duplicate source row');
            const row = found[0];
            check(row.studies === studies && row.contrasts === count, m + ' incorrect counts');
            const chart = byId('chart').querySelector('[data-method=' + m + ']');
            const exact = byId('exact').querySelector('[data-method=' + m + ']');
            check(visible(chart) && visible(exact), m + ' hidden');
            check(byId(chart.getAttribute('aria-labelledby')).innerText === m &&
                exact.querySelector('h3').innerText === m, m + ' heading');
            const [mean, variance] = chart.querySelectorAll('.estimate span');
            check(visible(mean) && visible(variance) && mean.innerText.startsWith('g = ') &&
                variance.innerText.startsWith('τ² = ') && rounded(mean.innerText.slice(4), row.g) &&
                rounded(variance.innerText.slice(5), row.tau2), m + ' visible estimate');
            check(summary.includes(m + ' mean ' + mean.innerText.slice(4)), m + ' status estimate');
            const fields = ['g', 'tau2', 'ci_lo', 'ci_hi'];
            const extended = ['q', 'hk_lo', 'hk_hi', 'mkh_lo', 'mkh_hi'];
            if (shared) check(extended.every(k => row[k] === null), m + ' HK for dependent rows');
            else fields.push(...extended);
            check(exact.querySelectorAll('[data-field]').length === fields.length, m + ' field count');
            for (const k of fields) {
                const el = exact.querySelector('[data-field=' + k + ']');
                check(Number.isFinite(row[k]) && visible(el) && el.innerText === String(row[k]), m + ' ' + k);
            }
            const options = shared ? ['normal'] : ['normal', 'hk', 'mkh'];
            check(chart.querySelectorAll('[data-interval]').length === options.length, m + ' interval count');
            for (const kind of options) {
                const prefix = kind === 'normal' ? 'ci' : kind;
                const lo = row[prefix + '_lo'], hi = row[prefix + '_hi'];
                const zero = lo <= 0 && hi >= 0;
                const item = chart.querySelector('[data-interval=' + kind + ']');
                const label = m + ' ' + kind;
                check(visible(item) && item.dataset.lo === String(lo) && item.dataset.hi === String(hi), label + ' limits');
                check(item.dataset.zero === String(zero) && item.querySelector('.crossing').innerText ===
                    (zero ? 'Includes zero' : 'Excludes zero'), label + ' zero crossing');
                const bounds = item.querySelector('.bounds').innerText.split(' to ');
                check(bounds.length === 2 && rounded(bounds[0], lo) && rounded(bounds[1], hi),
                    label + ' visible interval');
                const svg = item.querySelector('svg[aria-hidden=true]');
                check(visible(svg) && svg.getBoundingClientRect().width > 0, label + ' missing plot');
                graph(svg.querySelector('.range'), 'x1', lo);
                graph(svg.querySelector('.range'), 'x2', hi);
                graph(svg.querySelector('.mean'), 'cx', row.g);
                graph(svg.querySelector('.zero'), 'x1', 0);
                lines++;
            }
            checked++;
        }
    }
    return [checked, lines];
}
"""


def check_shared_view(page, url, revision, share, chart):
    """Load the actual selected link in a new guest document, using the caller's guarded origin."""
    local = url + "estimates.html"
    default = PUBLIC + "#view=" + revision + "/all/0.5/included"
    fragment = "#view=" + revision + "/reappraisal/0.75/omitted"
    assert share == PUBLIC + fragment
    # Only the public assets can load. Any attempt to transmit notes or a result
    # in an extra request, query or body fails without forwarding the request.
    allowed = {url + path for path in (
        "estimates.html", "theme.js", "estimates.css", "portfolio.css", "estimates.js",
        "estimates-data.js", "mark.svg", "fonts/newsreader.woff2", "fonts/hanken.woff2",
    )}
    rejected = []
    icon = (Path(__file__).resolve().parents[2] / "portfolio" / "mark.svg").read_bytes()

    def guard(route):
        request = route.request
        plain_get = request.method == "GET" and request.post_data_buffer is None
        # Full Chrome requests the favicon again on fragment changes. Satisfy
        # only that exact browser request in memory, even with the network shut.
        if (not allowed and plain_get and request.resource_type == "other"
                and request.url == url + "mark.svg"):
            route.fulfill(content_type="image/svg+xml", body=icon)
        elif plain_get and request.url.split("#", 1)[0] in allowed:
            route.fallback()
        else:
            rejected.append(request.resource_type)
            route.abort()

    def socket(_):
        rejected.append("websocket")

    link = page.locator("#view-url")
    warning = page.locator("#view-warning[role=alert]")

    def restored():
        expect(warning).to_be_hidden()
        expect(link).to_have_value(share)
        assert page.evaluate(VALUES) == [CONTRASTS[1], "0.75", "omitted"]
        assert page.locator("#chart").inner_text() == chart, "Restored chart differs from the original"

    page.route("**/*", guard)
    page.on("websocket", socket)
    try:
        page.goto("about:blank")
        response = page.goto(share.replace(PUBLIC, local, 1))
        assert response and response.ok
        expect(page).to_have_url(local + fragment)
        restored()
        check_layout(page)
        allowed.clear()
        page.locator("#select-link").press("Enter")
        expect(link).to_be_focused()
        assert link.evaluate("el => [el.selectionStart, el.selectionEnd]") == [0, len(share)]
        page.locator("a[href='#guide']").click()
        expect(page).to_have_url(local + "#guide")
        restored()

        stale = ("0" if revision[0] != "0" else "1") + revision[1:]
        for bad, reason in [
            (fragment.replace(revision, stale), "different source revision"),
            (fragment.replace("0.75", ""), "incomplete or invalid"),
            (fragment + "&answer=example&notes=private-fixture", "incomplete or invalid"),
        ]:
            page.evaluate("hash => { location.hash = hash; }", bad)
            expect(warning).to_be_visible()
            expect(warning).to_contain_text(reason)
            expect(warning).to_contain_text("default settings for the current revision")
            expect(page).to_have_url(local)
            assert page.evaluate(VALUES) == DEFAULTS
            expect(link).to_have_value(default)
            expect(page.locator("#chart [data-interval]")).to_have_count(3)
            check_layout(page)
            page.evaluate("hash => { location.hash = hash; }", fragment)
            restored()
        page.locator("#contrast").select_option(CONTRASTS[2])
        expect(link).to_have_value(share.replace("reappraisal", "distraction"))
        page.locator("#reset").press("Enter")
        expect(link).to_have_value(default)
        assert not rejected, f"Unexpected traffic when sharing a view: {rejected}"
    finally:
        page.remove_listener("websocket", socket)
        page.unroute("**/*", guard)


def check_unavailable(page, url, frozen):
    # Fault injection only affects this single static script. Start a fresh
    # document each time so a stale chart cannot satisfy a failed load.
    raw = frozen
    single = next(i for i, row in enumerate(raw["rows"]) if row["kircanski_contrast"] != "all_three")
    shared = next(i for i, row in enumerate(raw["rows"]) if row["kircanski_contrast"] == "all_three")
    fixtures = {
        "missing": None,
        "incomplete": {**raw, "rows": raw["rows"][:-1]},
        "duplicate": {**raw, "rows": raw["rows"][:-1] + [raw["rows"][0]]},
        "invalid revision": {**raw, "revision": "main"},
    }
    for case, index, values in [
        ("mixed data", shared, {"q": 1}), ("missing HK", single, {"hk_hi": None}),
        ("reversed limits", single, {"ci_lo": 2, "ci_hi": -2}),
    ]:
        data = copy.deepcopy(raw)
        data["rows"][index].update(values)
        fixtures[case] = data

    script = url + "estimates-data.js"
    for case, payload in fixtures.items():
        calls = []

        def inject(route):
            calls.append(route.request.method)
            if payload is None:
                route.abort("failed")
            else:
                route.fulfill(content_type="application/javascript",
                              body="window.reviewEstimates = " + json.dumps(payload) + ";")

        page.route(script, inject)
        try:
            response = page.goto(url + "estimates.html?theme=light")
            assert response and response.ok and calls == ["GET"], case
            expect(page.locator("#error[role=alert]")).to_be_visible()
            expect(page.locator("#results")).to_be_hidden()
            expect(page.locator("#sources")).to_be_hidden()
            expect(page.locator("#error a")).to_have_attribute("href", REPO.replace("/blob/", "/tree/main/meta-analysis"))
        finally:
            page.unroute(script, inject)


def check_estimates(page: Page, url: str) -> None:
    """Run on a local, network-guarded guest page at the caller's viewport."""
    response = page.goto(url + "estimates.html?theme=dark")
    assert response and response.ok
    expect(page.get_by_role("heading", name="Interval explorer", level=1)).to_be_visible()
    expect(page.locator("#results")).to_be_visible()
    expect(page.locator("#error")).to_be_hidden()
    expect(page.locator("#summary[role=status]")).to_have_attribute("aria-atomic", "true")
    expect(page.locator("#shared")).to_contain_text("may understate uncertainty")
    expect(page.locator("#guide")).to_contain_text("no independent replication or clinical guidance")
    expect(page.locator("#guide")).to_contain_text("do not predict an individual or a new study")
    frozen = page.evaluate("window.reviewEstimates")
    check_sources(page, frozen["revision"])

    for current, next_theme in [("dark", "Light"), ("light", "Dark")]:
        expect(page.locator("html")).to_have_attribute("data-theme", current)
        expect(page.locator("#back")).to_have_attribute("href", f"/?theme={current}#research")
        expect(page.locator("#notebook")).to_have_attribute("href", f"/review.html?theme={current}")
        expect(page.locator("#theme")).to_have_accessible_name(next_theme + " theme")
        if current == "dark":
            page.locator("#theme").click()

    controls = page.locator("#results select")
    for label in ["Kircanski comparison", "Paired correlation r", "Tabibnia study"]:
        expect(page.get_by_role("combobox", name=label)).to_be_enabled()
    revision = frozen["revision"]
    default = "#view=" + revision + "/all/0.5/included"
    link = page.locator("#view-url")
    expect(page).to_have_url(url + "estimates.html")
    expect(link).to_have_accessible_name("Link to this view")
    expect(link).to_have_js_property("readOnly", True)
    expect(link).to_have_value(PUBLIC + default)
    expect(page.locator("#select-link")).to_have_accessible_name("Select link")
    expect(page.locator("#view-warning")).to_be_hidden()
    assert page.evaluate(VALUES) == DEFAULTS
    controls.nth(0).select_option(CONTRASTS[1])
    controls.nth(1).select_option("0.75")
    controls.nth(2).select_option("omitted")
    expect(page.locator("#summary")).to_contain_text("5 studies · 5 contrasts")
    expect(page.locator("#chart [data-interval]")).to_have_count(9)
    share = link.input_value()
    chart = page.locator("#chart").inner_text()
    page.locator("#exact > summary").press("Enter")
    expect(page.locator("#exact")).to_have_js_property("open", True)
    check_layout(page)
    assert page.evaluate(GRID, {"source": frozen, "contrasts": CONTRASTS, "publicPage": PUBLIC}) == [96, 240]
    assert page.evaluate("window.reviewEstimates") == frozen, "Explorer changed its source rows"
    page.get_by_role("button", name="Reset defaults").press("Enter")
    assert page.evaluate(VALUES) == DEFAULTS
    expect(page).to_have_url(url + "estimates.html" + default)
    expect(link).to_have_value(PUBLIC + default)
    expect(page.locator("#shared")).to_be_visible()
    expect(page.locator("#chart [data-interval]")).to_have_count(3)
    expect(page.locator("#summary")).to_contain_text("6 studies · 8 contrasts")
    check_layout(page)
    if page.viewport_size and page.viewport_size["width"] < 500:
        original = page.viewport_size
        try:
            page.set_viewport_size({"width": 320, "height": 568})
            page.evaluate("document.documentElement.style.setProperty('font-size', '200%', 'important')")
            expect(page.locator("html")).to_have_css("font-size", "32px")
            check_layout(page)
            page.locator("#contrast").select_option(CONTRASTS[-1])
            page.locator("#select-link").press("Enter")
            expect(link).to_be_focused()
            check_layout(page)
        finally:
            page.set_viewport_size(original)
    check_shared_view(page, url, revision, share, chart)
    check_unavailable(page, url, frozen)
    response = page.goto(url + "estimates.html")
    assert response and response.ok
    expect(page.locator("#results")).to_be_visible()
    expect(page.locator("#error")).to_be_hidden()
