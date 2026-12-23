# SPDX-FileCopyrightText: 2026 Mikhaeel Atef Rizk Wahba
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Disposable profiles for the hosted viewer and its portfolio return link."""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Error, expect, sync_playwright
from viewer_support import PORTFOLIO, SITE

VIEWPORTS = {"chromium": (1366, 864), "firefox": (820, 1180), "webkit": (390, 844)}

# Chromium sometimes labels the six video posters in portfolio/index.html as "other".
POSTER = (
    r"/films/(?:affect-labeling-review|bindsight|dnase|evidarium|"
    r"gulf-genomics-portfolio|mikhaeelatefrizk)\.jpg"
)

# Only the files the public pages load themselves. No jobs, accounts or package downloads.
FILES = {
    SITE: {
        "script": r"/(?:folio/nav|assets/(?:workbench(?:-pages)?|vendor/3Dmol-min))\.js",
        "stylesheet": r"/(?:assets/workbench|folio/(?:frame|workspace|navigation))\.css",
        "font": r"/(?:assets|folio)/fonts/[\w.-]+\.woff2",
        "image": r"/folio/study\.png",
        "fetch": r"/(?:(?:downloads/companion|release|evidence)\.json|structures/[\w.-]+\.cif)",
    },
    PORTFOLIO: {
        "script": r"/(?:theme|portfolio)\.js",
        "stylesheet": r"/portfolio\.css",
        "font": r"/fonts/[\w.-]+\.woff2",
        "image": rf"/(?:study\.png|mark\.(?:png|svg))|{POSTER}",
        "other": POSTER,
    },
}


def allowed_read(req):
    """Allow guest documents and static files, with no extra query parameters."""
    if req.method != "GET":
        return False
    url = urlsplit(req.url)
    origin = f"{url.scheme}://{url.netloc}"
    if url.scheme == "data":
        return req.resource_type == "image" and req.url.startswith("data:image/")
    if url.scheme == "blob":
        return req.resource_type == "image" and req.url.startswith(f"blob:{PORTFOLIO}/")
    if origin not in FILES:
        return False
    if req.resource_type == "document":
        return url.path == "/" and url.query in {"", "theme=light", "theme=dark"}
    pattern = FILES[origin].get(req.resource_type)
    return bool(pattern and not url.query and re.fullmatch(pattern, url.path))


@pytest.fixture(scope="session", params=VIEWPORTS)
def browser(request):
    """Use the browser binaries installed for the pinned Playwright version."""
    with sync_playwright() as engine:
        instance = getattr(engine, request.param).launch()
        try:
            yield instance
        finally:
            instance.close()


@pytest.fixture
def page(browser):
    """Fail a case on an unexpected request, page exception or missing public resource."""
    failures = []
    name = browser.browser_type.name
    width, height = VIEWPORTS[name]
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        locale="en-US",
        reduced_motion="reduce",
        is_mobile=name == "webkit",
        has_touch=name != "chromium",
        service_workers="block",
        accept_downloads=False,
    )
    ctx.set_default_timeout(12_000)
    ctx.set_default_navigation_timeout(40_000)
    expect.set_options(timeout=12_000)

    def guard(route):
        req = route.request
        if (
            req.method == "GET"
            and req.resource_type == "script"
            and req.url.startswith(SITE + "/cdn-cgi/challenge-platform/")
        ):
            # Exclude hosting infrastructure from the UI contract.
            route.abort()
        elif not allowed_read(req):
            failures.append(f"Unexpected {req.method} {req.resource_type} request")
            route.abort()
        elif req.url.startswith(("data:", "blob:")):
            route.continue_()
        else:
            # Check status before a redirect can leave the allowlist.
            try:
                response = route.fetch(max_redirects=0)
            except Error:
                # Transport exceptions can include request headers in the traceback.
                failures.append(f"Transport error on {urlsplit(req.url).path}")
                route.abort()
                return
            if not response.ok:
                failures.append(f"HTTP {response.status} {urlsplit(req.url).path}")
                route.abort()
            else:
                route.fulfill(response=response)

    def reject_socket(socket):
        failures.append("Unexpected WebSocket")
        socket.close()

    ctx.route("**/*", guard)
    ctx.route_web_socket("**/*", reject_socket)
    ctx.on("weberror", lambda err: failures.append(f"Page error: {err.error}"))
    try:
        yield ctx.new_page()
    finally:
        # Stop navigation before draining any remaining public asset requests.
        for tab in ctx.pages:
            tab.close()
        ctx.unroute_all(behavior="wait")
        ctx.close()
        assert not failures, failures
