# Public Bindsight browser checks

Use these checks after publishing changes to [Bindsight](https://bindsight-research.mikhaeelatef.chatgpt.site/) or the [portfolio](https://mikhaeelwahba.vercel.app/). They visit the deployed pages in disposable guest profiles. They use no account, trial device, paid browser service or scientific runtime.

## Run

Use a fresh Python 3.11+ virtual environment with internet access. From the directory containing this README, run the following commands.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium firefox webkit
python -m pytest -v --tb=short
```

Linux runners may also need system libraries. Playwright provides `python -m playwright install --with-deps` on a clean runner. From the repository root, supply this folder explicitly to load the independent pytest configuration.

```sh
python -m pytest web-checks/bindsight -v --tb=short
python -m pytest web-checks/bindsight -v --tb=short -k webkit
```

A full run should collect 15 cases across Chromium at 1366 × 864, Firefox at 820 × 1180 and WebKit at 390 × 844. Each browser also exercises compact and landscape menus. A single-engine run should select five cases.

| Journey | Expected behavior |
| --- | --- |
| Portfolio round trip | One Bindsight project card opens in light mode. Switching the theme updates the paint, footer and return link. All projects returns to the visible Projects heading and restores the dark theme. |
| Public sections | The cover advertises free read-only access. All four destinations update their title, location, main focus and visible section. Back and forward restore the correct view. No forms, password fields, file inputs or checkout links appear. |
| Keyboard and rotation | A direct section link bypasses the cover. The compact controls are at least 44 CSS pixels in both dimensions. The dialog has accessible names and focus wraps at both ends. Escape restores the opener. The return link stays reachable after rotation. |
| Theme storage | A chosen theme survives a fresh visit. A browser that denies local storage still allows a visit and theme changes. |
| Unavailable data | A single request receives a simulated 503 inside the test profile. The viewer shows an alert and no substitute entries. Retry must receive a live JSON response and render a selection. |

The network guard allows only the required public documents and assets. It blocks WebSockets, service workers, unexpected destinations and writes. It excludes the hosting provider's challenge script. A new asset, route or redirect needs review before the allowlist changes. Failed HTTP responses and page exceptions fail the run. Keep raw traces and test reports outside source control.

These are simulated browser sizes. In WebKit, the default tab order can skip links, so the keyboard test focuses the first link explicitly before checking both wrap directions. The suite checks selected accessibility behaviors. It does not verify physical device behavior, certify accessibility, validate scientific results or run an analysis. It never follows the optional account link.
