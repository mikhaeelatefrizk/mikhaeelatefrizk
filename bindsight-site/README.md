# Bindsight website appearance

Edit the public styling, navigation script, image and fonts in `presentation/`. The GitHub Pages content continues to come from the Bindsight repository. The wrapped site has an independent build and release, which retains its existing address and the fixed upstream.

Use a pull request to main for these changes. The release must be based on the latest passing main push for the same files. Only the assets under presentation are copied. The production relay and its tests remain in the existing Site. Before publication, rebuild its worker with Node, test its presentation module and check that the source URL has not changed. A failed gate preserves the previous deployment.

## Check the public navigation

Run `node bindsight-site/check.mjs` and then `python -B bindsight-site/check_viewer.py`
from the repository root. The browser check uses Playwright and Chrome or Chromium.
Set `CHROME_BIN` to choose an installed executable. CI uses the runner's Chrome.

The browser opens an isolated fixture with the actual presentation assets.
It checks keyboard navigation, Escape, theme handoff, Back and Forward after a
theme change on both phone and desktop layouts, unknown bookmarks and a 320 pixel menu with enlarged text. Unexpected network requests
fail the test. The fixture contains no research data. Before publishing, test
the actual hosted wrapper as well, including failure recovery and direct links.

The short-screen check uses doubled text and increased spacing. It follows the
skip link while scrolling at 320 × 256 and tabs through wrapped section links
in a short landscape window. The entire focused link must remain visible.
Chrome runs this as part of its full suite. The Firefox and WebKit jobs run
the same focused regression. Run each locally with its Playwright browser installed.

```sh
python -B bindsight-site/check_viewer.py --engine firefox
python -B bindsight-site/check_viewer.py --engine webkit
```

The same three browsers check an open section index across portrait and
landscape layouts, a text size change without a viewport resize and a shorter
desktop side rail. They keep a keyboard selection, inspect the next Tab stop
and check Escape in the compact menu.

The welcome links and portfolio footer have a separate keyboard check.
With forced colors enabled, it follows the focused link through rotation,
200% text and Shift+Tab. After the visitor presses Home, resizing must leave
the page at the top without changing focus, URL or history length. These
checks simulate browser layouts and input.
