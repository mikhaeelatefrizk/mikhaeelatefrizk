# Review a result or share a research handoff

Choose the task closest to yours. The links below are public and free to read. For a reusable record, [save the blank CSV](https://raw.githubusercontent.com/mikhaeelatefrizk/mikhaeelatefrizk/main/review-record.csv) and save one row per check in your own workspace. Keep sensitive material private.

## Trace a comparison in the revised analysis

Start with the [affect labeling source table](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/193991ce8dbdd34ae31a04783a7dc033e3d2f38d/meta-analysis/contrast_sources.csv). Find a comparison in the first column and follow the DOI when available. Matejka 2013 has a title match only. Compare its title with PMID 23675363. Tabibnia 2008 has a DOI but no snapshot match. Treat missing matches and unassessed risk of bias as gaps. The [revised analysis](https://github.com/mikhaeelatefrizk/affect-labeling-review/tree/193991ce8dbdd34ae31a04783a7dc033e3d2f38d) documents corrections since the archived preprint. Group rows by `study_id` before counting studies. Three rows share the Kircanski intervention arm. Compare the [leave-one-study-out results](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/193991ce8dbdd34ae31a04783a7dc033e3d2f38d/meta-analysis/leave_one_study_out.csv) to see why this matters. The [quality report](https://github.com/mikhaeelatefrizk/affect-labeling-review/blob/193991ce8dbdd34ae31a04783a7dc033e3d2f38d/data/QUALITY_REPORT.md) explains the gaps in the screening record.

## Export references from a personal review

Open Evidarium in [English](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en) or [العربية](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=ar). Save your decisions before choosing included references. Compare the downloaded count with the saved selection. RIS and BibTeX omit abstracts, private notes and screening reasons. Keep your full review backup separately so you can resume. See the [export guide](https://evidarium.mikhaeelatef.chatgpt.site/guide#export-references) or [دليل التصدير](https://evidarium.mikhaeelatef.chatgpt.site/guide-ar#export-references).

## Check a file transfer

The [DNAse file page](https://dnase.vercel.app/files) can check ordinary files on your device. Calculate checksums before a transfer and save the JSON list separately. Leave filenames out if they contain identifying information. At the destination, compare the received files with the original list. A matching checksum supports byte integrity. You still need a trusted source for the original list and permission to share the files.

For media you have permission to use, [MediaGrab 1.0.12](https://github.com/mikhaeelatefrizk/mediagrab/releases/tag/v1.0.12) records a checksum for each newly saved output. Older downloads have no baseline. Open **File checks** on the job card and copy the checksum before clearing history. **Check now** reads the output again, which can use data for cloud files.

## Audit a reported number

The [Gulf genomics portfolio snapshot](https://github.com/mikhaeelatefrizk/gulf-genomics-portfolio/tree/647575b085c76c0511f7fa3e4c34eb284f9c28da) contains five AI-assisted work samples. From an extracted copy of that revision, run this offline with Python 3.9 or newer.

```sh
python -B tools/review_snapshot.py --json
```

Record the source file, digest and README location for the figure you checked. A match establishes consistency between archived files. Scientific interpretation and independent reproduction remain open.

## Check the evidence behind a claim

Compare the [public Bindsight viewer](https://bindsight-research.mikhaeelatef.chatgpt.site/) with its [validation notes](https://github.com/mikhaeelatefrizk/bindsight/blob/main/docs/validation-status.md). Keep predictions, controls and [withdrawn claims](https://github.com/mikhaeelatefrizk/bindsight/blob/0b5595b4de37eb49411f63ac18f92166e4ecd208/docs/results.md) distinct. Experimental binding remains unconfirmed.

## Record what happened

In the CSV, use a permanent link or commit ID for the source revision. For a live service, record the date, page and visible version if available. Write down the expected outcome **before** checking. Describe what you observed and choose a decision such as `matches`, `differs` or `unverified`. A failed download belongs in the last category. Record the limitation and the next independent check someone could do.

[Return to the project list](https://github.com/mikhaeelatefrizk/mikhaeelatefrizk#selected-work)
