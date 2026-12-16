"""Separate guest profiles. Only allow the public documents and their static assets."""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from support import DNASE, PORTFOLIO

SIZES = {"chromium": (1366, 864), "firefox": (820, 1180), "webkit": (390, 844)}
SHARED = {"/theme.js", "/portfolio.css", "/fonts/hanken.woff2", "/fonts/newsreader.woff2"}
ASSETS = {
    DNASE: SHARED
    | {
        "/styles.css",
        "/safekeeping.css",
        "/guide.css",
        "/navigation.js",
        "/helix.webp",
        "/icon.svg",
        "/app.js",
        "/care.js",
        "/device-draft.js",
        "/worker-channel.js",
        "/worker.js",
        "/browser-io.js",
        "/core/fasta.js",
        "/core/workspace.js",
        "/examples/atlas.fasta",
        "/examples/atlas.expected.json",
        *(
            f"/core/vendor/{name}.js"
            for name in ("_md", "_u64", "crypto", "sha2", "sha256", "utils")
        ),
    },
    PORTFOLIO: SHARED
    | {
        "/portfolio.js",
        "/mark.png",
        "/mark.svg",
        "/study.png",
        *(
            f"/films/{name}.jpg"
            for name in (
                "affect-labeling-review",
                "bindsight",
                "dnase",
                "evidarium",
                "gulf-genomics-portfolio",
                "mikhaeelatefrizk",
            )
        ),
    },
}


def allowed_read(request):
    if request.method != "GET":
        return False
    url = urlsplit(request.url)
    if url.scheme == "blob":
        # WebKit reports some in-memory resources as blob requests.
        return any(url.path.startswith(origin + "/") for origin in ASSETS)
    origin = f"{url.scheme}://{url.netloc}"
    if origin not in ASSETS:
        return False
    if request.resource_type == "document":
        public = url.path == "/" or (origin == DNASE and url.path in ("/guide", "/guide.html"))
        return public and url.query in ("", "theme=dark", "theme=light")
    return not url.query and url.path in ASSETS[origin]


@pytest.fixture(scope="session", params=SIZES)
def browser(request):
    with sync_playwright() as engine:
        browser = getattr(engine, request.param).launch()
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture
def page(browser):
    engine = browser.browser_type.name
    width, height = SIZES[engine]
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=engine == "webkit",
        has_touch=engine != "chromium",
        locale="en-US",
        reduced_motion="reduce",
        service_workers="block",
        accept_downloads=False,
    )
    expect.set_options(timeout=12_000)
    context.set_default_timeout(12_000)
    context.set_default_navigation_timeout(40_000)
    errors = []

    def guard(route):
        req = route.request
        if (
            req.method == "GET"
            and req.resource_type == "script"
            and req.url.startswith(DNASE + "/cdn-cgi/challenge-platform/")
        ):
            # Keep optional hosting scripts out of this UI check.
            route.abort()
        elif allowed_read(req):
            route.continue_()
        else:
            errors.append(f"Unexpected {req.method} {req.resource_type} request")
            route.abort()

    def block_socket(socket):
        errors.append("Unexpected WebSocket")
        socket.close()

    context.route("**/*", guard)
    context.route_web_socket("**/*", block_socket)
    context.on("weberror", lambda event: errors.append(f"Page error: {event.error}"))
    try:
        yield context.new_page()
    finally:
        context.close()
        assert not errors, errors
