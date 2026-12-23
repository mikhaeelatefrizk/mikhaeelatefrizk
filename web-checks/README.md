# Portfolio browser checks

Run [Portfolio browser checks](https://github.com/mikhaeelatefrizk/mikhaeelatefrizk/actions/workflows/portfolio-browsers.yml) after publishing a new site version. Select **Run workflow** on the main branch. A release on a separate host does not trigger this repository automatically. Changes to these tests, their workflow or the profile README run the checks on a pull request and after a merge to main.

| Live project | Checks per browser | Where to run |
| --- | ---: | --- |
| Bindsight | 7 | [Viewer, navigation and recovery](bindsight/) |
| DNAse | 11 | [Guide, example outage and isolated draft recovery](dnase/) |
| Evidarium | [Current browser suite](https://github.com/mikhaeelatefrizk/evidarium/tree/main/tests/public_screening) | [English and Arabic checks](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/public-screening.yml) · [Release checks](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/verify.yml) |

The browser jobs use the [official Playwright Python image](https://playwright.dev/python/docs/docker) with the browsers and system libraries already installed. When upgrading Playwright, change both requirements files, the image digest and the version check in the same pull request. The local instructions in each project still work without Docker.

Bindsight and DNAse run in Chromium, Firefox and WebKit. The Evidarium repository checks both languages against the public site. Keep the live DNAse outage cases separate from the isolated note component test when interpreting results. Use a separate pytest invocation for each directory. A failure may mean a page changed or a host was unavailable. Check the failing step and its public URL before changing expected behavior. These checks use guest browser profiles and no private records. They cover specific interactions and simulated screen sizes. They cannot establish scientific accuracy, private account security or physical device compatibility.
