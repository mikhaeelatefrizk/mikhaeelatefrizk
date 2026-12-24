"""Exercise the Bindsight presentation offline. Usage: python check_viewer.py [presentation]"""

import argparse
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ORIGIN = "https://viewer.invalid"
ASSETS = {
    "nav.js": "text/javascript",
    "navigation.css": "text/css",
    "frame.css": "text/css",
    "workspace.css": "text/css",
    "study.png": "image/png",
    "fonts/hanken.woff2": "font/woff2",
    "fonts/newsreader.woff2": "font/woff2",
}
# Only presentation landmarks. No application scripts, network or research data.
SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Viewer navigation fixture</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="/folio/frame.css">
<link rel="stylesheet" href="/folio/workspace.css">
<script src="/folio/nav.js" data-project="bindsight"></script>
</head><body>
<a class="skip" href="#main">Skip to workspace</a>
<div id="mw-navigation"></div>
<section class="mw-plate" data-edition="bindsight">
  <div class="folio-art" aria-hidden="true">
    <svg viewBox="737 74 612 798"><image href="/folio/study.png" width="1363" height="936"/></svg>
  </div>
  <div class="folio-shell"><div class="folio-copy">
    <p class="folio-kicker">Free access <b>·</b> Read-only viewer</p>
    <p class="folio-title" id="project-title"><span>Bindsight</span></p>
    <div class="folio-actions">
      <a class="folio-continue" href="#structures">Explore results</a>
      <a class="folio-evidence" href="#evidence">Read the evidence</a>
    </div>
  </div></div>
  <div class="folio-caption" aria-hidden="true"><span>Fig. 02</span><i></i>Ribbon fold study</div>
</section>
<main id="main" tabindex="-1">
  <div id="load-error" role="alert" hidden><button type="button">Retry</button></div>
  <h1>Workspace</h1>
  <div id="links">
    <a href="#methods">About <span aria-hidden="true">↗</span></a>
    <a href="#methods">Source ↗</a>
    <a href="#methods">More <b aria-hidden="true">↗</b></a>
    <a id="pending">Pending ↗</a>
    <a href="#methods">A ↗ B</a>
  </div>
  <div id="binder-list"></div>
  <div class="molecule-controls"><button type="button">Viewer controls</button></div>
