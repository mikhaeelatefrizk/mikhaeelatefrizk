"""Synthetic offline command-line checks. Run with python -I -B -S test_backup.py."""
from contextlib import closing
from copy import copy
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

TOOL = Path(__file__).resolve().with_name("backup.py")
DB = "research.sqlite"
KEY = "local/project-one/timetable"
ORIGINAL = "files/" + KEY
TEXT = "Fictional railway · مواعيد القطارات".encode()
PART = 8 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def db_fixture(root):
    # Only the local storage contract is needed. No app, account or package imports.
    with closing(sqlite3.connect(root / DB)) as db:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE _migrations(name TEXT PRIMARY KEY);
            INSERT INTO _migrations VALUES
              ('0000_first_hellion.sql'),('0001_majestic_magik.sql'),
              ('0002_dark_devos.sql'),('0003_groovy_micromax.sql'),
              ('0004_stiff_hawkeye.sql'),('0005_project_search.sql'),
              ('0006_research_writing.sql'),('0007_review_workspace.sql'),
              ('0008_medical_cable.sql'),('0009_boring_alex_wilder.sql');
            CREATE TABLE projects(id TEXT PRIMARY KEY, owner TEXT);
            CREATE TABLE files(id TEXT PRIMARY KEY, project TEXT, key TEXT, status TEXT,
                               size INTEGER, sha256 TEXT, parts TEXT);
            CREATE TABLE upload_parts(file TEXT, part_number INTEGER, size INTEGER,
                                      sha256 TEXT, state TEXT, PRIMARY KEY(file,part_number));
            CREATE TABLE notes(id TEXT PRIMARY KEY,content TEXT);
            CREATE VIRTUAL TABLE project_search USING fts5(text);
            INSERT INTO projects VALUES('project-one','local');
            INSERT INTO notes VALUES('note','المحطة الثالثة');
        """)
        for table in ("audit claims manuscripts manuscript_revisions messages reference_locks "
                      "review_revisions review_workspaces screening_decisions screening_events "
                      "screening_invitations screening_members screening_rounds search_indexes "
                      "sources tasks").split():
            db.execute(f"CREATE TABLE {table}(id TEXT PRIMARY KEY)")
        db.execute("INSERT INTO files VALUES ('timetable','project-one',?,'stored',?,?,'[]')",
                   (KEY, len(TEXT), sha(TEXT)))
        db.commit()


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.source = self.base / "survey"
        self.original = self.source / ORIGINAL
        self.original.parent.mkdir(parents=True)
        (self.source / "files/.uploads").mkdir()
        self.original.write_bytes(TEXT)
        self.db = self.source / DB
        db_fixture(self.source)
        self.zip = self.base / "copy.zip"
        self.fresh = self.base / "restored"

    def sql(self, statement, args=()):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute(statement, args)
            db.commit()

    def command(self, *args, success=True):
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", TOOL, *args],
                              capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0 if success else 1, (proc.stdout, proc.stderr))
        self.assertEqual(proc.stderr if success else proc.stdout, b"")
        output = (proc.stdout if success else proc.stderr).decode()
        self.assertNotIn(str(self.base), output)
        self.assertNotIn("timetable", output)
        report = json.loads(output)
        self.assertIs(report["ok"], success)
        self.assertEqual(report["operation"], args[0])
        return report

    def refused(self):
        self.command("create", self.source, self.zip, success=False)
        self.assertFalse(self.zip.exists())

    def corrupt(self, archive):
        self.command("verify", archive, success=False)
        self.command("restore", archive, self.fresh, success=False)
        self.assertFalse(self.fresh.exists())

    def test_cold_round_trip_and_secret_exclusions(self):
        for name in ("identity.json", "engine-runtimes.json", "oauth-refresh.lock"):
            (self.source / name).write_text("private fixture")
        for name in ("engines", "jobs"):
            (self.source / name).mkdir()
            (self.source / name / "temp").write_text("other fixture")
        before = self.db.read_bytes()
        report = self.command("create", self.source, self.zip)
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(report["archive_sha256"], sha(self.zip.read_bytes()))
        self.assertEqual([report[k] for k in ("projects", "attachments", "attachment_bytes",
                                              "whole_hashes", "part_hashes", "baseline_only")],
                         [1, 1, len(TEXT), 1, 0, 0])
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(set(z.namelist()), {DB, ORIGINAL, "manifest.json"})
        receipt = ["--expect-sha256", report["archive_sha256"].upper()]
        for args in (["verify", self.zip], ["restore", self.zip, self.fresh]):
            self.assertEqual(self.command(*args, *receipt), {**report, "operation": args[0]})
        self.assertEqual((self.fresh / DB).read_bytes(), before)
        self.assertEqual((self.fresh / ORIGINAL).read_bytes(), TEXT)
        self.assertEqual({p.name for p in self.fresh.iterdir()}, {"files", DB})
        self.assertTrue((self.fresh / "files/.uploads").is_dir())
        second = self.command("create", self.fresh, self.base / "second.zip")
        self.assertEqual(second, report)

    def test_incomplete_deletion_partial_extraction_and_no_recorded_hash(self):
        for status in ("uploading", "completing", "deleting", "other"):
            self.sql("UPDATE files SET status=?", (status,))
            self.refused()
        self.sql("UPDATE files SET status='partial', sha256=NULL")
        # 'partial' describes a text extraction, not an interrupted upload.
        report = self.command("create", self.source, self.zip)
        self.assertEqual(report["baseline_only"], 1)
        self.assertEqual(self.command("verify", self.zip)["whole_hashes"], 0)

    def test_multipart_with_and_without_legacy_manifest(self):
        payload = b"x" * PART + TEXT
        self.original.write_bytes(payload)
        parts = []
        for n, raw in enumerate((payload[:PART], TEXT), 1):
            parts.append(dict(partNumber=n, size=len(raw), sha256=sha(raw)))
            self.sql("INSERT INTO upload_parts VALUES('timetable',?,?,?,'complete')", (n, len(raw), sha(raw)))
        self.sql("UPDATE files SET size=?,sha256=NULL,parts=?", (len(payload), json.dumps(parts)))
        report = self.command("create", self.source, self.zip)
        self.assertEqual([report[k] for k in ("part_hashes", "whole_hashes", "baseline_only")], [2, 0, 0])
        self.command("restore", self.zip, self.fresh)
        self.assertEqual((self.fresh / ORIGINAL).read_bytes(), payload)
        self.zip.unlink()
        self.sql("UPDATE upload_parts SET sha256=? WHERE part_number=2", ("0" * 64,))
        self.refused()
        self.sql("DELETE FROM upload_parts")
        self.assertEqual(self.command("create", self.source, self.zip)["part_hashes"], 2)
        self.zip.unlink()
        with self.original.open("r+b") as f:
            f.seek(PART)
            f.write(b"?")
        self.refused()
        self.sql("UPDATE files SET parts=?", (json.dumps(parts[:1]),))
        self.refused()

    def test_source_missing_corrupt_unlisted_and_unsafe_keys(self):
        self.original.unlink()
        self.refused()
        for data in (TEXT[:-1], b"?" + TEXT[1:]):
            self.original.write_bytes(data)
            self.refused()
        self.original.write_bytes(TEXT)
        extra = self.original.with_name("stray")
        extra.write_bytes(b"extra")
        self.refused()
        extra.unlink()
        self.sql("UPDATE files SET key='../outside'")
        self.refused()

    def test_active_app_sidecars_uploads_database_lock_and_damaged_database(self):
        for name in ("server.lock", "engine-install.lock", DB + "-wal", DB + "-shm",
                     DB + "-journal", "files/.uploads/one"):
            marker = self.source / name
            marker.touch()
            self.refused()
            marker.unlink()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("BEGIN EXCLUSIVE")
            self.refused()
        self.db.write_bytes(b"not an Evidarium database")
        self.refused()
        self.db.unlink()
        self.refused()

    def test_no_overwrite_and_independent_receipt(self):
        self.command("create", self.source, self.source / "unsafe.zip", success=False)
        self.command("create", self.source, self.zip)
        previous = self.zip.read_bytes()
        self.command("create", self.source, self.zip, success=False)
        self.assertEqual(self.zip.read_bytes(), previous)
        for value in ("xyz", "0" * 64):
            self.command("verify", self.zip, "--expect-sha256", value, success=False)
            self.command("restore", self.zip, self.fresh, "--expect-sha256", value, success=False)
            self.assertFalse(self.fresh.exists())
        self.fresh.mkdir()
        self.command("restore", self.zip, self.fresh, success=False)
        self.assertFalse(list(self.fresh.iterdir()))
        marker = self.fresh / DB
        marker.write_bytes(b"existing data")
        self.command("restore", self.zip, self.fresh, success=False)
        self.assertEqual(marker.read_bytes(), b"existing data")

    def test_clean_sqlite_with_a_missing_migration_would_fail_at_app_start(self):
        self.sql("DELETE FROM _migrations WHERE name='0005_project_search.sql'")
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
        self.refused()

    def test_archive_paths_extra_duplicate_links_missing_and_tampering(self):
        self.command("create", self.source, self.zip)
        raw = self.zip.read_bytes()
        bad = self.base / "bad.zip"
        for data in (raw[:-8], raw.replace(TEXT, b"?" + TEXT[1:]), b"invalid"):
            bad.write_bytes(data)
            self.corrupt(bad)
        for extra in ("../outside", "files/local/project-one/other", "C:/outside", "/outside",
                      "files\\local\\x\\y", "files/local/project-one/CON", DB, "symlink"):
            bad.write_bytes(raw)
            with warnings.catch_warnings(), zipfile.ZipFile(bad, "a") as z:
                warnings.simplefilter("ignore", UserWarning)
                entry = zipfile.ZipInfo(extra)
                entry.create_system = 3
                entry.external_attr = ((stat.S_IFLNK if extra == "symlink" else stat.S_IFREG) | 0o600) << 16
                z.writestr(entry, b"x")
            self.corrupt(bad)
            self.assertFalse((self.base / "outside").exists())
        with zipfile.ZipFile(self.zip) as original:
            for mode in ("missing", "rewritten", "link"):
                with zipfile.ZipFile(bad, "w") as out:
                    for member in original.infolist():
                        data = original.read(member)
                        info = copy(member)
                        if info.filename == ORIGINAL:
                            if mode == "missing":
                                continue
                            if mode == "rewritten":
                                data = b"?" + data[1:]
                            if mode == "link":
                                info.external_attr = (stat.S_IFLNK | 0o600) << 16
                        elif info.filename == "manifest.json" and mode == "rewritten":
                            data = data.replace(sha(TEXT).encode(), sha(b"?" + TEXT[1:]).encode())
                        out.writestr(info, data)
                self.corrupt(bad)

    def test_zip64_directory_and_member_offsets(self):
        self.command("create", self.source, self.zip)
        large = self.base / "zip64.zip"
        # Force Python's real ZIP64 headers at a small boundary.
        with patch.object(zipfile, "ZIP64_LIMIT", 512):
            with zipfile.ZipFile(self.zip) as source, zipfile.ZipFile(large, "w") as target:
                for info in source.infolist():
                    target.writestr(copy(info), source.read(info))
        self.assertIn(b"PK\x06\x07", large.read_bytes()[-98:])
        self.command("verify", large)
        self.command("restore", large, self.fresh)
        self.assertEqual((self.fresh / ORIGINAL).read_bytes(), TEXT)

    def test_hardlink_is_refused(self):
        other = self.base / "hardlink"
        try:
            os.link(self.original, other)
        except OSError:
            self.skipTest("Hard links unavailable in the test folder")
        self.refused()

    def test_filesystem_symlink_or_windows_junction_is_refused(self):
        other = self.base / "outside"
        other.write_bytes(TEXT)
        self.original.unlink()
        try:
            self.original.symlink_to(other)
        except OSError:
            if os.name != "nt":
                self.skipTest("Local OS did not allow creation of a symlink")
            # Creating file symlinks may require elevation. Exercise a real
            # NTFS directory junction with the same reparse-point protection.
            from _winapi import CreateJunction
            target = self.base / "junction"
            target.mkdir()
            (target / self.original.name).write_bytes(TEXT)
            self.original.parent.rmdir()
            CreateJunction(str(target), str(self.original.parent))
            self.addCleanup(self.original.parent.rmdir)
        self.refused()
        self.assertEqual(other.read_bytes(), TEXT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
