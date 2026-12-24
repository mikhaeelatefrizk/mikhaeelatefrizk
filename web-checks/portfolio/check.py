"""Exercise the same static directory deployed to Vercel. No credentials or remote writes."""
import base64
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import threading
from functools import partial
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

from build_estimates import check_snapshot
from estimates_check import check_estimates
from build_influence import check_influence_data
from influence_check import check_influence
from build_sources import check_source_data
from sources_check import check_sources
from review_check import check_review

ROOT = Path(__file__).resolve().parents[2] / "portfolio"


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def check_files():
    check_snapshot()
    check_influence_data()
    check_source_data()
    subprocess.run(["node", "--test", str(Path(__file__).with_name("review_compare.test.js"))], check=True)
    digest = hashlib.sha256()
    for path in sorted(ROOT.rglob("*")):
        key = path.relative_to(ROOT)
        require(not path.is_symlink() and not any(part.startswith(".") for part in key.parts),
                f"Hidden file or symlink in site: {key}")
        if path.is_dir():
            continue
        require(path.suffix.lower() in {
            ".html", ".css", ".js", ".json", ".xml", ".svg", ".jpg", ".png", ".webp", ".avif",
            ".mp4", ".vtt", ".woff2", ".txt", ".ico", ".webmanifest", ".pdf"
        }, f"Review unexpected public asset: {key}")
        require(path.stat().st_size > 0, f"Empty file: {key}")
        digest.update(key.as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        if path.suffix == ".js":
            subprocess.run(["node", "--check", str(path)], check=True)
        if path.suffix == ".vtt":
            require(path.read_text().startswith("WEBVTT") and "-->" in path.read_text(), f"Bad captions: {key}")
        if path.suffix == ".mp4":
            data = path.read_bytes()
            require(data[4:8] == b"ftyp" and b"moov" in data and b"mdat" in data, f"Invalid video: {key}")
    config = json.loads((ROOT / "vercel.json").read_text())
    require(set(config) == {"headers"}, "Review changes to deployment behavior before enabling them.")
    headers = {h["key"]:h["value"] for entry in config["headers"] if entry["source"] == "/(.*)"
               for h in entry["headers"]}
    csp = headers.get("Content-Security-Policy", "")
    require("default-src 'none'" in csp and "frame-ancestors 'none'" in csp
            and "unsafe-inline" not in csp and "unsafe-eval" not in csp, "Content policy weakened")
    for path in ROOT.rglob("*.html"):
        for block in re.findall(rb"<script\b[^>]*>(.*?)</script>", path.read_bytes(), re.S | re.I):
            if block.strip():
                code_hash = base64.b64encode(hashlib.sha256(block).digest()).decode()
                require("'sha256-" + code_hash + "'" in csp, f"Refresh inline script CSP hash for {path.name}")
    return digest.hexdigest(), headers


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        for key, value in self.server.headers_for_all.items():
            self.send_header(key, value)
        super().end_headers()


def check_browser(headers):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    server.headers_for_all = headers
    url = f"http://127.0.0.1:{server.server_port}/"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            binary = os.getenv("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
            browser = pw.chromium.launch(executable_path=binary, headless=True)
            for width, height in [(390, 844), (1440, 900)]:
                context = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
                page = context.new_page()
                page.set_default_timeout(6000)
                failures = []
                page.on("pageerror", lambda error: failures.append(str(error)))
                page.on("response", lambda resp: failures.append(f"HTTP {resp.status} {resp.url}") if resp.status >= 400 else None)
                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url) else route.abort())
                require(page.goto(url).ok, "Homepage unreachable")
                page.evaluate("document.fonts.ready")
                require(page.locator("h1").is_visible(), "No visible headline")
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "Horizontal overflow")
                ids = page.locator("[id]").evaluate_all("(nodes) => nodes.map(n => n.id)")
                require(len(ids) == len(set(ids)), "Duplicate IDs")
                links = page.locator("[href], [src], [poster]").evaluate_all(
                    "(nodes) => nodes.flatMap(n => ['src','href','poster'].map(a => n.getAttribute(a)).filter(Boolean))")
                for link in links:
                    if link.startswith("#"):
                        require(unquote(link[1:]) in ids, f"Broken anchor: {link}")
                    elif not urlsplit(link).scheme:
                        target = (ROOT / unquote(urlsplit(link).path).lstrip("/")).resolve()
                        require(target.is_relative_to(ROOT) and target.exists(), f"Missing local link: {link}")
                explorer = page.get_by_role("link", name="Explore confidence intervals", exact=True)
                uncertain = page.get_by_role("link", name="Check uncertain inputs", exact=True)
                require(uncertain.is_visible() and uncertain.get_attribute("href") == url + "sources.html?theme=light",
                        "Missing source comparison link or initial theme")
                influence = page.get_by_role("link", name="Omit one study at a time", exact=True)
                require(influence.is_visible() and influence.get_attribute("href") == url + "influence.html?theme=light",
                        "Missing study influence link or initial theme")
                require(explorer.is_visible() and explorer.get_attribute("href") == url + "estimates.html?theme=light",
                        "Missing explorer or initial theme")
                notebook = page.get_by_role("link", name="Open review notebook", exact=True)
                require(notebook.is_visible() and notebook.get_attribute("href") == url + "review.html?theme=light",
                        "Missing notebook or initial theme")
                page.locator("#research summary").click()
                page.locator("#review-citation").wait_for(state="visible")
                paper_url = "https://doi.org/10.5281/zenodo.22306449"
                require(page.locator("#research a[href='" + paper_url + "']").count() == 2
                        and paper_url in page.locator("#review-citation").inner_text(), "Preprint version mismatch")
                page.locator("#research summary").click()
                require(page.locator("video").count() >= 6 and page.locator("video track[kind=captions]").count()
                        >= page.locator("video").count(), "Missing portfolio film or captions")
                page.locator(".theme-switch:visible").first.click()
                require(page.locator("html").get_attribute("data-theme") == "dark", "Theme did not change")
                require(notebook.get_attribute("href") == url + "review.html?theme=dark", "Notebook theme handoff")
                require(uncertain.get_attribute("href") == url + "sources.html?theme=dark", "Source comparison theme")
                require(influence.get_attribute("href") == url + "influence.html?theme=dark", "Study influence theme handoff")
                require(explorer.get_attribute("href") == url + "estimates.html?theme=dark", "Explorer theme handoff")
                if width < 500:
                    page.locator("#open-index").click()
                    page.locator("#mobile-index a[href='#projects']").click()
                else:
                    page.locator(".rail-links a[href='#projects']").click()
                page.wait_for_url("**/#projects")
                page.locator("[data-filter=samples]").click()
                require(page.locator(".pj-card:visible").count() >= 1 and
                        page.locator(".pj-card[data-kind=software]:visible").count() == 0, "Project filtering failed")
                page.locator("[data-filter=all]").click()
                require(page.locator(".pj-card:visible").count() >= 4, "Project cards missing")
                page.locator(".pj-card button[aria-haspopup=dialog]").first.click()
                page.locator("dialog[open] .pj-close").click()
                page.locator("dialog[open]").wait_for(state="hidden")
                require(not failures, "; ".join(failures))
                print(f"Chromium {width}x{height} passed")
                context.close()
                with browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce",
                                         service_workers="block") as notes:
                    sheet = notes.new_page()
                    sheet.set_default_timeout(7500)
                    sheet.on("pageerror", lambda error: failures.append(str(error)))
                    sheet.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url) else route.abort())
                    check_estimates(sheet, url)
                    print(f"Interval explorer {width}x{height} passed")
                    check_influence(sheet, url)
                    print(f"Study influence {width}x{height} passed")
                    check_sources(sheet, url)
                    print(f"Source comparisons {width}x{height} passed")
                    check_review(sheet, url)
                    require(not failures, "; ".join(failures))
                    print(f"Review notebook {width}x{height} passed")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    digest, headers = check_files()
    check_browser(headers)
    print("Tested file digest", digest)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
            print(f"digest={digest}", file=stream)
