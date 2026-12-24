"""Offline guest checks for the paired source-sensitivity views."""
from itertools import product
import json
import re

from playwright.sync_api import Page, expect

PUBLIC = "https://mikhaeelwahba.vercel.app/sources.html"
ROOT = "https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/"
CONTROLS = ["contrast", "paired-r", "method", "interval"]
STUDIES = ["tabibnia2008", "niles2015", "matejka2013"]
COMPARATORS = {"exposure": "exposure-only", "distraction": "distraction", "reappraisal": "reappraisal"}
OPTIONS = [list(COMPARATORS), ["0", "0.25", "0.5", "0.75"], ["DL", "REML", "PM"], ["ci", "hk", "mkh"]]
DEFAULT = ("exposure", "0.5", "DL", "mkh", "111")
EXAMPLE = ("distraction", "0.75", "PM", "hk", "010")


def fragment(revision, choice):
    contrast, r, method, interval, bits = choice
    return f"#view=1&source={revision}&contrast={contrast}&r={r}&method={method}&interval={interval}&omit={bits}"


def cases(snapshot):
    """Use exact input strings, independent of the renderer's lookup and drawing."""
    rows = snapshot["rows"]
    assert len(rows) == 288
    for contrast, r, method, interval in product(*OPTIONS):
        comparator = f"Kircanski 2012 (vs. {COMPARATORS[contrast]})"
        options = [row for row in rows if row["kircanski_contrast"] == comparator
                   and row["paired_r"] == r and row["method"] == method]
        assert len(options) == 8
        full, = [row for row in options if all(row[key] == "included" for key in STUDIES)]
        for bits in product("01", repeat=3):
            states = ["omitted" if bit == "1" else "included" for bit in bits]
            subset, = [row for row in options if [row[key] for key in STUDIES] == states]
            settings = (contrast, r, method, interval, "".join(bits))
            expected = []
            for row, count in [(full, 6), (subset, 6 - states.count("omitted"))]:
                assert row["studies"] == row["contrasts"] == str(count)
                exact = [row[key] for key in ("g", interval + "_lo", interval + "_hi", "tau2", "q")]
                expected.append([count, exact, float(exact[1]) <= 0 <= float(exact[2])])
            yield settings, fragment(snapshot["revision"], settings), expected


GRID = r"""
({cases, controls, studies, publicUrl})=>{
    const el=id=>document.getElementById(id);
    const initial=history.length;
    let checked=0, tiny=0;
    function format(raw, sign=false) {
        const n=Number(raw), near=n!==0 && Math.abs(n)<0.0005;
        if(near) tiny++;
        return (n<0?'−':n>0 && sign?'+':'') + Math.abs(n).toFixed(near?6:3);
    }
    for(const [settings, hash, records] of cases) {
        const check=(ok,msg)=>{ if(!ok) throw Error(settings.join('/')+' '+msg) };
        controls.forEach((id,i)=>{el(id).value=settings[i]});
        studies.forEach((id,i)=>{el(id).checked=settings[4][i]==='1'});
        el('interval').dispatchEvent(new Event("change", {bubbles:true}));
        check(el('view-url').value===publicUrl+hash && el('view-warning').hidden, "share");
        check(location.hash===hash && !location.search && el('address-warning').hidden, "address "+location.hash);
        check(history.length===initial, "history length "+initial+" to "+history.length);
        const rows=el('chart').querySelectorAll(':scope > li'), values=el('values').children;
        check(rows.length===2 && values.length===2, "row count");
        records.forEach(([count,exact,zero],i)=>{
            const [g,lo,hi]=exact, row=rows[i], name=i?'selected':'full';
            check(row.dataset.fit===name && values[i].dataset.fit===name, "row order");
            check(row.dataset.studies===String(count) && row.dataset.zero===String(zero), "studies / zero");
            const title=(i?'Selection':'Reference')+' · '+count+' studies';
            check(row.querySelector('strong').textContent===title && values[i].querySelector('h3').textContent===title, "label");
            const actual=values[i].querySelectorAll(':scope > dl > dd');
            check(actual.length===5 && exact.every((t,j)=>actual[j].textContent===t), "exact source fields");
            for(const [cls,want] of Object.entries({point:format(g),bounds:'['+format(lo)+', '+format(hi)+']',
                crossing:zero?'Includes 0':'Excludes 0'})) {
                check(row.querySelector('.'+cls).textContent===want, cls+' expected '+want);
            }
            for(const [cls,attr,n] of [['mean','cx',g],['range','x1',lo],['range','x2',hi],['zero','x1',0],['zero','x2',0]]) {
                const value=row.querySelector('svg .'+cls).getAttribute(attr);
                check(value.endsWith('%') && Math.abs(parseFloat(value)-(60+40*n))<1e-7,cls+' '+attr);
            }
            checked++;
        });
        const [full, selected]=records, total=selected[0], summary=el('summary').textContent;
        check(summary.startsWith(total+' of 6 studies retained.'), 'retained count');
        check(el('small-study-note').hidden===(total!==3), 'small-study caution');
        check(total===6?summary.includes('identical'):summary.includes('('+format(selected[1][0]-full[1][0],true)+')'), 'shift');
        check(summary.endsWith((selected[2]?(full[2]?'include':'includes'):(full[2]?'excludes':'exclude'))+' zero.'), 'zero summary');
    }
    return [checked,tiny];
}
"""


