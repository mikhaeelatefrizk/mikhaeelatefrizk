# Portfolio releases

The editable website is in `portfolio/`. Only that directory belongs on the production domain. Keep the GitHub profile README and the rest of this repository out of the public web root. The workflow checks the current source, security headers, media and both mobile and desktop interactions.

Pull requests run checks only. The publisher must use a successful push to main for this exact source. Never publish a branch preview as a production build. The automatic CLI path activates when a scoped VERCEL_TOKEN is present in the portfolio-production environment. Protect that environment so releases are limited to main. If the token is absent, the job leaves publication to the external publisher. A successful test run alone is not evidence of a live update.

Revert an unwanted change in Git and let the same checks run. For urgent recovery, restore the previous verified deployment in Vercel and ensure main is corrected before releasing again.

Run `python web-checks/portfolio/check.py` from the repository root with Node, Python and Playwright Chromium available. This includes the notebook matching tests, followed by guest browser checks. The browser downloads fictional questions, individual findings and complete records. It verifies the exact fields in each file, checks that comparisons preserve drafts, and distinguishes differences in observed text from differences in decisions. A transit example checks overlapping filters, copied entries in reordered or partial files and canceled imports. After page load, attempts to send review data over the network fail the test.

The [resolution log checks](../../RESEARCH.md#combine-two-resolution-logs) use fictional reviewers and the same two notebooks in a fixed order. They independently reconstruct both fingerprints and the expected export, including filtered groups. The tests cover keyboard access, merging separate notes, preventing partial updates on a conflict, protecting deliberate deletions and refusing damaged or mismatched logs. A v1 log with a missing reason reopens as unfinished. The notebook saves that draft in v2, which older versions cannot read. Ordinary logs still use v1.

## Interval explorer

The release requires Chromium, Firefox and WebKit to pass before the publish job can start. Run `python -B web-checks/portfolio/run_estimates.py` to check the saved hash, the explorer and the review notebook in all three installed engines. The release check opens the public page with its real content policy at both viewport sizes. It compares all 96 estimates and 240 interval marks to the saved source rows, checks theme links and keyboard reset, enlarges text at 320 pixels and simulates seven data failures.

To check the snapshot against the reviewed source, use a local clone containing the recorded revision. The builder reads the committed table directly. It does not inspect a working copy of the table or contact a server.

```sh
python -B web-checks/portfolio/build_estimates.py ../affect-labeling-review
```

For a reviewed update, pin the new revision and table digest in the builder, run it with `--write`, and align the notebook source, guide, tests and generated file checksum before rerunning the release check. Recheck the definitions and interpretation if the table design changes.

## Study influence

The study influence page reads its own fixed snapshot. Check all 216 pairs against
a local copy of the reviewed commit using the command below. It writes the snapshot
only if the source bytes match the digest in the builder.

```sh
python -B web-checks/portfolio/build_influence.py --from-repo ../affect-labeling-review
```

Run without arguments to verify the bundled table offline. To update the data,
review the new results and the example in the guide, then update the revision
and digest in both the builder and `portfolio/influence.js`. Keep the input as
the plain, unquoted 27-column analysis table with its controlled labels.

The browser checks compare each of the 108 settings to the source values.
They verify the six-study row and the six omissions, the positions of all
756 intervals, sharing and CSV downloads. Changing the selected interval
reuses the same estimate. These checks validate presentation and arithmetic
against the table. They cannot establish that a study was coded correctly.

## Source comparisons

To reproduce the snapshot, run `python web-checks/portfolio/build_sources.py --from-repo ../affect-labeling-review` from this repository with the pinned Git revision present in the other checkout. Running without arguments checks the saved data offline. The check reconstructs the exact CSV, verifies its digest, and checks every study combination. The browser tests compare the two rows across 864 views, which reuse 288 fitted models. A shared link carries the source revision and settings. An incompatible link must show a warning.