</main>
</body></html>"""


def tab_to(page, target):
    expect(target).to_be_visible()
    for _ in range(16):
        if target.evaluate("el => el.getRootNode().activeElement === el"):
            return
        page.keyboard.press("Tab")
    expect(target).to_be_focused(timeout=500)


def active(page, section):
    # Desktop rail and mobile index must agree, even when one is hidden.
    for menu in (".spine", ".mobile-index"):
        link = page.locator(f'#mw-navigation {menu} nav a[aria-current="location"]')
        expect(link).to_have_count(1)
        expect(link).to_have_attribute("href", "#" + section)


def check_menu(page):
    page.goto(ORIGIN + "/?theme=light#methods")
    opener = page.get_by_role("button", name="Open section index", exact=True)
    expect(opener).to_be_visible()
    active(page, "methods")
    page.keyboard.press("Tab")
    skip = page.locator("a.skip")
    expect(skip).to_be_focused()
    expect(skip).to_be_in_viewport(ratio=0.99)
    page.keyboard.press("Enter")
    expect(page.locator("#main")).to_be_focused()
    expect(page).to_have_url(ORIGIN + "/?theme=light#methods")
    active(page, "methods")
    switch = page.get_by_role("button", name="Light theme. Switch to dark theme")
    tab_to(page, switch)
    page.keyboard.press("Space")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    tab_to(page, opener)
    page.keyboard.press("Enter")
    panel = page.get_by_role("dialog", name="Section index")
    expect(panel).to_be_visible()
    expect(opener).to_have_attribute("aria-expanded", "true")
    expect(panel.get_by_role("button", name="Close")).to_be_focused()
    back = panel.get_by_role("link", name="All projects", exact=True)
    expect(back).to_have_attribute("href", "https://mikhaeelwahba.vercel.app/?theme=dark#projects")
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(opener).to_be_focused()
    expect(opener).to_have_attribute("aria-expanded", "false")
    expect(page).to_have_url(ORIGIN + "/?theme=dark#methods")
    page.keyboard.press("Enter")
    tab_to(page, panel.locator('nav a[href="#evidence"]'))
    page.keyboard.press("Enter")
    expect(panel).to_be_hidden()
    expect(page.locator("#main")).to_be_focused()
    active(page, "evidence")


def check_touch_dismissal(page):
    # Reload before each tap. A preceding keyboard open would give the
    # dialog a return target that a first-time touch visitor may not have.
    for width, height, dismiss in ((390, 844, "tap"), (844, 390, "escape")):
        url = ORIGIN + f"/?theme=dark&dismiss={dismiss}#methods"
        page.set_viewport_size({"width": width, "height": height})
        page.goto(url)
        page.add_style_tag(content="html {font-size:200% !important}")
        page.evaluate("document.fonts.ready")
        opener = page.locator("#mw-navigation #open")
        panel = page.get_by_role("dialog", name="Section index")
        close = panel.get_by_role("button", name="Close")
        opener.tap()
        expect(opener).to_have_attribute("aria-expanded", "true")
        expect(close).to_be_focused()
        if dismiss == "tap":
            close.tap()
        else:
            page.keyboard.press("Escape")
        expect(panel).to_be_hidden()
        expect(opener).to_have_attribute("aria-expanded", "false")
        expect(opener).to_be_focused()
        expect(opener).to_be_in_viewport(ratio=0.99)
        page.keyboard.press("Shift+Tab")
        expect(page.locator(".topbar .theme-switch")).to_be_focused()
        expect(page).to_have_url(url)


def check_responsive_focus(page):
    """Retain the keyboard position when the compact index becomes a rail."""
    phone = {"width": 390, "height": 844}
    desktop = {"width": 1180, "height": 820}
    page.set_viewport_size(phone)
    url = ORIGIN + "/?theme=light#methods"
    page.goto(url)
    opener = page.get_by_role("button", name="Open section index")
    menu = page.get_by_role("dialog", name="Section index")
    rail = page.locator(".spine")
    tab_to(page, opener)
    page.keyboard.press("Enter")
    # The highlighted link need not be the current section.
    tab_to(page, menu.locator('nav a[href="#evidence"]'))
    page.set_viewport_size(desktop)
    expect(menu).to_be_hidden()
    expect(rail.locator('nav a[href="#evidence"]')).to_be_focused()
    expect(opener).to_have_count(0)
    active(page, "methods")
    page.set_viewport_size(phone)
    expect(opener).to_be_focused()
    expect(opener).to_have_attribute("aria-expanded", "false")
    expect(menu).to_be_hidden()

    # The theme control exists in both layouts. Other content must keep focus.
    page.keyboard.press("Shift+Tab")
    expect(page.locator(".topbar .theme-switch")).to_be_focused()
    page.set_viewport_size(desktop)
    expect(rail.locator(".theme-switch")).to_be_focused()
    page.set_viewport_size(phone)
    expect(page.locator(".topbar .theme-switch")).to_be_focused()
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(menu.get_by_role("button", name="Close")).to_be_focused()
    page.set_viewport_size(desktop)
    expect(rail.locator('nav a[href="#methods"]')).to_be_focused()
    content = page.locator(".molecule-controls button")
    content.focus()
    page.set_viewport_size(phone)
    expect(opener).to_be_visible()
    expect(content).to_be_focused()
    page.set_viewport_size(desktop)
    expect(rail).to_be_visible()
    expect(content).to_be_focused()
    expect(page).to_have_url(url)
    page.set_viewport_size(phone)


def check_interrupted_navigation(page):
    """The four section links must work before CSS arrives and after a failure."""
    stylesheet = ORIGIN + "/folio/navigation.css"
    phone = {"width": 390, "height": 844}
    desktop = {"width": 1180, "height": 820}
    for outcome, size in [("late", phone), ("late", desktop), ("reading", phone), ("missing", phone)]:
        pending = []
        page.set_viewport_size(size)
        page.route(stylesheet, lambda route: pending.append(route))
        try:
            # A unique document URL prevents a fragment-only history traversal.
            path = f"/?theme=dark&test={outcome}-{size['width']}#methods"
            with page.expect_request(stylesheet, timeout=5000):
                page.goto(ORIGIN + path, wait_until="domcontentloaded")
            if outcome in ("reading", "missing"):
                page.locator("html").evaluate("root => root.dir = 'rtl'")
            nav = page.get_by_role("navigation", name="Project sections")
            expect(nav.get_by_role("link")).to_have_count(4)
            expect(page.get_by_role("button", name="Open section index")).to_have_count(0)
            target = nav.locator('a[href="#evidence"]')
            tab_to(page, target)
            assert len(pending) == 1
            if outcome == "missing":
                pending.pop().abort()
                page.wait_for_load_state("load")
                expect(target).to_be_focused()
                page.keyboard.press("Enter")
                expect(page.locator("#main")).to_be_focused()
                active(page, "evidence")
                page.set_viewport_size(desktop)
                expect(nav.get_by_role("link")).to_have_count(4)
            else:
                content = page.locator(".molecule-controls button")
                if outcome == "reading":
                    content.focus()
                # Continue to the fixture's local asset handler. Never go online.
                pending.pop().fallback()
                page.wait_for_load_state("load")
                if outcome == "reading":
                    expect(page.get_by_role("button", name="Open section index")).to_be_visible()
                    expect(content).to_be_focused()
                    expect(page.locator("html")).to_have_attribute("dir", "rtl")
                elif size == phone:
                    expect(page.get_by_role("button", name="Open section index")).to_be_focused()
                    expect(nav).to_have_count(0)
                else:
                    expect(target).to_be_focused()
                active(page, "methods")
        finally:
            for route in pending:
                route.abort()
            page.unroute(stylesheet)
    page.set_viewport_size(phone)


def check_back(page):
    page.goto(ORIGIN + "/")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    link = page.locator(".folio-evidence")
    tab_to(page, link)
    page.keyboard.press("Enter")
    expect(page).to_have_url(ORIGIN + "/#evidence")
    expect(page.locator("#main")).to_be_focused()
    active(page, "evidence")
    page.go_back()
    expect(page).to_have_url(ORIGIN + "/")
    expect(link).to_be_visible()
    expect(link).to_be_focused()
    expect(link).to_be_in_viewport()
    active(page, "structures")
    for attempt in range(2):
        page.go_forward()
        expect(page).to_have_url(ORIGIN + "/#evidence")
        expect(page.locator("#main")).to_be_focused()
        if attempt:
            page.get_by_role("button", name="Open section index").click()
            expect(page.get_by_role("dialog")).to_be_visible()
        page.go_back()
        expect(page).to_have_url(ORIGIN + "/")
        expect(page.get_by_role("dialog")).to_be_hidden()
        expect(link).to_be_focused()
        expect(link).to_be_in_viewport()
        active(page, "structures")


def check_theme_traversal(page):
    """Crossing a query-string change can suppress the browser's hashchange."""
    plate = page.locator(".mw-plate")
    root = page.locator("html")
    for width in (1180, 390):
        page.set_viewport_size({"width": width, "height": 844})
        start = ORIGIN + f"/?theme=light&case={width}"
        destination = ORIGIN + f"/?theme=dark&case={width}#evidence"
        page.goto(start)
        cover = page.locator(".folio-evidence")
        cover.press("Enter")
        expect(page.locator("#main")).to_be_focused()
        page.locator("#mw-navigation .theme-switch:visible").click()
        expect(page).to_have_url(destination)
        expect(root).to_have_attribute("data-theme", "dark")
        history_size = page.evaluate("history.length")
        for attempt in range(2):
            if attempt and width < 1024:
                page.get_by_role("button", name="Open section index").click()
                expect(page.get_by_role("dialog")).to_be_visible()
            page.go_back()
            expect(page).to_have_url(start)
            expect(page.get_by_role("dialog")).to_be_hidden()
            expect(plate).to_be_visible()
            expect(cover).to_be_focused()
            expect(cover).to_be_in_viewport()
            expect(root).to_have_attribute("data-theme", "light")
            expect(page.locator("#mw-navigation [data-return]").first).to_have_attribute(
                "href", "https://mikhaeelwahba.vercel.app/?theme=light#projects"
            )
            active(page, "structures")
            page.go_forward()
            expect(page).to_have_url(destination)
            expect(plate).to_be_hidden()
            expect(page.locator("#main")).to_be_focused()
            expect(root).to_have_attribute("data-theme", "dark")
            active(page, "evidence")
            assert page.evaluate("history.length") == history_size


