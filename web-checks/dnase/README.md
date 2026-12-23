# DNAse public browser checks

Run these tests after a change to [DNAse](https://dnase.vercel.app/), the [field guide](https://dnase.vercel.app/guide) or the [portfolio](https://mikhaeelwahba.vercel.app/#projects). They exercise the live guest experience. The [DNAse repository](https://github.com/mikhaeelatefrizk/dnase) covers the local static build separately.

## Run

Start in the repository root with Python 3.11 or newer, a fresh virtual environment and an internet connection.

```sh
python -m pip install -r web-checks/dnase/requirements.txt
python -m playwright install chromium firefox webkit
python -m pytest web-checks/dnase -v --tb=short
```

On Linux, use `python -m playwright install --with-deps chromium firefox webkit` if the browser libraries are missing. To run one engine, append `-k firefox` to the pytest command. To isolate the storage checks, append `-k draft`.

## Coverage

There are eleven cases per browser. Chromium starts at 1366 × 864, Firefox at 820 × 1180 and WebKit at 390 × 844. Each engine also exercises the guide menu at 390 × 844 and 844 × 390.

| Area | What must work |
| --- | --- |
| Guest entry | The live workbench stays navigable without sign-in when the automatic example is unavailable. The import control describes the temporary session and unencrypted downloads. The optional account link points to the correct service and preserves the theme. |
| Portfolio | Both starting themes work. A theme change inside DNAse changes the visible background and the return link. A visitor returns to the Projects heading in the new theme. |
| Guide | The guide opens separately, keeps the original tab isolated, synchronizes theme changes and explains draft privacy. Its return link still works when browser theme storage is blocked. |
| Keyboard and narrow screens | The skip links focus their destinations. The guide menu exposes accessible names, returns focus to the keyboard opener, accepts Escape, and keeps Privacy reachable after rotation. The main navigation controls measure at least 44 × 44 CSS pixels. |
| Draft prompt during an outage | A live tab detects a test draft. Its text stays out of the field and page before, during and after the restore prompt. Cancelling hides the picker, returns keyboard focus to Resume and preserves the stored note. |
| Isolated recovery component | A temporary text note stays out of a new tab. Saving and restoring require explicit actions. Removing the stored copy leaves the restored text in the current tab. |

This WebKit build skips links when tabbing by default. Its skip-link cases check source order and focusability, then focus the link and press Enter. Chromium and Firefox use Tab from the top of each page. These are viewport simulations and targeted accessibility checks. Physical devices and full accessibility conformance need separate verification.

## Test data and limits

Each case starts with a disposable guest profile. The navigation tests load the published
pages, styles and scripts. For each live entry script, the tests require exactly one
interception of each automatic example request in the same tab and confirm both local
HTTP 503 responses. Cases marked `example_outage` check the visible failure message,
the enabled import control and navigation during that outage. A successful example load
remains outside this suite.

The three draft tests use a text-only fixture in selected tabs. Each such tab checks
that the fixture replaces the entry script once. This minimal host mounts the published
recovery component on its normal markup and uses the browser’s real IndexedDB. It
supplies synthetic metadata and copies only the unfinished text label on explicit
restoration. The two `isolated_draft_component` cases exercise this host. The
`live_draft_prompt` case saves through the fixture, then checks detection, privacy
and cancellation in a separate tab running the unmodified entry script. Stored text
is checked through the published storage reader.

No example payload reaches the browser from the network. The suite does not select or
transfer files, save annotations, run an analysis, sign in or visit the account service.
These checks do not establish file handling, data restoration or scientific correctness.

Browser routing allows initial network requests only for approved public documents,
scripts, styles, fonts and images on the portfolio and DNAse origins. It blocks writes
and WebSockets and disables service workers. WebKit can paint portfolio images through
local blob URLs. The response check requires a direct image read, a portfolio blob
identifier, HTTP 200 and a PNG or SVG content type. Chromium can report the approved
JPEG video posters as `other`. Native media can bypass WebKit request routing. The
guest profile adds `media-src 'none'` to portfolio document responses, preserving
the existing policies and HTML. The route guard rejects every video request. Both
portfolio visits check the six URLs, disabled preloading, paused state, empty media
state and absence of transferred film bytes in resource timings. Film playback
is outside this navigation suite.

Playwright can follow redirects before the suite checks the destination response.
Unexpected destinations and HTTP errors fail the test, except for the two local outage
responses. The suite also checks for failures without a response on documents, scripts,
styles and fonts while the test runs. Review new assets before allowing them. An unreachable
page leaves the corresponding live behavior unverified.
