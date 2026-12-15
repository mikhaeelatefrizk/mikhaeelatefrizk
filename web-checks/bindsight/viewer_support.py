# SPDX-FileCopyrightText: 2026 Mikhaeel Atef Rizk Wahba
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Guest controls shared by the browser checks."""

import re

from playwright.sync_api import expect

SITE = "https://bindsight-research.mikhaeelatef.chatgpt.site"
PORTFOLIO = "https://mikhaeelwahba.vercel.app"


def check_layout(page):
    """Wait for web fonts and ensure the page fits the current viewport."""
    page.evaluate("document.fonts.ready")
    page.wait_for_function("document.documentElement.scrollWidth <= innerWidth + 1")


def open_viewer(page, suffix="/?theme=dark"):
    """Check a direct public visit, including the visible free-access notice."""
    response = page.goto(SITE + suffix, wait_until="domcontentloaded")
    assert response is not None
    assert response.ok
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.get_by_role("button", name=re.compile("Switch to .* theme"))).to_be_visible()
    if "#" not in suffix:
        cover = page.get_by_role("region", name="Bindsight", exact=True)
        expect(cover).to_be_visible()
        expect(cover).to_contain_text("Free access")
        expect(cover).to_contain_text("This site is read-only")
    check_layout(page)


def check_ready(page):
    """Wait for the live collection to render without reading research data."""
    expect(page.locator("#binder-list button[aria-pressed=true]")).to_have_count(1)
    expect(page.locator("#load-error")).to_be_hidden()


def sections(page):
    """Open the accessible section index on compact displays."""
    if page.viewport_size["width"] < 1024:
        control = page.get_by_role("button", name="Open section index")
        control.click()
        expect(page.get_by_role("dialog", name="Section index")).to_be_visible()
    rail = page.get_by_role("navigation", name="Project sections")
    expect(rail.get_by_role("link")).to_have_count(4)
    return rail


def assert_theme(page, theme):
    """Check the current theme including its accessible next action."""
    other = "light" if theme == "dark" else "dark"
    expect(page.locator("html")).to_have_attribute("data-theme", theme)
    switch = page.get_by_role("button", name=f"{theme.title()} theme. Switch to {other} theme")
    expect(switch).to_be_visible()
    return switch
