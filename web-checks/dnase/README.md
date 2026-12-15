# DNAse public browser checks

Run these tests after a change to [DNAse](https://dnase.mikhaeelatef.chatgpt.site/), the [field guide](https://dnase.mikhaeelatef.chatgpt.site/guide.html) or the [portfolio](https://mikhaeelwahba.vercel.app/#projects). They exercise the live guest experience. The [DNAse repository](https://github.com/mikhaeelatefrizk/dnase) covers the local static build separately.

## Run

Start in the repository root with Python 3.11 or newer, a fresh virtual environment and an internet connection.

```sh
python -m pip install -r web-checks/dnase/requirements.txt
python -m playwright install chromium firefox webkit
python -m pytest web-checks/dnase -v --tb=short
```

On Linux, use `python -m playwright install --with-deps chromium firefox webkit` if the browser libraries are missing. To run one engine, append `-k firefox` to the pytest command. To isolate the storage checks, append `-k draft`.

## Coverage

There are ten cases per browser. Chromium starts at 1366 × 864, Firefox at 820 × 1180 and WebKit at 390 × 844. Each engine also exercises the guide menu at 390 × 844 and 844 × 390.

| Area | What must work |
| --- | --- |
| Guest entry | The workbench opens without sign-in. The import control describes the temporary session and unencrypted downloads. The optional account link points to the correct service and preserves the theme. |
| Portfolio | Both starting themes work. A theme change inside DNAse changes the visible background and the return link. A visitor returns to the Projects heading in the new theme. |
| Guide | The guide opens separately, keeps the original tab isolated, synchronizes theme changes and explains draft privacy. Its return link still works when browser theme storage is blocked. |
| Keyboard and narrow screens | The skip links focus their destinations. The guide menu exposes accessible names, returns focus to the keyboard opener, accepts Escape, and keeps Privacy reachable after rotation. The main navigation controls measure at least 44 × 44 CSS pixels. |
| Draft recovery | A temporary text note stays out of a new tab. An explicitly saved note remains hidden until restoration. Cancelling, restoring and removing the saved copy each preserve the expected local state. |

This WebKit build skips links when tabbing by default. Its skip-link cases check source order and focusability, then focus the link and press Enter. Chromium and Firefox use Tab from the top of each page. These are viewport simulations and targeted accessibility checks. Physical devices and full accessibility conformance need separate verification.

## Test data and limits

Each test starts with a disposable guest profile. The page opens its own built-in illustration. The tests enter only an unfinished synthetic text label. They do not select a file, save an annotation, export work, sign in or visit the account service. These checks make no claim about scientific results or file processing.

Network routing limits browser requests to public pages and their known resources, blocks external services and rejects unexpected requests, writes and WebSockets. Service workers are disabled. The optional hosting challenge script is excluded. Review any new public asset before adding it to the allowlist. If a page cannot be reached, the corresponding live behavior remains unverified.
