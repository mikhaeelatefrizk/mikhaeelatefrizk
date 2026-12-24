# Back up an Evidarium local workspace

This tool copies the **local companion 0.8.8** database and completed original files. It keeps project notes, screening records and saved history in the database. Browser-only reviews and hosted projects use separate backup methods.

Use Python 3.11 or later with SQLite FTS5. No installation, account, internet connection or AI service is needed for the tool. Run the commands in the folder containing `backup.py`. On macOS or Linux, use `python3` if needed.

## 1. Close Evidarium and make a copy

Complete or cancel pending uploads in Evidarium. Close the companion and any installer, database viewer or sync process. Keep them closed during the backup. Choose an existing private local folder outside your workspace and a new ZIP name.

```text
python -I -B -S backup.py create "~/.evidarium" "review-copy.zip"
```

If you set `EVIDARIUM_DATA_DIR`, replace `~/.evidarium` with that folder. The result should say `"ok": true`. Save the value of `archive_sha256` separately, somewhere trusted.

**The archive is unencrypted.** It can contain confidential text, earlier revisions, deleted database fragments and original documents. Keep it on encrypted storage. Copy it to a second secure device and verify the copy there. Never upload it to a public site.

## 2. Check the copy

Replace `RECEIPT` with the 64 characters you saved. Without a receipt, omit the option and its value. Only open backups you trust. A checksum inside a ZIP cannot establish who made it.

```text
python -I -B -S backup.py verify "review-copy.zip" --expect-sha256 RECEIPT
```

The tool checks SQLite integrity, stored file paths, file sizes, backup checksums and any original whole-file or upload-part checksums. `part_hashes` counts checked parts. `baseline_only` counts originals without a previously recorded checksum. For those files the copy can detect future changes, but damage before backup may go unnoticed.

## 3. Restore to a new folder

Use a destination that **does not exist**. Never extract over an existing workspace.

```text
python -I -B -S backup.py restore "review-copy.zip" "restored-review" --expect-sha256 RECEIPT
```

Set `EVIDARIUM_DATA_DIR` to the full path of the new folder before starting the matching companion. Check several projects, decisions, notes and originals. Keep the old workspace and archive until you have confirmed recovery. Sign-in details, OS credentials, installed engines, engine paths and temporary jobs stay off the backup. Configure those separately if needed.

## If a check fails

Keep the original and all copies. Do not delete lock files, journals or upload data. A lock or SQLite sidecar can indicate an unclean shutdown. If safe, reopen the original with the same companion and close it normally. For a missing or damaged file, try a different verified backup.

Use a private writable local filesystem with enough room for the uncompressed archive and a temporary copy of the database. Verification also needs temporary space for the database. Restore needs space for the full workspace. The tool rejects links, unexpected workspace contents and extra archive members. Unix backup creation needs file locking and hard-link support. Use ordinary local paths outside synced folders. Limits are 2 GiB per original, 8 GiB of originals in total and 50,000 originals.

For an optional self-test with fictional data run `python -I -B -S test_backup.py`. The test creates and cleans up temporary workspaces.
