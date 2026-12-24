# Review a result or share a research handoff

Choose the task closest to yours. The links below are public and free to read. For a reusable record, [save the blank CSV](https://raw.githubusercontent.com/mikhaeelatefrizk/mikhaeelatefrizk/main/review-record.csv) and save one row per check in your own workspace. Keep sensitive material private.

## What happens if three inputs cannot be confirmed?

In the [review notebook](https://mikhaeelwahba.vercel.app/review.html), choose **Affect labeling · Source sensitivity** to compare the [same 288 estimates](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/7cc81623262463ccfc60bed96b3555442b024dd4/meta-analysis/source_sensitivity_v1.csv). Record both estimates and your assumptions.

[Compare the estimates](https://mikhaeelwahba.vercel.app/sources.html) with the same method and settings on both rows. The first includes all six studies, using one of the three comparisons that share participants. The second initially leaves out Tabibnia, Niles and Matejka. Their recorded group sizes or effect conversions still need source confirmation. Choose one checkbox at a time and watch the interval endpoints. The settings link preserves your choices and the source revision.

With all three unresolved inputs omitted, every 95% interval tested included zero. Only three studies remain. This check cannot tell us whether the effect is absent or which extraction is correct. The [source notes and joint omissions](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/7cc81623262463ccfc60bed96b3555442b024dd4/docs/methodology-deep-dive.md#source-sensitivity) explain the uncertainties. Earlier links below identify the exact revisions used by other tools.

<p lang="ar" dir="rtl"><a href="https://mikhaeelwahba.vercel.app/sources.html">قارن التقديرات قبل استبعاد الدراسات الثلاث وبعده</a>. بعض الأرقام تحتاج إلى مراجعة المصادر الأصلية. عند استبعاد الدراسات الثلاث، شملت كل فترات الثقة المحسوبة الصفر. تبقّت ثلاث دراسات فقط، فلا يمكن الجزم بغياب الأثر.</p>

## Trace a comparison in the revised analysis

Start with the [affect labeling source table](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/4f9f18e06c7be0bd48bb15244f11d8aa2fd01819/meta-analysis/contrast_sources.csv). Find a comparison in the first column and follow the DOI when available. Matejka 2013 has a title match only. Compare its title with PMID 23675363. Tabibnia 2008 has a DOI but no snapshot match. Treat missing matches and unassessed risk of bias as gaps. The [revised analysis](https://github.com/mikhaeelatefrizk/affect-labeling-review/tree/4f9f18e06c7be0bd48bb15244f11d8aa2fd01819) documents corrections since the [archived v1.1.1 preprint](https://doi.org/10.5281/zenodo.22306449). Cite the archived version for the original text and the linked revision for later calculations. Group rows by `study_id` before counting studies. Three rows share the Kircanski intervention arm. Compare the [leave-one-study-out results](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/4f9f18e06c7be0bd48bb15244f11d8aa2fd01819/meta-analysis/leave_one_study_out.csv) to see why this matters. The [quality report](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/4f9f18e06c7be0bd48bb15244f11d8aa2fd01819/data/QUALITY_REPORT.md) explains the gaps in the screening record.

For a newer analysis of uncertainty, open the [assumption sensitivity table](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/99d865ec46366e5e2c6ab43524fd110e329c64d2/meta-analysis/assumption_sensitivity.csv). In the notebook choose **Affect labeling · Assumption checks**. Identify the primary reference row first. Inspect `pi_lo` and `pi_hi` for each scenario, then compare rows that differ by just one assumption. All scenarios reuse the same six studies. The table cannot resolve the [open question about Tabibnia’s reported degrees of freedom](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/99d865ec46366e5e2c6ab43524fd110e329c64d2/docs/methodology-deep-dive.md#tabibnia-extraction-check).

The [paper-by-paper audit](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/4f9f18e06c7be0bd48bb15244f11d8aa2fd01819/data/screening/match_audit.csv) puts the curated title, DOI and year beside the matching search record. Inspect the flags and the eight unmatched papers. A reconstructed link cannot establish the original screening decision.

### Check how the results change

In the [review notebook](https://mikhaeelwahba.vercel.app/review.html), start with a blank draft and choose one of the tables below. Write down what you expect before checking. The notebook supplies a question and the exact revision. If you change sources, check that any text you keep still applies.

For **Affect labeling · Paired omissions**, open the [paired omission table](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/7948207a06b5612f10db167f2a80267f3932b72b/meta-analysis/tabibnia_omission_v1.csv). For each row, compare the prediction interval from `full_pi_lo` to `full_pi_hi` with the one from `without_pi_lo` to `without_pi_hi`. Record the `paired_r` and `kircanski_contrast` for any change in whether the interval includes zero. This post hoc check cannot decide whether to include Tabibnia.

<details>
<summary>Compare your answer with the worked example</summary>

At `paired_r = 0.25` with `all_three` contrasts, the upper prediction limit moves from −0.0294 to +0.0175. This is the only row where the prediction interval changes from excluding zero to including it. The corresponding confidence intervals both exclude zero.

</details>

For **Affect labeling · Study weights**, open the [study weights table](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/04c332f5fda547db6b2cae3ee59f0e705483e7fd/meta-analysis/study_weights_v1.csv). Group rows by `fit`. Within each group, compare `weight_percent` by `study_id` and add the signed values of `g_contribution`. Record the fit and your rounding precision. The same study may appear in more than one fit. A larger weight does not establish better study quality.

## Compare confidence intervals for the same mean

[Check how much each study matters](https://mikhaeelwahba.vercel.app/influence.html). At the defaults, compare the rows without Matejka and without Fitzpatrick. Which moves the average more? Which makes the interval include zero? Download the six comparisons to check your interpretation against the figures.

<p lang="ar" dir="rtl"><a href="https://mikhaeelwahba.vercel.app/influence.html">استبعد دراسة واحدة في كل مرة</a> وقارن أثر غياب كل دراسة على المتوسط وحدود فترة الثقة. جرّب الإعدادات الافتراضية وقارن بين صفَّي <b dir="ltr">Matejka</b> و<b dir="ltr">Fitzpatrick</b>. أيّهما يغيّر المتوسط أكثر؟ ومتى تشمل الفترة الصفر؟</p>

[Open the interval explorer](https://mikhaeelwahba.vercel.app/estimates.html). It starts with the original study selection and three variance estimators. Choose one Kircanski comparison to see the small-sample intervals. That gives each study one row. The Kircanski outcome measures change from the immediate test to one week.

Try **Affect labeling · Confidence intervals** in the [review notebook](https://mikhaeelwahba.vercel.app/review.html). Write your expectation first. In the chart select **Exposure only**, keep **0.5** and choose **Omitted** for Tabibnia. Compare the three intervals under DL. Check your reading against the [source table](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/5327d047a408ff657d7ba95c8aac231c6a2d49fa/meta-analysis/estimator_intervals_v1.csv). Record the bounds, what they describe and which assumptions remain uncertain. The exercise concerns the pooled mean. The earlier prediction intervals address a new study.

<p lang="ar" dir="rtl"><a href="https://mikhaeelwahba.vercel.app/estimates.html">استكشف فترات الثقة</a> لمتوسط الأثر في الدراسات نفسها. دوّن توقّعك أولًا. اختر <b dir="ltr">Exposure only</b> واترك الارتباط عند <b dir="ltr">0.5</b> واختر <b dir="ltr">Omitted</b> لاستبعاد دراسة تابيبنيا. قارِن حدود الفترات الثلاث تحت <b dir="ltr">DL</b> وسجّل أيّها يشمل الصفر. هذه فترات ثقة للمتوسط، وليست فترات تنبؤ لدراسة جديدة.</p>

## Export references from a personal review

Open Evidarium in [English](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en) or [العربية](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=ar). Save your decisions before choosing included references. Compare the downloaded count with the saved selection. RIS and BibTeX omit abstracts, private notes and screening reasons. Keep your full review backup separately so you can resume. See the [export guide](https://evidarium.mikhaeelatef.chatgpt.site/guide#export-references) or [دليل التصدير](https://evidarium.mikhaeelatef.chatgpt.site/guide-ar#export-references).

### Compare decisions without sharing a private review

[Practice with two fictional studies](practice/README.md) · [تدرّب على مراجعة دراستين خياليتين](practice/README.md#arabic)

Try the full comparison in two tabs before handling real references. The exercise uses a train timetable and two scripted votes per reviewer. It shows how to protect private notes, resolve a disagreement and reopen the comparison.

For two reviewers, use **Prepare a file for a second reviewer** above the screening queue. Inspect the question, criteria and references before downloading a **reviewer starter**. It contains no votes. If you omit abstracts or links, both reviewers must start from this same file in separate empty tabs. Choose **Open reviewer starter** before saving on the device.

Finish screening independently before exchanging the **peer file**. Share only with permission. A person with the same references can match the choices. Keep both full backups private. Record how you resolve each disagreement or uncertain result in the separate comparison report. Retain the original peer file to resume. These files are unencrypted. See [the comparison guide](https://evidarium.mikhaeelatef.chatgpt.site/guide#compare-reviewers) or [خطوات المقارنة](https://evidarium.mikhaeelatef.chatgpt.site/guide-ar#compare-reviewers).

## Check a file transfer

The [DNAse file page](https://dnase.vercel.app/files) can check ordinary files on your device. Calculate checksums before a transfer and save the JSON list separately. Leave filenames out if they contain identifying information. At the destination, compare the received files with the original list. A matching checksum supports byte integrity. You still need a trusted source for the original list and permission to share the files.

For media you have permission to use, [MediaGrab 1.0.14](https://github.com/mikhaeelatefrizk/mediagrab/releases/tag/v1.0.14) records a checksum for each newly saved output. Older downloads have no baseline. Open **File checks** on the job card and copy the checksum before clearing history. **Check now** reads the output again, which can use data for cloud files. After a match, **Save check receipt** exports a JSON record of the checksum, byte count and UTC check time. Keep a private note tying the receipt to the file and its source. The receipt omits names and links and cannot prove authorship.

To check a copy with its receipt, open [Large files](https://dnase.vercel.app/files). Choose just that file, then **Calculate checksums** and **Choose a list or receipt**. Select the MediaGrab JSON receipt. Both the byte count and SHA-256 must match, even if the copy was renamed. Anyone can write a receipt. Keep the original separately and verify its source.

If a save stops midway, retry from the same job. MediaGrab checks earlier copies before creating missing files. If it asks you to check the folder, inspect the original destination first. The provider may have renamed the file. Choose **Cancel** if you find a copy or are unsure. Choose **File missing. Retry** only after confirming it is absent. A saved file without a checksum still needs manual review.

## Audit a reported number

The [Gulf genomics portfolio snapshot](https://github.com/mikhaeelatefrizk/gulf-genomics-portfolio/tree/02b8d368035463740d3a537729aa4bebd7a67b72) contains five AI-assisted work samples. Each sample links back to [instructions for citing the exact file](https://github.com/mikhaeelatefrizk/gulf-genomics-portfolio/blob/02b8d368035463740d3a537729aa4bebd7a67b72/README.md#citing-a-work-sample). From an extracted copy of that revision, run this offline with Python 3.9 or newer.

```sh
python -B tools/review_snapshot.py --json
```

Run `python -B tools/review_snapshot.py --cite follow_up` to get a citation for a single claim. In a Git checkout, add `--pin` to verify the committed files and include permanent links. Record the source file, digest and README location for the figure you checked. A match establishes consistency between archived files. Scientific interpretation and independent reproduction remain open.

## Try the Bindsight welcome page

[Start the optional exercise](https://mikhaeelwahba.vercel.app/review.html#try-bindsight) in a fresh tab. The notebook fills in the public source, today’s UTC date and a question. Write what you expect before visiting. Choose **View source**, use your keyboard or touch screen, then return to record what happened. Note your browser, how you enlarged the text and whether the device was physical or simulated. Skip personal identifiers and screenshots. The controls are in English. Select **Check type** and **Finding**, describe the limits and the next check, then choose **Add entry**. A draft alone cannot be compared. To keep your work, choose **Save backup**, then **Verify backup** and select your saved file. Nothing is submitted.

<p lang="ar" dir="rtl"><a href="https://mikhaeelwahba.vercel.app/review.html#try-bindsight">ابدأ تجربة صفحة الترحيب في بايندسايت</a> في علامة تبويب جديدة. المشاركة اختيارية. اكتب توقّعك قبل الضغط على <strong dir="ltr">View source</strong>. جرّب التنقّل باللمس أو بلوحة المفاتيح ثم عُد وسجّل ما لاحظته. اذكر المتصفّح وطريقة تكبير الخط وهل استخدمت جهازًا حقيقيًا أم محاكاة، دون بيانات شخصية أو صور للشاشة. أزرار الدفتر بالإنجليزية. اختر نوع الفحص من <strong dir="ltr">Check type</strong> والنتيجة من <strong dir="ltr">Finding</strong>، واكتب حدود الفحص والخطوة التالية. اضغط على <strong dir="ltr">Add entry</strong> لتسجيل الملاحظة، فالمسودّات لا تدخل في المقارنة. للاحتفاظ بعملك اختر <strong dir="ltr">Save backup</strong> ثم <strong dir="ltr">Verify backup</strong> وحدّد ملفّك المحفوظ. لا تُرسَل إجاباتك تلقائيًا.</p>

## Check the evidence behind a claim

Use the [public Bindsight viewer](https://bindsight-research.mikhaeelatef.chatgpt.site/). Compare its claims with the [validation notes](https://github.com/mikhaeelatefrizk/bindsight/blob/0b5595b4de37eb49411f63ac18f92166e4ecd208/docs/validation-status.md). Keep predictions, controls and [withdrawn claims](https://github.com/mikhaeelatefrizk/bindsight/blob/0b5595b4de37eb49411f63ac18f92166e4ecd208/docs/results.md) distinct. Experimental binding remains unconfirmed.

## Record what happened

[Open the review notebook](https://mikhaeelwahba.vercel.app/review.html). It works in the current tab after the page loads. Choose a public source or paste a public HTTPS address, then add an exact page, table or file. A dated web page can change, so keep a permitted copy separately. Avoid private links or confidential information.

**Add entry** records the result in the tab. **Save backup** downloads the entries and current draft as JSON. Choose **Verify backup** and select the downloaded file. This checks each entry in order, including dates, the draft and which entry you were editing. If the file differs, keep this tab open and save a fresh backup. Verification leaves the open work and any comparison in place. Keep a second reviewer’s file separately. A match confirms the contents at that moment. It cannot establish authorship or scientific validity. Files with repeated fields are rejected. If a field exceeds its limit, save a draft backup before shortening it. The file must fit within 5 MiB. Earlier notebook versions may reject long drafts. The browser can still warn you because it cannot tell whether the file was kept. **Open backup** restores a notebook. It asks before replacing work. Editing updates the last recorded time, so keep separate backups for a history of revisions.

### Check a claim with a colleague

1. Expand one completed entry and choose **Export question**. Check the downloaded file. It contains the project, source address, revision, location, claim and check type. It leaves out your findings, expectations, role, timestamps and all other entries.
2. Have your colleague use **Open question** to answer it independently. This starts a draft and keeps previously completed answers. **Open backup** replaces the entire notebook. Record one answer each for the exact same source, location, revision and claim. Save separate backups before comparing.
3. Expand an entry and choose **Export this finding** to download just that recorded answer. If you removed a name or other detail, choose **Update entry** first. Until then the recorded answer may still contain it. A backup includes both versions while you edit. Choose **Share copy** for all completed entries. Both include notes and roles and omit drafts and the comparison file. Check for private material and share only with permission.
4. Choose **Compare backup** to read the second file locally. Each person judges their own expectation. Both might choose Matches while recording different departure times. **Different decisions** shows opposite judgments. **Different observations** checks the exact text, including spacing. A pair can count in both. These counts cover unique pairs at the same revision with two explicit judgments. Check unverified entries, other versions and ambiguous duplicates separately. Differences in the project, URL, location or claim create separate items. A warning flags identical entries, including roles and timestamps, even in a different order or a single exported finding. Check that you have two independent sources. The warning leaves the counts unchanged.
5. Keep both originals. Open a group to record a **Review outcome** and why. If a source is unavailable, choose **Needs another check**. Write the reason before counting a group as **Resolved**. Changing the outcome leaves both findings and their disagreement counts intact. Agreement alone cannot establish independence or validate a scientific claim.

### Save a resolution log

Use **Save log**, then **Open log** and select that download to check it. Ordinary backups exclude the log. The log covers all groups even when you filter the display. Keep notes brief and omit identifying details. This unencrypted file contains the new notes, group results, entry numbers, field names and checksums. It omits the original answers and notebook drafts. The limit is 8 MiB. Keep these files private.

If you choose **Resolved** without a reason, the group stays unfinished. **Save log** preserves that choice as a draft in a v2 file (`needsReason`). Older notebooks cannot open v2. Use the current notebook to reopen it. It also reads older v1 logs and treats any resolution missing a reason as unfinished. Once every **Resolved** group has a reason, saving uses v1 again. Open groups and requests for another check can remain.

To continue later, use **Open backup** for the first notebook, **Compare backup** for the second and **Open log** for the original, unedited log. You need the same completed entries in the same order, including the recorded times and roles. Drafts may differ. Checksums help detect changes. They cannot prove who wrote a note. Save a copy before editing a recorded entry, replacing either notebook or leaving the comparison.

### Combine two resolution logs

1. Both reviewers must use the same two notebooks in the same order. Keep both original logs. Use **Open log** for the first one. Confirming replacement discards the current log, including notes absent from the selected file.
2. Choose **Merge log** for the second one. This adds notes and outcomes for untouched groups. Identical work appears once. Empty groups in the incoming file leave your notes alone. Neither notebook changes.
3. If notes or outcomes conflict, the whole merge stops. Choose **Review conflicting notes** to compare the two versions by entry number. An incoming note for a group you deliberately cleared in this session also conflicts. The log format does not record past deletions. Keep separate copies while you agree on the wording. Retry with compatible logs. A combined file over 8 MiB also stops the merge.
4. Choose **Save log**, then **Open log** with that new download to verify the combined work before leaving.

### Export a spreadsheet

**Export CSV** uses the [review record](review-record.csv) columns and excludes unfinished edits. It prefixes formula-like text with an apostrophe. Use the JSON backup for exact text. Neither file is encrypted. Share only after reviewing the contents.

In the CSV, use a permanent link or commit ID for the source revision. For a live service, record the date, page and visible version if available. Write down the expected outcome **before** checking. Describe what you observed and choose a decision such as `matches`, `differs` or `unverified`. A failed download belongs in the last category. Record the limitation and the next independent check someone could do.

[Return to the project list](https://github.com/mikhaeelatefrizk/mikhaeelatefrizk#selected-work)
