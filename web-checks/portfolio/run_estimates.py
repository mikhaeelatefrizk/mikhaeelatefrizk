"""Run the explorer and review notebook in each browser with production headers and no external reads."""
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from build_estimates import check_snapshot
from estimates_check import check_estimates
from review_check import check_review

ROOT = Path(__file__).resolve().parents[2] / "portfolio"
ORIGIN = "https://portfolio.invalid/"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
         ".svg": "image/svg+xml", ".woff2": "font/woff2"}


def check(engine):
    check_snapshot()
    headers = {h["key"]: h["value"] for entry in json.loads((ROOT / "vercel.json").read_text())["headers"]
               if entry["source"] == "/(.*)" for h in entry["headers"]}
    allowed = {"estimates.html", "estimates.js", "estimates.css", "estimates-data.js", "portfolio.css",
               "theme.js", "mark.svg", "fonts/newsreader.woff2", "fonts/hanken.woff2",
               "review.html", "review.js", "review-compare.js", "review.css"}
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        try:
            for width, height in [(390, 844), (1440, 900)]:
                errors = []

                def serve(route):
                    req = route.request
                    name = urlsplit(req.url).path.removeprefix("/")
                    if (req.method != "GET" or not req.url.startswith(ORIGIN) or name not in allowed or
                            req.post_data_buffer or urlsplit(req.url).query not in {"", "theme=dark", "theme=light"}):
                        errors.append("Unexpected request")
                        return route.abort()
                    asset = ROOT / name
                    route.fulfill(status=200, body=asset.read_bytes(), headers=headers,
                                  content_type=TYPES[asset.suffix])

                ctx = browser.new_context(viewport={"width": width, "height": height},
                                          reduced_motion="reduce", service_workers="block")
                ctx.route("**/*", serve)
                ctx.route_web_socket("**/*", lambda ws: (errors.append("Unexpected socket"), ws.close()))
                page = ctx.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                check_estimates(page, ORIGIN)
                assert not errors, errors
                check_review(page, ORIGIN)
                assert not errors, errors
                ctx.close()
                print("PASS", engine, browser.version, width, height,
                      "96 estimates, 240 intervals, seven data failures and reset,",
                      "review exchanges, filters and backup checks", flush=True)
        finally:
            browser.close()


if __name__ == "__main__":
    for name in sys.argv[1:] or ("chromium", "firefox", "webkit"):
        check(name)
