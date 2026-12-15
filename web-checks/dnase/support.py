"""Public UI interactions shared by the landing, guide and local draft tests."""

import re

from playwright.sync_api import expect

DNASE = "https://dnase.mikhaeelatef.chatgpt.site"
PORTFOLIO = "https://mikhaeelwahba.vercel.app"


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
    expect(button(page, f"{theme.title()} theme. Switch to {other} theme")).to_be_visible()
    projects = page.get_by_role("navigation", name="Portfolio sections")
    expect(link(projects, "Projects")).to_have_attribute(
        "href", f"{PORTFOLIO}/?theme={theme}#projects"
    )


def visit(page, path="/", theme="dark"):
    response = page.goto(f"{DNASE}{path}?theme={theme}", wait_until="domcontentloaded")
    assert response and response.ok, f"{path} returned {response and response.status}"
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("html")).to_have_class(re.compile(r"\bready\b"))
    if path == "/":
        expect(page.get_by_role("heading", level=1)).to_have_text("DNAse")
        # Let the page finish its own startup before typing or changing focus.
        expect(page.locator("#status")).to_have_text("Illustrative dataset loaded.")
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