def check_fallback(page):
    page.goto(ORIGIN + "/#unknown-section")
    active(page, "structures")
    page.evaluate("location.hash = '#evidence'")
    active(page, "evidence")
    page.evaluate("location.hash = '#unknown-section'")
    active(page, "structures")


def check_icons(page):
    page.goto(ORIGIN + "/?test=icons")
    group = page.locator("#links")
    expect(group.locator("svg.mw-link-icon")).to_have_count(4)
    expect(group.locator("#pending:not([href]) svg")).to_be_visible()
    for label in ("About", "Source", "More"):
        link = group.get_by_role("link", name=label, exact=True)
        expect(link).to_have_attribute("href", "#methods")
        expect(link.locator("svg")).to_have_attribute("aria-hidden", "true")
        expect(link.locator("svg")).to_be_visible()
    expect(group.locator("a").last).to_have_text("A ↗ B")


def check_shortcuts(page):
    page.goto(ORIGIN + "/?test=shortcuts#structures")
    jumps = page.locator("a.skip, .mw-skip-list")
    expect(jumps).to_have_count(2)
    # A transformed ancestor can bring an off-screen fixed button back into
    # the visible area during the entry animation, particularly in Safari.
    page.add_style_tag(content="main { transform: translateZ(0); margin-top: 12rem }")
    for jump in jumps.all():
        expect(jump).to_have_css("opacity", "0")
        expect(jump).to_have_css("pointer-events", "none")
        tab_to(page, jump)
        expect(jump).to_be_focused()
        expect(jump).to_have_css("opacity", "1")
        expect(jump).to_have_css("pointer-events", "auto")
        expect(jump).to_have_css("clip-path", "none")
        expect(jump).to_be_in_viewport(ratio=0.99)
        if not jump.evaluate("""el => {
            const {x, y, width, height} = el.getBoundingClientRect();
            return el.contains(document.elementFromPoint(x + width / 2, y + height / 2));
        }"""):
            raise AssertionError("Focused shortcut is covered")
    page.keyboard.press("Enter")
    expect(page.locator(".molecule-controls button")).to_be_focused()
    expect(jumps.last).to_have_css("opacity", "0")


