# Portfolio releases

The editable website is in `portfolio/`. Only that directory belongs on the production domain. Keep the GitHub profile README and the rest of this repository out of the public web root. The workflow checks the current source, security headers, media and both mobile and desktop interactions.

Pull requests run checks only. The publisher must use a successful push to main for this exact source. Never publish a branch preview as a production build. The automatic CLI path activates when a scoped VERCEL_TOKEN is present in the portfolio-production environment. Protect that environment so releases are limited to main. If the token is absent, the job leaves publication to the external publisher. A successful test run alone is not evidence of a live update.

Revert an unwanted change in Git and let the same checks run. For urgent recovery, restore the previous verified deployment in Vercel and ensure main is corrected before releasing again.

Run `python web-checks/portfolio/check.py` from the repository root with Node, Python and Playwright Chromium available. This includes the notebook matching tests, followed by guest browser checks. The browser downloads fictional questions and findings, verifies the exact fields in each file and checks that comparisons preserve drafts. After page load, attempts to send review data over the network fail the test.