def layout(page):
    page.evaluate("document.fonts.ready")
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
    problems = page.evaluate("""() => {
        const bad=[], rect=el=>el.getBoundingClientRect();
        if(document.documentElement.scrollWidth > innerWidth+1) bad.push('page');
        for(const node of document.querySelectorAll('header,main,fieldset,button,select,summary,dd,#revision,textarea,'+
            '#chart > li,#chart .bounds,.point,.crossing,#axis span,section,label')){
            const r=rect(node);
            if(r.width && (r.left < -1 || r.right > innerWidth+1 || (node.clientWidth && node.scrollWidth>node.clientWidth+1)))
                bad.push(node.id || node.tagName);
        }
        const axis=rect(document.getElementById('axis'));
        const ticks=[...document.querySelectorAll('#axis span')].map(rect);
        for(let i=1;i<ticks.length;i++) {
            const a=ticks[i-1], b=ticks[i];
            if(a.right>b.left && a.top<b.bottom && a.bottom>b.top) bad.push("tick overlap");
        }
        for(const svg of document.querySelectorAll('#chart svg')){
            const box=rect(svg);
            if(!box.width || Math.abs(axis.left-box.left)>1 || Math.abs(axis.width-box.width)>1) bad.push("alignment");
            const zero=ticks[2];
            if(Math.abs((zero.left+zero.right)/2-box.left-.6*box.width)>1) bad.push("zero position");
        }
        return bad;
    }""")
    assert not problems, (page.viewport_size, problems)


def invalid_data(page, url, snapshot):
    first, *tail = snapshot["rows"]
    fixtures = [None, dict(snapshot, revision="bad"), dict(snapshot, rows=tail),
                dict(snapshot, rows=[tail[0], *tail])]
    for change in [dict(studies="2"), dict(g="NaN"), dict(tau2=4), dict(method="X"), dict(hk_hi="2.0000000000")]:
        fixtures.append(dict(snapshot, rows=[dict(first, **change), *tail]))
    script = url + "sources-data.js"
    for item in fixtures:
        requests = []

        def intercept(route):
            requests.append(route.request.method)
            if item is None:
                route.abort("failed")
            else:
                route.fulfill(content_type="application/javascript", body="window.reviewSources="+json.dumps(item)+";")

        page.route(script, intercept)
        try:
            assert page.goto(url + "sources.html").ok
            assert requests == ["GET"]
            expect(page.locator("#error[role=alert]")).to_be_visible()
            expect(page.locator("#results")).to_be_hidden()
            expect(page.locator("#sources")).to_be_hidden()
            expect(page.locator("#chart > li")).to_have_count(0)
        finally:
            page.unroute(script, intercept)