def check_retry_focus(page):
    """The viewer hides its alert on activation, then replaces Retry on another failure."""
    url = ORIGIN + "/?test=retry#structures"
    page.goto(url)
    main = page.locator("#main")
    alert = page.locator("#load-error")
    retry = alert.get_by_role("button", name="Retry")
    alert.evaluate("""el => {
        el.hidden = false;
        el.querySelector('button').addEventListener('click', () => el.hidden = true, {once:true});
    }""")
    tab_to(page, retry)
    page.keyboard.press("Enter")
    expect(alert).to_be_hidden()
    expect(main).to_be_focused()
    expect(main).to_be_in_viewport()
    expect(page).to_have_url(url)

    # A second failure must remain reachable and must not move focus by itself.
    alert.evaluate("""el => {
        el.replaceChildren(el.firstElementChild.cloneNode(true));
        el.hidden = false;
    }""")
    expect(page.get_by_role("alert")).to_be_visible()
    expect(main).to_be_focused()
    page.keyboard.press("Tab")
    expect(retry).to_be_focused()
    page.keyboard.press("Enter")
    expect(retry).to_be_focused()
    # Emulate a delayed dismissal after the user has continued tabbing.
    jump = page.locator(".mw-skip-list")
    tab_to(page, jump)
    alert.evaluate("el => el.hidden = true")
    page.evaluate("new Promise(requestAnimationFrame)")
    expect(jump).to_be_focused()
    expect(page).to_have_url(url)


def check_cover_spacing(page):
    """An absolutely positioned caption used to overlap the second line of the label."""
    fonts = "**/folio/fonts/*.woff2"
    for blocked in (False, True):
        if blocked:
            page.route(fonts, lambda route: route.abort())
        try:
            page.goto(ORIGIN + f"/?cover={int(blocked)}")
            for width, height, zoom in [(320, 568, 100), (320, 568, 200), (390, 844, 200)]:
                page.set_viewport_size({"width": width, "height": height})
                page.evaluate("z => document.documentElement.style.fontSize = z + '%'", zoom)
                page.evaluate("document.fonts.ready")
                skip = page.locator("a.skip")
                skip.focus()
                box = skip.bounding_box()
                assert box["x"] >= 5 and box["x"] + box["width"] <= width - 5, box
                assert skip.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
                caption = page.locator(".folio-caption")
                expect(caption).to_be_visible()
                expect(caption).to_contain_text("Ribbon fold study")
                label = caption.bounding_box()
                art = page.locator(".folio-art").bounding_box()
                kicker = page.locator(".folio-kicker").bounding_box()
                assert label["x"] >= 0 and label["x"] + label["width"] <= art["x"], label
                assert label["y"] + label["height"] < kicker["y"], (zoom, blocked, label, kicker)

            # The cover clips overflow. Document width alone can miss the
            # final letters of the title, especially just above 30rem.
            title = page.locator(".folio-title span")
            expect(title).to_have_text("Bindsight")
            for zoom in (100, 200):
                page.evaluate("z => document.documentElement.style.fontSize = z + '%'", zoom)
                expect(page.locator("html")).to_have_css("font-size", f"{zoom * 16 // 100}px")
                for width in (320, 480, 481, 488, 520, 703, 704, 1024, 1281, 1366, 1920):
                    page.set_viewport_size({"width": width, "height": 768})
                    page.evaluate("document.fonts.ready")
                    metrics = title.evaluate("""async el => {
                        await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
                        const col = el.closest('.folio-copy').getBoundingClientRect();
                        const range = document.createRange();
                        range.selectNodeContents(el);
                        const lines = [...range.getClientRects()];
                        const size = parseFloat(getComputedStyle(el).fontSize);
                        // The serif is deliberately optically aligned to the left.
                        return {lines: lines.length, size, start: el.parentElement.getBoundingClientRect().left,
                            end: Math.min(innerWidth, col.right), left: lines[0]?.left, right: lines[0]?.right,
                            collision: (() => {
                                const art = document.querySelector('.folio-art').getBoundingClientRect();
                                return col.top < art.bottom && col.bottom > art.top && col.right > art.left + 1;
                            })()};
                    }""")
                    assert (not metrics["collision"] and metrics["lines"] == 1 and metrics["size"] >= 40
                            and metrics["left"] >= max(0, metrics["start"]) - 1
                            and metrics["right"] <= metrics["end"] + 1), (width, zoom, blocked, metrics)
        finally:
            if blocked:
                page.unroute(fonts)


