# SPDX-FileCopyrightText: 2026 Mikhaeel Atef Rizk Wahba
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Public Bindsight checks. Never sign in, upload files or start a job."""

import re

from playwright.sync_api import expect
from viewer_support import (
    PORTFOLIO,
    SITE,
    assert_theme,
    check_focus_visible,
    check_layout,
    check_ready,
    open_viewer,
    sections,
    tab_to,
    use_shortcut,
)


def test_portfolio_round_trip(page):
    """Follow the single project card, change the theme and return to Projects."""
    page.goto(PORTFOLIO + "/?theme=light#projects", wait_until="domcontentloaded")
    cards = page.locator("#projects .pj-card").filter(has_text="Bindsight")
    expect(cards).to_have_count(1)
    entry = cards.get_by_role("link", name="Explore results in Bindsight")
    expect(entry).to_have_attribute("href", SITE + "/?theme=light")
    entry.click()
    expect(page).to_have_url(SITE + "/?theme=light")
    expect(page.get_by_role("link", name="Explore results")).to_be_visible()
    check_ready(page)
    switch = assert_theme(page, "light")
    before = page.locator("body").evaluate("el => getComputedStyle(el).backgroundColor")
    switch.click()
    expect(page).to_have_url(SITE + "/?theme=dark")
    assert_theme(page, "dark")
    page.wait_for_function(
        "before => getComputedStyle(document.body).backgroundColor !== before", arg=before
    )
    footer = page.get_by_role("navigation", name="Portfolio sections")
    expect(footer.get_by_role("link", name="Projects")).to_have_attribute(
        "href", PORTFOLIO + "/?theme=dark#projects"
    )
    sections(page)
    back = page.locator("#mw-navigation").get_by_role("link", name="All projects")
    expect(back).to_have_attribute("href", PORTFOLIO + "/?theme=dark#projects")
    back.click()
    # The portfolio removes the theme parameter after applying it.
    expect(page).to_have_url(PORTFOLIO + "/#projects")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    expect(entry).to_have_attribute("href", SITE + "/?theme=dark")
    expect(
        page.locator("#projects").get_by_role("heading", name="Projects", exact=True)
    ).to_be_in_viewport()
    check_layout(page)


def test_read_only_sections_and_history(page):
    """Every public section has a title, a unique active route and no upload or sign-in form."""
    open_viewer(page)
    check_ready(page)
    page.get_by_role("link", name="Explore results", exact=True).press("Enter")
    expect(page).to_have_url(SITE + "/?theme=dark#structures")
    expect(page.locator(".mw-plate")).to_be_hidden()
    for fragment, label in [
        ("evidence", "The evidence"),
        ("methods", "Methods & sources"),
        ("run", "Run locally"),
        ("structures", "Structure explorer"),
    ]:
        nav = sections(page)
        active = nav.locator('[aria-current="location"]')
        expect(active).to_have_count(1)
        expect(active).to_have_attribute("href", "#" + page.url.split("#")[1])
        link = nav.get_by_role("link", name=re.compile(re.escape(label)))
        expect(link).to_have_attribute("href", "#" + fragment)
        link.click()
        expect(page).to_have_url(SITE + "/?theme=dark#" + fragment)
        expect(page).to_have_title(label + " · bindsight")
        expect(page.get_by_role("dialog")).to_have_count(0)
        expect(page.locator("main")).to_be_focused()
        expect(page.locator("main .page:visible")).to_have_count(1)
        expect(page.locator(f"#page-{fragment} h1")).to_be_visible()
        expect(page.locator('form, input[type="file"], input[type="password"]')).to_have_count(0)
        expect(
            page.locator('a[href*="checkout"], a[href*="buy.stripe.com"], iframe[src*="checkout"]')
        ).to_have_count(0)
        assert_theme(page, "dark")
        check_layout(page)
    page.go_back()
    expect(page.locator("#page-run h1")).to_be_visible()
    page.go_forward()
    expect(page.locator("#page-structures h1")).to_be_visible()


def test_cover_history_restores_keyboard_focus(page):
    """Back and Forward restore the launching action, even with a compact menu open."""
    open_viewer(page)
    check_ready(page)
    cover = page.get_by_role("link", name="Read the evidence", exact=True)
    tab_to(page, cover, limit=14)
    check_focus_visible(cover)
    page.keyboard.press("Enter")
    for repeat in (False, True):
        if repeat:
            page.go_forward()
        expect(page).to_have_url(SITE + "/?theme=dark#evidence")
        expect(page.locator("#page-evidence h1")).to_be_visible()
        expect(page.locator("#main")).to_be_focused()
        compact = page.viewport_size["width"] < 1024
        if repeat and compact:
            opener = page.get_by_role("button", name="Open section index")
            opener.press("Enter")
            expect(page.get_by_role("dialog", name="Section index")).to_be_visible()
        page.go_back()
        expect(page).to_have_url(SITE + "/?theme=dark")
        expect(page.get_by_role("dialog")).to_be_hidden()
        if repeat and compact:
            expect(opener).to_have_attribute("aria-expanded", "false")
        check_focus_visible(cover)
        assert_theme(page, "dark")


def test_skip_collection_with_keyboard(page):
    """Skip the navigation and long collection without activating viewer controls."""
    open_viewer(page, "/?theme=light#structures")
    check_ready(page)
    use_shortcut(page, page.get_by_role("link", name="Skip to workspace"), page.locator("#main"))
    shortcut = page.get_by_role("button", name="Skip collection and go to viewer controls")
    first = page.locator(".molecule-controls button:enabled").first
    use_shortcut(page, shortcut, first, limit=3)
    check_focus_visible(first)


def test_keyboard_and_rotation(page):
    """Keyboard focus stays in the compact menu and returns to its opener."""
    page.set_viewport_size({"width": 390, "height": 844})
    open_viewer(page, "/?theme=light#methods")
    expect(page.locator(".mw-plate")).to_be_hidden()
    use_shortcut(page, page.get_by_role("link", name="Skip to workspace"), page.locator("#main"))
    expect(page.locator("#page-methods h1")).to_be_visible()
    opener = page.get_by_role("button", name="Open section index")
    for control in (opener, assert_theme(page, "light")):
        box = control.bounding_box()
        # Firefox reports a CSS size of 44 as 43.99999857 at some pixel ratios.
        assert box is not None
        assert round(min(box["width"], box["height"]), 3) >= 44
    opener.press("Enter")
    menu = page.get_by_role("dialog", name="Section index")
    expect(menu).to_be_visible()
    expect(opener).to_have_attribute("aria-expanded", "true")
    expect(menu.get_by_role("button", name="Close")).to_be_focused()
    first = menu.get_by_role("link", name="Mikhaeel Wahba")
    last = menu.get_by_role("link", name=re.compile("Account & feedback"))
    expect(last).to_have_attribute("target", "_blank")
    expect(last).to_have_attribute("rel", re.compile(r"\bnoopener\b"))
    expect(last).to_have_attribute(
        "href",
        "https://evidarium.mikhaeelatef.chatgpt.site/account?lang=en&theme=light&from=bindsight",
    )
    page.keyboard.press("Shift+Tab")
    expect(first).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(last).to_be_focused()
    page.keyboard.press("Tab")
    expect(first).to_be_focused()
    page.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    expect(opener).to_be_focused()
    expect(opener).to_have_attribute("aria-expanded", "false")
    if page.context.browser.browser_type.name == "chromium":
        opener.click()
    else:
        opener.tap()
    expect(menu).to_be_visible()
    page.set_viewport_size({"width": 844, "height": 390})
    expect(menu).to_be_visible()
    return_link = menu.get_by_role("link", name="All projects")
    return_link.scroll_into_view_if_needed()
    expect(return_link).to_be_in_viewport()
    page.set_viewport_size({"width": 1180, "height": 820})
    expect(menu).to_be_hidden()
    expect(page.get_by_role("navigation", name="Project sections")).to_be_visible()
    expect(page.locator("#page-methods h1")).to_be_visible()
    check_layout(page)


def test_theme_preference_and_storage_denied(page):
    """A theme persists across a fresh visit and remains usable without storage."""
    open_viewer(page)
    assert_theme(page, "dark").click()
    assert_theme(page, "light")
    open_viewer(page, "/")
    assert_theme(page, "light").click()
    assert_theme(page, "dark")
    open_viewer(page, "/")
    assert_theme(page, "dark")
    page.add_init_script("""
        Object.defineProperty(window, "localStorage", {
            get() { throw new DOMException("Unavailable", "SecurityError"); }
        });
    """)
    open_viewer(page, "/?theme=light")
    assert_theme(page, "light").click()
    assert_theme(page, "dark")
    check_ready(page)


def test_unavailable_data_and_retry(page):
    """One local 503 must show an honest error, then retry against the live public service."""
    evidence_url = SITE + "/evidence.json"
    page.route(
        evidence_url,
        lambda route: route.fulfill(status=503, content_type="application/json", body="{}"),
        times=1,
    )
    with page.expect_response(evidence_url) as outage:
        open_viewer(page)
    assert outage.value.status == 503

    # Both the cover click and its hashchange schedule main focus on the
    # next frame. The first focus event alone can precede the second callback.
    # Observe the navigation without moving focus from the test.
    settled = page.evaluate_handle("""() => {
        const state = {ready: false};
        addEventListener('hashchange', () => {
            requestAnimationFrame(() => { state.ready = true; });
        }, {once: true});
        return state;
    }""")
    page.get_by_role("link", name="Explore results", exact=True).click()
    page.wait_for_function("state => state.ready", arg=settled)
    settled.dispose()
    alert = page.get_by_role("alert")
    expect(alert).to_be_visible()
    expect(alert).to_contain_text("No substitute results are shown")
    expect(page.locator("#binder-list button")).to_have_count(0)
    expect(page.locator("#main")).to_be_focused()
    retry = alert.get_by_role("button", name="Retry evidence")
    expect(retry).to_be_enabled()
    page.keyboard.press("Tab")
    check_focus_visible(retry)
    # Keep the 12 s keyboard deadline separate from the guarded live fetch,
    # which can take up to 30 s. Failure to send a request is a distinct error.
    with page.expect_response(evidence_url, timeout=40_000) as recovered:
        with page.expect_request(evidence_url) as retry_request:
            page.keyboard.press("Enter")
    assert retry_request.value.method == "GET"
    assert recovered.value.request == retry_request.value
    assert recovered.value.status == 200
    assert "application/json" in recovered.value.headers["content-type"]
    check_ready(page)
    expect(alert).to_be_hidden()
    expect(page.locator("#binder-list button[aria-pressed=true]")).to_be_visible()
    check_layout(page)
