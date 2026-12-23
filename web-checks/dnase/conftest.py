"""Separate guest profiles. Only allow the public documents and their static assets."""

import re
from collections import Counter
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Error, expect, sync_playwright

from support import DNASE, FILMS, PORTFOLIO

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
        "/core/fasta.js",
        "/core/workspace.js",
        "/core/seqtools.js",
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
        *(urlsplit(url).path.removesuffix(".mp4") + ".jpg" for url in FILMS),
    },
}


# These two automatic requests stop at the browser. Neither URL is allowlisted.
EXAMPLES = {DNASE + "/examples/atlas.fasta", DNASE + "/examples/atlas.expected.json"}
PORTFOLIO_BLOB = re.compile(
    re.escape(f"blob:{PORTFOLIO}/")
    + r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
)


def portfolio_image(response, engine):
    # In-memory responses can reach the response event without a routed
    # network request. Check both the resource type and image content type.
    req = response.request
    return (
        engine == "webkit"
        and req.method == "GET"
        and req.resource_type == "image"
        and req.redirected_from is None
        and PORTFOLIO_BLOB.fullmatch(req.url) is not None
        and response.status == 200
        and response.headers.get("content-type", "").split(";")[0].strip().lower()
        in {"image/png", "image/svg+xml"}
    )


def resource_label(address):
    """Report only fixed public paths or a bounded category, never a query or client input."""
    url = urlsplit(address)
    origin = f"{url.scheme}://{url.netloc}"
    if origin not in ASSETS:
        return "local blob" if url.scheme == "blob" else "external"
    if url.path in ASSETS[origin] or origin + url.path in FILMS | EXAMPLES or url.path in {
        "/", "/guide", "/guide.html"
    }:
        return url.netloc + url.path
    suffix = url.path.rsplit(".", 1)[-1].lower() if "." in url.path else ""
    known = {"html", "js", "css", "woff2", "jpg", "png", "svg", "webp", "mp4", "webm", "ico", "json"}
    return url.netloc + (f"/*.{suffix}" if suffix in known else "/*")


def allowed_read(request):
    if request.method != "GET":
        return False
    url = urlsplit(request.url)
    # WebKit paints the portfolio's inline images through local blob URLs.
    if url.scheme == "blob":
        return request.resource_type == "image" and PORTFOLIO_BLOB.fullmatch(request.url) is not None
    origin = f"{url.scheme}://{url.netloc}"
    if origin not in ASSETS:
        return False
    if request.resource_type == "document":
        public = url.path == "/" or (origin == DNASE and url.path in ("/guide", "/guide.html"))
        return public and url.query in ("", "theme=dark", "theme=light")
    if url.query or url.path not in ASSETS[origin]:
        return False
    # Chromium can classify declared video posters as "other".
    if request.resource_type == "other":
        return origin == PORTFOLIO and url.path.startswith("/films/") and url.path.endswith(".jpg")
    extensions = {
        "image": (".svg", ".webp", ".jpg", ".png"),
        "stylesheet": (".css",),
        "font": (".woff2",),
        "script": (".js",),
    }
    return url.path.endswith(extensions.get(request.resource_type, ()))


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
    expected = Counter()
    intercepted = Counter()
    local_failures = set()

    def guard(route):
        req = route.request
        if req.method == "GET" and req.url in EXAMPLES:
            intercepted[req.frame.page, req.url] += 1
            local_failures.add(req)
            route.fulfill(status=503, body="", content_type="text/plain")
        elif allowed_read(req):
            if req.resource_type == "document" and req.url.startswith(PORTFOLIO + "/"):
                # Native WebKit media loads can bypass request routing even
                # with preload=none. Add a separate restrictive media policy
                # to the live document, preserving its markup and own CSP.
                try:
                    response = route.fetch(max_redirects=0)
                    if response.status != 200:
                        errors.append(f"HTTP {response.status} on portfolio document")
                        route.abort()
                        return
                    headers = response.headers
                    csp = headers.get("content-security-policy", "")
                    headers["content-security-policy"] = (csp + ", " if csp else "") + "media-src 'none'"
                    route.fulfill(response=response, headers=headers)
                except Error:
                    errors.append("Portfolio document transport failed")
                    route.abort()
                return
            # A page-level host replacement bypasses this branch. Each live
            # entry must attempt both requests exactly once in its own tab.
            if req.url == DNASE + "/app.js":
                for url in EXAMPLES:
                    expected[req.frame.page, url] += 1
            route.continue_()
        else:
            errors.append(f"Unexpected {req.method} {req.resource_type} request ({resource_label(req.url)})")
            route.abort()

    def block_socket(socket):
        errors.append("Unexpected WebSocket")
        socket.close()

    def check_response(response):
        req = response.request
        if req in local_failures and response.status == 503:
            local_failures.remove(req)
            return
        url = urlsplit(req.url)
        if url.scheme == "blob":
            allowed = portfolio_image(response, engine)
        else:
            allowed = allowed_read(req)
        if not allowed or response.status == 0:
            source = "redirected" if req.redirected_from else "direct"
            errors.append(
                f"Unexpected {source} {req.method} {req.resource_type} response "
                f"({resource_label(req.url)}, {response.status}, headers={len(response.headers)})"
            )
        elif response.status >= 400:
            errors.append(f"HTTP {response.status} on {resource_label(req.url)}")

    def check_failure(req):
        # A connection failure can have no HTTP response or page exception.
        if req.resource_type in {"document", "script", "stylesheet", "font"} and allowed_read(req):
            errors.append(f"Failed {req.resource_type} request ({resource_label(req.url)})")

    context.route("**/*", guard)
    context.on("response", check_response)
    context.on("requestfailed", check_failure)
    context.route_web_socket("**/*", block_socket)
    context.on("weberror", lambda event: errors.append(f"Page error: {event.error}"))
    try:
        yield context.new_page()
    finally:
        context.remove_listener("requestfailed", check_failure)
        for tab in context.pages:
            tab.close()
        context.unroute_all(behavior="wait")
        context.close()
        if intercepted != expected:
            errors.append(
                f"Example interception mismatch across tabs "
                f"(expected {expected.total()}, intercepted {intercepted.total()})"
            )
        if local_failures:
            errors.append(f"Unconfirmed local 503 responses ({len(local_failures)})")
        if errors:
            pytest.fail(f"{len(errors)} browser errors: {Counter(errors).most_common(8)}")