def check_basic_links(page):
    """A failed frame stylesheet must not remove link stops in WebKit's reduced Tab mode."""
    page.set_viewport_size({"width": 320, "height": 568})
    url = ORIGIN + "/?basic-links"
    frame = ORIGIN + "/folio/frame.css"
    # Represent the wrapper's failure state without running its application.
    shell = SHELL.replace('<html lang="en">', '<html lang="en" class="mw-basic">').replace(
        '<section class="mw-plate"', '<section style="display:none!important" class="mw-plate"'
    ).replace('<main id="main" tabindex="-1">', """
    <div id="mw-startup" hidden><a href="">Reload</a></div>
    <header class="masthead"><a href="#structures">Home</a><a href="#methods">Source</a></header>
    <div class="app-shell"><aside class="rail"><nav>
      <a href="#structures">Explorer</a><a href="#evidence">Evidence</a>
      <a href="#methods">Methods</a><a href="#run">Run locally</a>
    </nav></aside></div>
    <main id="main" tabindex="-1">""")
    page.route(frame, lambda route: route.abort())
    page.route(url, lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=shell))
    try:
        page.goto(url)
        stops = page.locator("a.skip, .masthead a, .rail nav a")
        expect(stops).to_have_count(7)
        for link in stops.all():
            expect(link).to_have_attribute("tabindex", "0")
            page.keyboard.press("Tab")
            expect(link).to_be_focused()
        expect(page.locator("#mw-startup a")).to_have_attribute("tabindex", "0")
        footer = page.locator(".mw-end a")
        expect(footer).to_have_count(6)
        for link in footer.all():
            expect(link).to_have_attribute("tabindex", "0")
        expect(page).to_have_url(url)
    finally:
        page.unroute(url)
        page.unroute(frame)


def check_brand_spacing(page):
    """Text spacing and zoom together used to place the first line above the screen."""
    spacing = "* { line-height:1.5!important; letter-spacing:.12em!important; word-spacing:.16em!important }"
    fonts = "**/folio/fonts/*.woff2"
    for blocked in (False, True):
        if blocked:
            page.route(fonts, lambda route: route.abort())
        try:
            page.set_viewport_size({"width": 433, "height": 748})
            page.goto(ORIGIN + f"/?spacing={int(blocked)}")
            page.add_style_tag(content="html {font-size:200% !important}" + spacing)
            expect(page.locator("html")).to_have_css("font-size", "32px")
            page.locator("#mw-navigation").evaluate("""(host, css) => {
                const style = document.createElement('style');
                style.textContent = css;
                host.shadowRoot.append(style);
            }""", spacing)
            page.evaluate("document.fonts.ready")
            brand = page.locator(".topbar .mobile-brand")
            tab_to(page, brand)
            for width in (320, 390, 432, 433, 480, 520, 568, 640, 768, 1023):
                page.set_viewport_size({"width": width, "height": 748})
                expect(brand).to_be_focused()
                assert brand.evaluate("""async el => {
                    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
                    const bar = el.closest('.topbar');
                    const right = bar.querySelector('button').getBoundingClientRect().left;
                    const range = document.createRange();
                    range.selectNodeContents(el);
                    const lines = [...range.getClientRects()];
                    return lines.length > 0 && [el.getBoundingClientRect(), ...lines].every(r =>
                        r.top >= 0 && r.bottom <= bar.getBoundingClientRect().bottom + 1 &&
                        r.left >= 0 && r.right <= right + 1);
                }"""), (width, blocked)
        finally:
            if blocked:
                page.unroute(fonts)


