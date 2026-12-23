"""Public UI interactions shared by the landing, guide and local draft tests."""

import re

from playwright.sync_api import expect

DNASE = "https://dnase.vercel.app"
PORTFOLIO = "https://mikhaeelwahba.vercel.app"
FILMS = {
    f"{PORTFOLIO}/films/{name}.mp4"
    for name in (
        "affect-labeling-review",
        "bindsight",
        "dnase",
        "evidarium",
        "gulf-genomics-portfolio",
        "mikhaeelatefrizk",
    )
}


def check_films_idle(page):
    # Check both the HTML media state and the browser's resource timings.
    assert page.locator("video").evaluate_all("""(videos, urls) => {
        const expected = new Set(urls);
        return videos.every(video =>
            expected.delete(video.src) && video.preload === 'none' && video.paused &&
            video.readyState === HTMLMediaElement.HAVE_NOTHING &&
            performance.getEntriesByName(video.src, 'resource').every(entry =>
                !entry.transferSize && !entry.encodedBodySize && !entry.decodedBodySize)
        ) && expected.size === 0;
    }""", sorted(FILMS)), "Expected six unplayed films with no data transferred"


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def link(scope, name):
    return scope.get_by_role("link", name=name, exact=True)


def check_layout(page):
    page.evaluate("document.fonts.ready")
    page.wait_for_function("document.documentElement.scrollWidth <= innerWidth + 1")


def check_theme(page, theme):
    expect(page.locator("html")).to_have_attribute("data-theme", theme)
    other = "light" if theme == "dark" else "dark"
    toggle = button(page, f"{theme.title()} theme. Switch to {other} theme")
    expect(toggle).to_have_count(1)
    expect(toggle).to_be_visible()
    projects = page.get_by_role("navigation", name="Portfolio sections")
    expect(link(projects, "Projects")).to_have_attribute(
        "href", f"{PORTFOLIO}/?theme={theme}#projects"
    )


def check_outage(page):
    expect(page.locator("#status")).to_have_attribute("data-started", "true")
    expect(page.locator("#status")).to_contain_text(
        "Could not open input: Example assets are unavailable."
    )
    expect(button(page, "Import file")).to_be_enabled()


def visit(page, path="/", theme="dark", *, isolated_draft=False):
    response = page.goto(f"{DNASE}{path}?theme={theme}", wait_until="domcontentloaded")
    assert response and response.ok, f"{path} returned {response and response.status}"
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("html")).to_have_class(re.compile(r"\bready\b"))
    if path == "/":
        expect(page.get_by_role("heading", level=1)).to_have_text("DNAse")
        if not isolated_draft:
            check_outage(page)
    else:
        expect(page.get_by_role("heading", level=1)).to_have_accessible_name(
            "Read a sequence. Keep the evidence."
        )
    check_theme(page, theme)
    check_layout(page)


def navigation(page):
    opener = button(page, "Open section index")
    if opener.is_visible():
        opener.click()
        menu = page.get_by_role("dialog")
        expect(menu).to_be_visible()
        return menu
    return page.get_by_role("complementary", name="DNAse navigation")
