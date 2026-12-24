"""Follow real links and exercise the accessible controls on both DNAse pages."""

import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from support import (
    DNASE,
    PORTFOLIO,
    button,
    check_films_idle,
    check_layout,
    check_outage,
    check_theme,
    link,
    navigation,
    visit,
)


def test_example_outage_guest_entry_and_disclosures(page):
    visit(page)
    expect(page.get_by_role("region", name="DNAse")).to_contain_text("free and requires no sign-in")
    link(page, "Open workbench").click()
    expect(page).to_have_url(f"{DNASE}/?theme=dark#workbench")
    expect(page.get_by_role("heading", name="Sequence workbench")).to_be_in_viewport()
    notice = page.locator("#session-note")
    expect(notice).to_be_visible()
    expect(notice).to_contain_text("Temporary session")
    expect(notice).to_contain_text("All downloads are unencrypted")
    file_button = button(page, "Import file")
    expect(file_button).to_be_enabled()
    expect(file_button).to_have_accessible_description(re.compile("Temporary session.*unencrypted"))
    expect(page.get_by_role("complementary", name="Before you import")).to_be_visible()
    check_layout(page)

    # Verify the optional handoff without visiting the account service.
    account = link(navigation(page), "Account & feedback on Evidarium (optional, opens in a new tab)")
    address = urlsplit(account.get_attribute("href"))
    assert (address.scheme, address.netloc, address.path) == (
        "https",
        "evidarium.mikhaeelatef.chatgpt.site",
        "/account",
    )
    assert parse_qs(address.query, keep_blank_values=True) == {
        "lang": ["en"],
        "theme": ["dark"],
        "from": ["dnase"],
    }
    expect(account).to_have_attribute("target", "_blank")
    assert {"noopener", "noreferrer"} <= set(account.get_attribute("rel").split())


@pytest.mark.parametrize("theme,changed", [("light", "dark"), ("dark", "light")])
def test_example_outage_portfolio_round_trip(page, theme, changed):
    response = page.goto(f"{PORTFOLIO}/?theme={theme}#projects", wait_until="domcontentloaded")
    assert response and response.ok
    # Wait for the portfolio's initial anchor scroll and web fonts before tapping.
    expect(page.locator("html")).not_to_have_class(re.compile(r"\barriving\b"))
    page.evaluate("() => document.fonts.ready.then(() => true)")
    check_films_idle(page)
    projects = page.locator("#projects")
    open_tool = link(projects.locator(".pj-destinations"), "Open workbench in DNAse")
    expect(open_tool).to_have_attribute("href", f"{DNASE}/?theme={theme}")
    open_tool.click()
    expect(page).to_have_url(f"{DNASE}/?theme={theme}")
    check_outage(page)
    check_theme(page, theme)
    original = page.locator("body").evaluate("body => getComputedStyle(body).backgroundColor")
    button(page, f"{theme.title()} theme. Switch to {changed} theme").click()
    check_theme(page, changed)
    page.wait_for_function(
        "before => getComputedStyle(document.body).backgroundColor !== before", arg=original
    )
    expect(page).to_have_url(f"{DNASE}/?theme={changed}")
    back = link(navigation(page), "All projects")
    expect(back).to_have_attribute("href", f"{PORTFOLIO}/?theme={changed}#projects")
    back.click()
    # The portfolio applies the incoming theme, then replaces the temporary URL.
    expect(page).to_have_url(f"{PORTFOLIO}/#projects")
    expect(page.locator("html")).to_have_attribute("data-theme", changed)
    assert page.evaluate("() => localStorage.getItem('mr-theme')") == changed
    expect(projects.get_by_role("heading", name="Projects", exact=True)).to_be_in_viewport()
    check_layout(page)
    check_films_idle(page)


@pytest.mark.parametrize(
    "path,target",
    [pytest.param("/", "workbench", id="example-outage"), pytest.param("/guide.html", "guide", id="guide")],
)
def test_keyboard_skip_link(page, browser, path, target):
    visit(page, path)
    skip = link(page, f"Skip to {target}")
    expect(skip).to_have_attribute("href", f"#{target}")
    if browser.browser_type.name == "webkit":
        # This WebKit build skips links on Tab, even with an external keyboard.
        # Verify source order and focusability, then activate the link with Enter.
        assert skip.evaluate(
            """link => link.tabIndex === 0 &&
            link === document.querySelector('a[href],button,input,select,textarea,[tabindex]')"""
        )
        skip.focus()
    else:
        page.keyboard.press("Tab")
    expect(skip).to_be_focused()
    expect(skip).to_be_in_viewport()
    page.keyboard.press("Enter")
    expect(page.locator(f"#{target}")).to_be_focused()
    canonical = path.removesuffix(".html")
    expect(page).to_have_url(f"{DNASE}{canonical}?theme=dark#{target}")