def check_reflow(page):
    page.set_viewport_size({"width": 320, "height": 568})
    page.goto(ORIGIN + "/")
    page.add_style_tag(content="html {font-size:200% !important}")
    expect(page.locator("html")).to_have_css("font-size", "32px")
    opener = page.get_by_role("button", name="Open section index")
    tab_to(page, opener)
    page.keyboard.press("Enter")
    expect(page.get_by_role("dialog", name="Section index")).to_be_visible()
    page.evaluate("document.fonts.ready")
    # Check internal clipping even if overflow:hidden masks page-level overflow.
    bad = page.locator("#mw-navigation").evaluate("""host => {
        const elements = host.shadowRoot.querySelectorAll(
            '.topbar, .mobile-index, .index-head, .index-page, .micro, a, button'
        );
        return [...elements].filter(el => {
            const r = el.getBoundingClientRect();
            return r.width && (r.left < -1 || r.right > innerWidth + 1 ||
                el.scrollWidth > el.clientWidth + 1);
        }).map(el => [el.className || el.textContent, el.clientWidth, el.scrollWidth]);
    }""")
    if bad:
        raise AssertionError(f"320px menu clipped at 200% text: {bad}")


def check_short_screen(page):
    """Keep a fixed skip link and wrapped menu choices readable on short screens."""
    page.set_viewport_size({"width": 320, "height": 256})
    page.goto(ORIGIN + "/?test=short-screen")
    spacing = "* { line-height:1.5!important; letter-spacing:.12em!important; word-spacing:.16em!important }"
    page.add_style_tag(content="html {font-size:200% !important}" + spacing)
    expect(page.locator("html")).to_have_css("font-size", "32px")
    page.evaluate("document.fonts.ready")
    page.keyboard.press("Tab")
    skip = page.locator("a.skip")
    expect(skip).to_be_focused()
    for offset in (0, 250):
        page.evaluate("y => window.scrollTo(0, y)", offset)
        assert skip.evaluate("""el => {
            const text = document.createRange();
            text.selectNodeContents(el);
            const r = el.getBoundingClientRect();
            return r.top >= 6 && r.bottom <= innerHeight - 6 &&
                el.scrollHeight <= el.clientHeight + 1 &&
                [...text.getClientRects()].every(line => line.top >= 0 && line.bottom <= innerHeight);
        }"""), "Part of the fixed skip link is offscreen"

    page.set_viewport_size({"width": 568, "height": 320})
    page.locator("#mw-navigation").evaluate("""(host, css) => {
        const style = document.createElement("style");
        style.textContent = css;
        host.shadowRoot.append(style);
    }""", spacing)
    opener = page.get_by_role("button", name="Open section index")
    tab_to(page, opener)
    page.keyboard.press("Enter")
    panel = page.get_by_role("dialog", name="Section index")
    expect(panel).to_be_visible()
    target = panel.locator('a[href="#evidence"]')
    tab_to(page, target)

    def fully_visible(link):
        expect(link).to_be_focused()
        assert link.evaluate("""async el => {
            await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
            const box = el.getBoundingClientRect();
            const panel = el.closest("dialog").getBoundingClientRect();
            return box.top >= panel.top + 6 && box.bottom <= panel.bottom - 6;
        }"""), "Wrapped link or its focus outline is clipped by the index"

    fully_visible(target)
    # Reproduce browsers that focus a partially exposed link without scrolling it.
    account = panel.locator(".account-link")
    account.evaluate("""el => {
        const menu = el.closest("dialog");
        menu.scrollTop += el.getBoundingClientRect().top - menu.getBoundingClientRect().bottom + 12;
        el.focus({preventScroll:true});
    }""")
    fully_visible(account)
    page.keyboard.press("Escape")
    expect(opener).to_be_focused()


def check_focused_resize(page):
    """Resizing within one layout does not move focus or fire another focusin."""
    for width, height, end, start_text, end_text, forced in [
        (390, 844, (844, 390), 100, 100, False),
        (390, 844, (844, 390), 200, 200, True),
        (390, 450, (390, 450), 100, 200, False),
        (1180, 820, (1180, 320), 200, 200, True),
    ]:
        page.emulate_media(forced_colors="active" if forced else "none")
        page.set_viewport_size({"width": width, "height": height})
        page.goto(ORIGIN + "/?test=focus-resize")

        def scale(percent):
            page.evaluate("""n => document.documentElement.style.setProperty(
                'font-size', n + '%', 'important')""", percent)
            page.evaluate("document.fonts.ready")
            expect(page.locator("html")).to_have_css("font-size", f"{16 * percent // 100}px")

        scale(start_text)
        if width < 1024:
            opener = page.get_by_role("button", name="Open section index")
            tab_to(page, opener)
            page.keyboard.press("Enter")
            panel = page.get_by_role("dialog", name="Section index")
        else:
            panel = page.locator(".spine")
        enlarged = start_text != end_text
        choice = panel.locator('a[href="#run"]' if enlarged else 'a[href="#methods"]')
        tab_to(page, choice)

        def visible(link, viewport):
            expect(link).to_be_focused()
            # A viewport change reaches WebKit asynchronously. Require three
            # consecutive visible frames in the requested size with no refocus.
            assert link.evaluate("""async (el, [w, h]) => {
                let stable = 0;
                const limit = performance.now() + 1500;
                do {
                    await new Promise(requestAnimationFrame);
                    if (!el.matches(':focus-visible') || el.getRootNode().activeElement !== el) return false;
                    const r = el.getBoundingClientRect();
                    const panel = el.closest('dialog,.spine').getBoundingClientRect();
                    const fits = innerWidth === w && innerHeight === h && r.height > 0 &&
                        r.top >= Math.max(0, panel.top) + 6 &&
                        r.bottom <= Math.min(innerHeight, panel.bottom) - 6;
                    stable = fits ? stable + 1 : 0;
                    if (stable === 3) return true;
                } while (performance.now() < limit);
                return false;
            }""", list(viewport)), f"Focus clipped at {viewport}, {end_text}% final text"

        visible(choice, (width, height))
        page.set_viewport_size({"width": end[0], "height": end[1]})
        scale(end_text)
        visible(choice, end)
        page.keyboard.press("Tab")
        visible(panel.locator('a.back' if enlarged else 'a[href="#run"]'), end)
        if width < 1024:
            page.keyboard.press("Escape")
            expect(opener).to_be_focused()
    page.emulate_media(forced_colors="none")