def exercise(page, url, guard):
    base = url + "sources.html"
    assert page.goto(base+"?theme=dark").ok
    expect(page.locator("#results")).to_be_visible()
    expect(page.locator("#error")).to_be_hidden()
    snapshot = page.evaluate("window.reviewSources")
    revision = snapshot["revision"]
    assert re.fullmatch(r"[a-f0-9]{40}", revision)
    expect(page.locator("#revision")).to_have_text(revision)
    for key, target in [("csv", "meta-analysis/source_sensitivity_v1.csv"),
                        ("methods", "docs/methodology-deep-dive.md#source-sensitivity")]:
        expect(page.locator("#"+key)).to_have_attribute("href", ROOT+revision+"/"+target)
    for theme in ("dark", "light"):
        expect(page.locator("html")).to_have_attribute("data-theme", theme)
        expect(page.locator("#back")).to_have_attribute("href", f"/?theme={theme}#research")
        for key, target in (("influence","influence"), ("estimates","estimates"), ("notebook","review")):
            expect(page.locator("#"+key)).to_have_attribute("href", f"/{target}.html?theme={theme}")
        if theme == "dark":
            page.locator("#theme").click()
    link = page.locator("#view-url")
    expect(link).to_have_accessible_name("Link to this view")
    expect(link).to_have_js_property("readOnly", True)
    expect(link).to_have_value(PUBLIC+fragment(revision, DEFAULT))
    expect(page.locator("#summary[role=status]")).to_contain_text("3 of 6 studies retained.")
    expect(page.locator("#small-study-note")).to_be_visible()
    assert page.locator("#axis span").all_text_contents() == ["−1.5","−1","0","+1"]
    assert page.locator("#chart .point").all_text_contents() == ["−0.415","−0.226"]
    assert page.locator("#chart .crossing").all_text_contents() == ["Excludes 0","Includes 0"]
    for i, key in enumerate(CONTROLS):
        control = page.locator("#"+key)
        expect(control).to_have_accessible_name(re.compile(r"\S"))
        expect(control).to_have_value(DEFAULT[i])
        assert sorted(control.evaluate("el=>Array.from(el.options,o=>o.value)")) == sorted(OPTIONS[i])
        control.select_option(EXAMPLE[i])
    for study in STUDIES:
        checkbox = page.locator("#"+study)
        expect(checkbox).to_have_accessible_name("Omit "+study[:-4].capitalize()+" "+study[-4:])
        expect(checkbox).to_have_accessible_description(re.compile(r"\S"))
        expect(checkbox).to_be_checked()
        if study != "niles2015":
            checkbox.press("Space")
            expect(checkbox).not_to_be_checked()
    chosen = fragment(revision, EXAMPLE)
    expect(link).to_have_value(PUBLIC+chosen)
    expect(page.locator("#small-study-note")).to_be_hidden()
    before = page.locator("#chart").inner_text()
    page.locator("#exact summary").press("Enter")
    expect(page.locator("#values")).to_be_visible()
    layout(page)
    if page.viewport_size and page.viewport_size["width"] < 500:
        initial = page.viewport_size
        try:
            page.set_viewport_size({"width":320, "height":568})
            page.evaluate("document.documentElement.style.setProperty('font-size','200%','important')")
            expect(page.locator("html")).to_have_css("font-size","32px")
            # WebKit can update the root size before its container queries settle.
            # Require the left endpoint to move onto its own line before measuring.
            expect(page.locator("#axis span:first-child")).not_to_have_css("top", "0px")
            layout(page)
        finally:
            page.set_viewport_size(initial)
    page.goto("about:blank")
    assert page.goto(base+chosen).ok
    expect(link).to_have_value(PUBLIC+chosen)
    assert page.locator("#chart").inner_text() == before
    page.locator("#select-link").press("Enter")
    expect(link).to_be_focused()
    assert link.evaluate("el=>[el.selectionStart,el.selectionEnd]") == [0, len(PUBLIC+chosen)]
    page.locator("a[href='#guide']").click()
    expect(page).to_have_url(base+"#guide")
    expect(link).to_have_value(PUBLIC+chosen)
    warning = page.locator("#view-warning")
    stale = ("1" if revision[0] != "1" else "0") + revision[1:]
    for bad in [chosen.replace(revision, stale), chosen[:-1], chosen[:-1]+"2", chosen+"&omit=001",
                chosen.replace("0.75","0.6"), chosen+"&notes=fictional"]:
        page.evaluate("v=>{location.hash=v}", bad)
        expect(warning).to_be_visible()
        expect(link).to_have_value(PUBLIC+fragment(revision, DEFAULT))
        page.evaluate("v=>{location.hash=v}", chosen)
        expect(warning).to_be_hidden()
        expect(link).to_have_value(PUBLIC+chosen)
    page.locator("#reset").press("Enter")
    expect(link).to_have_value(PUBLIC+fragment(revision, DEFAULT))
    expect(page.locator("#small-study-note")).to_be_visible()
    # The share field must remain useful when a browser refuses address changes.
    for failure in ("silent", "throw"):
        page.evaluate("""mode => {
            history.replaceState = () => {
                if (mode === 'throw') throw new DOMException('Limited', 'SecurityError');
            };
        }""", failure)
        page.locator("#niles2015").press("Space")
        expect(page.locator("#address-warning")).to_be_visible()
        current = PUBLIC + fragment(revision, (*DEFAULT[:4], "101"))
        expect(link).to_have_value(current)
        page.locator("#address-warning a").click()
        expect(page).to_have_url(base+"#view-url")
        expect(link).to_have_value(current)
        expect(warning).to_be_hidden()
        page.evaluate("delete history.replaceState")
        page.locator("#reset").press("Enter")
        expect(page.locator("#address-warning")).to_be_hidden()
        expect(link).to_have_value(PUBLIC+fragment(revision, DEFAULT))
        expect(page).to_have_url(base+fragment(revision, DEFAULT))
    # Give each burst a fresh session history. Reusing one tab lets pending
    # navigations from a prior batch change the initial length in Firefox.
    matrix = list(cases(snapshot))
    count = tiny = 0
    for offset in range(0, len(matrix), 72):
        batch = page.context.new_page()
        errors = []
        try:
            batch.route("**/*", guard)
            batch.on("pageerror", lambda error: errors.append(str(error)))
            assert batch.goto(base+"?theme=light").ok
            expect(batch.locator("#results")).to_be_visible()
            assert batch.evaluate("window.reviewSources") == snapshot
            n, small = batch.evaluate(GRID, dict(cases=matrix[offset:offset+72], controls=CONTROLS,
                                                studies=STUDIES, publicUrl=PUBLIC))
            assert not errors, errors
        finally:
            batch.close()
        count += n
        tiny += small
    assert count == 1728 and tiny > 0 and page.evaluate("window.reviewSources") == snapshot
    invalid_data(page, url, snapshot)


def check_sources(page: Page, url: str) -> None:
    """Check all 864 views using the bundled source rows under the caller's static route guard."""
    allowed = {url+name for name in (
        "sources.html", "sources.html?theme=dark", "sources.html?theme=light", "sources.css", "sources.js",
        "sources-data.js", "portfolio.css", "estimates.css", "theme.js", "mark.svg",
        "fonts/newsreader.woff2", "fonts/hanken.woff2",
    )}
    unexpected = []
    pages = page.context.pages

    def guard(route):
        req = route.request
        if req.method == "GET" and req.post_data_buffer is None and req.url.split("#",1)[0] in allowed:
            route.fallback()
        else:
            unexpected.append(req.resource_type)
            route.abort()

    page.route("**/*", guard)
    try:
        exercise(page, url, guard)
        assert not unexpected and page.context.pages == pages, unexpected
    finally:
        page.unroute("**/*", guard)