def test_example_outage_guide_popup_and_return(page):
    visit(page, theme="light")
    guide = link(
        page.get_by_role("navigation", name="Project links"), "Guide (opens in a new tab)"
    )
    expect(guide).to_have_attribute("target", "_blank")
    assert {"noopener", "noreferrer"} <= set(guide.get_attribute("rel").split())
    expect(guide).to_have_attribute("href", f"{DNASE}/guide.html?theme=light")
    with page.expect_popup() as opened:
        guide.click()
    tab = opened.value
    expect(tab).to_have_url(f"{DNASE}/guide?theme=light")
    # The URL can commit before responsive styles hide the other navigation.
    # Wait for the same ready signal the main tab uses before checking controls.
    tab.wait_for_load_state("domcontentloaded")
    expect(tab.locator("html")).to_have_class(re.compile(r"\bready\b"))
    check_theme(tab, "light")
    expect(tab.get_by_role("heading", level=1)).to_be_visible()
    assert tab.evaluate("window.opener === null")
    check_layout(tab)
    button(tab, "Light theme. Switch to dark theme").click()
    check_theme(tab, "dark")
    check_theme(page, "dark")
    index = navigation(tab)
    privacy = index.get_by_role("link", name=re.compile("Privacy"))
    privacy.click()
    expect(tab).to_have_url(f"{DNASE}/guide?theme=dark#privacy")
    panel = tab.locator("#privacy")
    expect(panel).to_be_in_viewport()
    expect(panel).to_contain_text("no sign-in")
    expect(panel).to_contain_text("unencrypted")
    expect(panel).to_contain_text("Other users of the same browser profile can access")
    tab.get_by_role("link", name=re.compile("^Open workbench")).click()
    expect(tab).to_have_url(f"{DNASE}/?theme=dark#workbench")
    check_outage(tab)
    expect(tab.get_by_role("heading", name="Sequence workbench")).to_be_in_viewport()
    check_theme(tab, "dark")
    tab.close()
    expect(page).to_have_url(f"{DNASE}/?theme=dark")


def test_mobile_dialog_focus_and_rotation(page):
    page.set_viewport_size({"width": 390, "height": 844})
    visit(page, "/guide.html")
    opener = button(page, "Open section index")
    close = button(page, "Close section index")
    menu = page.get_by_role("dialog", name="Contents Guide", exact=True)
    for control in [opener, button(page, "Dark theme. Switch to light theme")]:
        box = control.bounding_box()
        # Firefox can report 43.9999986 CSS pixels for a 44px control.
        assert box and round(min(box["width"], box["height"]), 2) >= 44
    opener.press("Enter")
    expect(menu).to_be_visible()
    expect(opener).to_have_attribute("aria-expanded", "true")
    expect(close).to_be_focused()
    page.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    expect(opener).to_be_focused()
    expect(opener).to_have_attribute("aria-expanded", "false")
    opener.click()
    page.set_viewport_size({"width": 844, "height": 390})
    expect(menu).to_be_visible()
    page.wait_for_function("innerWidth > innerHeight")
    check_layout(page)
    target = menu.get_by_role("link", name=re.compile("Privacy"))
    target.scroll_into_view_if_needed()
    expect(target).to_be_in_viewport()
    target.click()
    expect(menu).to_be_hidden()
    expect(page.locator("#privacy")).to_be_focused()
    expect(page.locator("#privacy")).to_be_in_viewport()
    page.set_viewport_size({"width": 390, "height": 844})
    check_layout(page)
    opener.press("Enter")
    close.click()
    expect(opener).to_be_focused()


def test_example_outage_explicit_theme_without_storage(page):
    page.add_init_script("""
      Object.defineProperty(window, "localStorage", {
        get() { throw new DOMException("Unavailable", "SecurityError") }
      });
    """)
    visit(page, "/guide.html")
    button(page, "Dark theme. Switch to light theme").click()
    check_theme(page, "light")
    response = page.reload(wait_until="domcontentloaded")
    assert response and response.ok
    check_theme(page, "light")
    # Navigating immediately after reload can cancel the guide's font requests.
    # Require both real faces to load. The request failure guard stays active.
    loaded = page.evaluate("""async () => {
      const families = ['Newsreader', 'Hanken Grotesk'];
      const faces = await Promise.all(families.map(f => document.fonts.load('16px "' + f + '"')));
      await document.fonts.ready;
      return faces.map(group => group.length > 0 && group.every(font => font.status === 'loaded'));
    }""")
    assert loaded == [True, True]
    page.get_by_role("link", name=re.compile("^Open workbench")).click()
    expect(page).to_have_url(f"{DNASE}/?theme=light#workbench")
    check_outage(page)
    check_theme(page, "light")