def check_public_link_focus(page):
    """A keyboard visitor can keep reading the cover and return link after reflow."""
    def visible(link, width, height):
        expect(link).to_be_focused()
        # Wait for native scrolling, the fixed header and the viewport to settle.
        assert link.evaluate("""async (el, [width, height]) => {
            let stable = 0;
            const bar = document.querySelector('#mw-navigation').shadowRoot.querySelector('.topbar');
            const limit = performance.now() + 2000;
            do {
                await new Promise(requestAnimationFrame);
                if (el !== document.activeElement || !el.matches(':focus-visible')) return false;
                const r = el.getBoundingClientRect();
                const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
                const fits = innerWidth === width && innerHeight === height && el.contains(hit) &&
                    r.top >= bar.getBoundingClientRect().bottom + 7 && r.bottom <= height - 7;
                stable = fits ? stable + 1 : 0;
                if (stable === 3) return true;
            } while (performance.now() < limit);
            return false;
        }""", [width, height]), f"Focused {link} obscured at {width} × {height}"

    page.emulate_media(forced_colors="active")
    for footer in (False, True):
        width, height = (390, 844) if footer else (320, 568)
        page.set_viewport_size({"width": width, "height": height})
        url = ORIGIN + f"/?theme=dark&return={int(footer)}"
        page.goto(url)
        page.evaluate("document.fonts.ready")
        history_size = page.evaluate("history.length")
        link = page.locator(".folio-evidence")
        tab_to(page, link)
        if footer:
            link = page.locator('.mw-end [data-chapter="projects"]')
            tab_to(page, link)
            expect(link).to_have_attribute("href", "https://mikhaeelwahba.vercel.app/?theme=dark#projects")
        visible(link, width, height)
        page.set_viewport_size({"width": height, "height": width})
        visible(link, height, width)
        page.add_style_tag(content="html {font-size:200% !important}")
        expect(page.locator("html")).to_have_css("font-size", "32px")
        visible(link, height, width)
        page.keyboard.press("Shift+Tab")
        previous = page.locator('.mw-end [data-chapter="research"]' if footer else ".folio-continue")
        visible(previous, height, width)
        # A deliberate trip to the top must survive another layout change.
        page.keyboard.press("Home")
        assert page.evaluate("""async () => {
            const limit = performance.now() + 3000;
            while (scrollY && performance.now() < limit) await new Promise(requestAnimationFrame);
            return !scrollY;
        }""")
        page.set_viewport_size({"width": height, "height": width + 10})
        page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        assert page.evaluate("scrollY") == 0
        expect(previous).to_be_focused()
        expect(page).to_have_url(url)
        assert page.evaluate("history.length") == history_size
    page.emulate_media(forced_colors="none")


def check_section_contrast(page):
    """The location marker must survive palette changes, zoom and Back."""
    def marker(container, section, high_contrast):
        active(page, section)
        link = container.locator(f'nav a[href="#{section}"]')
        expect(link).to_be_visible()
        expect(link).to_have_css("text-decoration-line", "underline")
        if high_contrast:
            thickness = link.evaluate("a => parseFloat(getComputedStyle(a).textDecorationThickness)")
            assert thickness >= 2, f"High-contrast marker is too thin: {thickness}"
        other = container.locator("nav a:not([aria-current])")
        expect(other).to_have_count(3)
        for item in other.all():
            expect(item).to_have_css("text-decoration-line", "none")

    for colors, contrast in (("none", "no-preference"), ("active", "no-preference"), ("none", "more")):
        page.emulate_media(forced_colors=colors, contrast=contrast)
        page.set_viewport_size({"width": 390, "height": 844})
        url = ORIGIN + f"/?theme=light&colors={colors}&contrast={contrast}"
        page.goto(url)
        assert page.evaluate("matchMedia('(forced-colors: active)').matches") == (colors == "active")
        assert page.evaluate("matchMedia('(prefers-contrast: more)').matches") == (contrast == "more")
        high = colors == "active" or contrast == "more"
        page.add_style_tag(content="html {font-size:200% !important}")
        expect(page.locator("html")).to_have_css("font-size", "32px")
        page.evaluate("document.fonts.ready")
        cover = page.locator(".folio-evidence")
        cover.press("Enter")
        expect(page.locator("#main")).to_be_focused()
        page.locator(".topbar .theme-switch").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.locator("#open").press("Enter")
        marker(page.locator(".mobile-index"), "evidence", high)
        page.go_back()
        expect(page).to_have_url(url)
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        expect(page.locator(".mobile-index")).to_be_hidden()
        expect(cover).to_be_focused()
        expect(cover).to_be_in_viewport(ratio=0.99)

        page.set_viewport_size({"width": 1280, "height": 720})
        rail = page.locator(".spine")
        marker(rail, "structures", high)
        # The brand used to sit above the viewport. Check the opposite end
        # too, so a layout fix cannot move the theme control off the bottom.
        for control in rail.locator("a, button").all():
            expect(control).to_be_in_viewport(ratio=0.99)
        page.go_forward()
        expect(page.locator("#main")).to_be_focused()
        marker(rail, "evidence", high)
    page.emulate_media(forced_colors="none", contrast="no-preference")


def run(folder, engine):
    assets = {"/folio/" + name: (mime, (folder / name).read_bytes()) for name, mime in ASSETS.items()}
    loaded, errors = set(), []

    def respond(route):
        req = route.request
        parsed = urlsplit(req.url)
        if req.method == "GET" and (parsed.scheme, parsed.netloc) == ("https", "viewer.invalid"):
            if parsed.path == "/" and req.resource_type == "document":
                return route.fulfill(content_type="text/html; charset=utf-8", body=SHELL)
            if parsed.path in assets:
                loaded.add(parsed.path)
                mime, data = assets[parsed.path]
                return route.fulfill(content_type=mime, body=data)
        errors.append(f"Unexpected request: {req.resource_type} {parsed.hostname}")
        route.abort()

    def refuse_socket(socket):
        errors.append("Unexpected socket")
        socket.close()

    with sync_playwright() as pw:
        binary = os.getenv("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
        browser = getattr(pw, engine).launch(headless=True, executable_path=binary if engine == "chromium" else None)
        try:
            context = browser.new_context(
                viewport={"width": 390, "height": 844}, reduced_motion="reduce",
                service_workers="block", accept_downloads=False,
            )
            context.route("**/*", respond)
            context.route_web_socket("**/*", refuse_socket)
            page = context.new_page()
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            checks = (
                check_menu, check_responsive_focus, check_interrupted_navigation,
                check_back, check_theme_traversal, check_fallback, check_icons, check_shortcuts,
                check_retry_focus, check_cover_spacing, check_basic_links, check_brand_spacing, check_reflow,
                check_short_screen, check_focused_resize, check_public_link_focus, check_section_contrast,
            ) if engine == "chromium" else (check_short_screen, check_focused_resize, check_public_link_focus)
            for check in checks:
                check(page)
                print(f"{check.__name__} passed")
            # Isolate native touch input from the keyboard and resize checks.
            touch = browser.new_context(
                has_touch=True, is_mobile=engine != "firefox", reduced_motion="reduce",
                service_workers="block", accept_downloads=False,
            )
            try:
                touch.route("**/*", respond)
                touch.route_web_socket("**/*", refuse_socket)
                guest = touch.new_page()
                guest.on("pageerror", lambda exc: errors.append(str(exc)))
                check_touch_dismissal(guest)
                print("check_touch_dismissal passed")
            finally:
                touch.close()
            required = set(assets) if engine == "chromium" else {"/folio/nav.js", "/folio/workspace.css"}
            if missing := required - loaded:
                errors.append(f"Missing requests for {sorted(missing)}")
            if errors:
                raise AssertionError(errors)
            print(f"Passed in {engine} {browser.version} using {len(loaded)} local assets")
        finally:
            browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("presentation", nargs="?", type=Path, default=Path(__file__).with_name("presentation"))
    cli.add_argument("--engine", choices=("chromium", "firefox", "webkit"), default="chromium",
                     help="Full Chrome suite or short-screen and touch regressions in Firefox/WebKit")
    args = cli.parse_args()
    run(args.presentation, args.engine)
