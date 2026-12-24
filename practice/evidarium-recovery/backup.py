"""Offline, source-preserving cold backups of Evidarium's local 0.8.8 workspace."""
import argparse
from contextlib import closing, contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import struct
import sys
import tempfile
import zipfile

DB = "research.sqlite"
MANIFEST = "manifest.json"
SCHEMA = "evidarium.local-recovery.v1"
MIB = 1024 * 1024
PART = 8 * MIB
MAX_FILES = 50000
MAX_INDEX = 16 * MIB
MAX_ORIGINAL = 2048 * MIB
MAX_TOTAL = 8192 * MIB
HEX = re.compile(r"[0-9a-fA-F]{64}")
ID = re.compile(r"[A-Za-z0-9_-]{1,100}")
RESERVED = re.compile(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])")
CLOSE = "Close Evidarium and its installer cleanly first. Never remove database journals."
PATH = "Unsafe path or file type. Use a private local folder without links or junctions."
INVALID = "The backup is damaged or has an unexpected format. Keep the original and try another copy."
MISSING = "The database and originals do not match. Check the original workspace and any unfinished transfers."
CHANGED = "The source changed during verification. Close other programs and try again."
BAD_DB = "Expected an intact, closed Evidarium local 0.8.8 database. Check the database and SQLite FTS5 support."
DAMAGED = "An original does not match its recorded size or checksum. Preserve all copies and investigate."
UNFINISHED = "Finish or cancel incomplete uploads and deletions in Evidarium before backing up."
TABLES = set("""_migrations audit claims files manuscripts manuscript_revisions messages notes
projects reference_locks review_revisions review_workspaces screening_decisions screening_events
screening_invitations screening_members screening_rounds search_indexes sources tasks upload_parts""".split())
MIGRATIONS = """0000_first_hellion.sql 0001_majestic_magik.sql 0002_dark_devos.sql
0003_groovy_micromax.sql 0004_stiff_hawkeye.sql 0005_project_search.sql
0006_research_writing.sql 0007_review_workspace.sql 0008_medical_cable.sql
0009_boring_alex_wilder.sql""".split()


class Refused(Exception):
    pass


def check(ok, message=INVALID):
    if not ok:
        raise Refused(message)


def signature(s):
    # On Windows lstat and fstat can disagree on the meaning of ctime.
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, None if os.name == "nt" else s.st_ctime_ns


def inspect(path, directory=False):
    s = path.lstat()
    check(not getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, PATH)
    check(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink == 1, PATH)
    return signature(s)


def location(arg, *, directory=False, new=False):
    path = Path(arg).expanduser().absolute()
    check(path.name and not str(path).startswith(("//", "\\\\")), PATH)
    for p in reversed(path.parents):
        inspect(p, True)
    path = Path(os.path.abspath(path))
    if new:
        check(not os.path.lexists(path), "Destination exists. Choose a new name in an existing folder.")
    else:
        inspect(path, directory)
    return path


def valid_id(value):
    return isinstance(value, str) and ID.fullmatch(value) and not RESERVED.fullmatch(value)


def valid_name(name):
    parts = name.split("/")
    return (name in (DB, MANIFEST) or
            len(parts) == 4 and parts[:2] == ["files", "local"] and all(map(valid_id, parts[2:])))


def snapshot(root):
    """Record regular originals only. Never descend into identity, runtime or job state."""
    inspect(root, True)
    for item in root.iterdir():
        name = item.name
        check(name not in ("server.lock", "engine-install.lock") and not name.startswith(DB + "-"), CLOSE)
        if name in ("identity.json", "engine-runtimes.json", "oauth-refresh.lock"):
            inspect(item)
        elif name in ("jobs", "engines"):
            inspect(item, True)
        else:
            check(name in (DB, "files"), "Unexpected workspace item. Check that you selected the data folder.")
    found = {DB: inspect(root / DB)}
    bucket = root / "files"
    inspect(bucket, True)
    total = 0
    for owner in bucket.iterdir():
        inspect(owner, True)
        if owner.name == ".uploads":
            check(not any(owner.iterdir()), UNFINISHED)
            continue
        check(owner.name == "local", MISSING)
        for project in owner.iterdir():
            inspect(project, True)
            check(valid_id(project.name), PATH)
            for original in project.iterdir():
                name = original.relative_to(root).as_posix()
                check(valid_name(name), PATH)
                found[name] = inspect(original)
                size = found[name][2]
                total += size
                check(0 < size <= MAX_ORIGINAL and total <= MAX_TOTAL, MISSING)
                check(len(found) <= MAX_FILES + 1, "Too many originals for a single backup.")
    return found


@contextmanager
def reader(path, expected, *, database=False):
    # Deny links, file swaps and changes. A closed database has no SQLite locks.
    check(inspect(path) == expected, CHANGED)
    flags = (os.O_RDWR if database and os.name == "posix" else os.O_RDONLY)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as f:
        check(signature(os.fstat(f.fileno())) == expected, CHANGED)
        if database:
            try:
                # SQLite's pending, reserved and shared lock bytes. No source bytes are written.
                if os.name == "nt":
                    import msvcrt
                    f.seek(0x40000000)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 512)
                    f.seek(0)
                else:
                    import fcntl
                    fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB, 512, 0x40000000)
            except OSError as e:
                raise Refused(CLOSE) from e
        yield f
        check(signature(os.fstat(f.fileno())) == expected and inspect(path) == expected, CHANGED)


def unique_object(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs))
    return result


def digest(value):
    check(isinstance(value, str) and HEX.fullmatch(value), DAMAGED)
    return value.lower()


def part_hashes(conn, file_id, raw, size):
    def collect(rows):
        result = {}
        for index, length, checksum, state in rows:
            check(state == "complete" and type(index) is int and type(length) is int
                  and index not in result and 1 <= index <= (size + PART - 1) // PART
                  and length == min(PART, size - (index - 1) * PART), DAMAGED)
            result[index] = digest(checksum)
        check(not result or len(result) == (size + PART - 1) // PART, DAMAGED)
        return result

    check(isinstance(raw, str) and len(raw) <= MIB, DAMAGED)
    entries = json.loads(raw, object_pairs_hook=unique_object)
    check(isinstance(entries, list) and all(isinstance(p, dict) for p in entries), DAMAGED)
    listed = collect((p.get("partNumber"), p.get("size"), p.get("sha256"), "complete") for p in entries)
    stored = collect(conn.execute(
        "SELECT part_number,size,sha256,state FROM upload_parts WHERE file=?", (file_id,)))
    check(not (listed and stored) or listed == stored, DAMAGED)
    return listed or stored


def database(root):
    """Only open the private staging copy, read-only with no WAL or trusted schema."""
    db = root / DB
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA cache_size=-4096")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 64 * MIB)
        def one(query):
            return conn.execute(query).fetchone()[0]
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        check(TABLES <= tables and "project_search" in tables, BAD_DB)
        # An incomplete migration ledger can pass integrity_check but makes the
        # companion try to create an existing table when the copy first opens.
        check(one("SELECT COUNT(*) FROM _migrations") == len(MIGRATIONS)
              and [row[0] for row in conn.execute("SELECT name FROM _migrations ORDER BY name")] == MIGRATIONS,
              BAD_DB)
        check(one("PRAGMA page_size") * one("PRAGMA page_count") == db.stat().st_size, BAD_DB)
        check(one("PRAGMA integrity_check(1)") == "ok" and
              conn.execute("PRAGMA foreign_key_check").fetchone() is None, BAD_DB)
        conn.execute("SELECT rowid FROM project_search LIMIT 1").fetchone()
        check(not one("SELECT EXISTS(SELECT 1 FROM projects WHERE owner IS NOT 'local')"), BAD_DB)
        check(not one("SELECT EXISTS(SELECT 1 FROM upload_parts a LEFT JOIN files f ON f.id=a.file WHERE f.id IS NULL)"), MISSING)
        n = one("SELECT COUNT(*) FROM files")
        check(n <= MAX_FILES, MISSING)
        stats = dict(projects=one("SELECT COUNT(*) FROM projects"), attachments=n, attachment_bytes=0,
                     whole_hashes=0, part_hashes=0, baseline_only=0)
        files = {}
        for fid, project, key, size, status, sha, raw in conn.execute(
                "SELECT f.id,f.project,f.key,f.size,f.status,f.sha256,f.parts FROM files f JOIN projects p ON p.id=f.project"):
            check(status in ("stored", "partial", "extracted"), UNFINISHED)
            check(valid_id(fid) and valid_id(project) and key == f"local/{project}/{fid}", MISSING)
            check(type(size) is int and 0 < size <= MAX_ORIGINAL, MISSING)
            stats["attachment_bytes"] += size
            check(stats["attachment_bytes"] <= MAX_TOTAL, MISSING)
            whole = None if sha is None else digest(sha)
            parts = part_hashes(conn, fid, raw, size)
            stats["whole_hashes"] += int(whole is not None)
            stats["part_hashes"] += len(parts)
            stats["baseline_only"] += int(not whole and not parts)
            files["files/" + key] = (size, whole, parts)
        check(len(files) == n, MISSING)
        return stats, files


def transfer(source, output, size, whole=None, parts=None):
    sha = hashlib.sha256()
    left = size
    part = 0
    while left:
        part += 1
        length = min(left, PART)
        part_sha = hashlib.sha256() if parts else None
        while length:
            chunk = source.read(min(length, MIB))
            check(chunk, DAMAGED)
            if output is not None:
                check(output.write(chunk) == len(chunk), "Unable to write the full backup. Check free space.")
            sha.update(chunk)
            if part_sha is not None:
                part_sha.update(chunk)
            left -= len(chunk)
            length -= len(chunk)
        if parts:
            check(part_sha.hexdigest() == parts[part], DAMAGED)
    check(not source.read(1) and (whole is None or sha.hexdigest() == whole), DAMAGED)
    return {"bytes": size, "sha256": sha.hexdigest()}


def restrict_directory(f, length):
    # Bound the ZIP central directory *before* zipfile reads it into memory.
    check(length >= 22)
    f.seek(-22, 2)
    sig, disk, start, count, n, span, offset, comment = struct.unpack("<4s4H2LH", f.read(22))
    check(sig == b"PK\x05\x06" and disk == start == comment == 0 and n == count)
    end = length - 22
    # Python can emit the ZIP64 trailer at 2 GiB even when the regular
    # 32-bit offset still fits, so look for its locator, just as zipfile does.
    check(length >= 42)
    f.seek(-42, 2)
    if f.read(4) == b"PK\x06\x07":
        check(length >= 98)
        f.seek(-98, 2)
        sig, size, _, _, disk, start, count, n, span, offset = struct.unpack("<4sQ2H2L4Q", f.read(56))
        locator, disk_id, location, disks = struct.unpack("<4sLQL", f.read(20))
        end -= 76
        check(sig == b"PK\x06\x06" and size == 44 and disk == start == 0 and n == count
              and locator == b"PK\x06\x07" and not disk_id and location == end and disks == 1)
    check(2 <= n <= MAX_FILES + 2 and span <= MAX_INDEX and offset + span == end)
    return n


def file_info(name):
    item = zipfile.ZipInfo(name)
    item.create_system = 3
    item.external_attr = (stat.S_IFREG | 0o600) << 16
    return item


@contextmanager
def new_file(path):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600), "wb") as out:
        yield out
        out.flush()
        os.fsync(out.fileno())


def read_archive(path, stage, restore, expected=None):
    before = inspect(path)
    with reader(path, before) as handle:
        archive_sha = transfer(handle, None, before[2])["sha256"]
        if expected is not None:
            check(HEX.fullmatch(expected) and archive_sha == expected.lower(),
                  "Archive checksum does not match the saved receipt. Check all 64 characters.")
        count = restrict_directory(handle, before[2])
        with zipfile.ZipFile(handle, "r") as z:
            check(len(z.infolist()) == count and not z.comment)
            names = set()
            for info in z.infolist():
                name = info.filename
                check(info.orig_filename == name and valid_name(name) and name.lower() not in names, PATH)
                names.add(name.lower())
                check(info.create_system == 3 and stat.S_ISREG(info.external_attr >> 16)
                      and info.compress_type == zipfile.ZIP_STORED and not info.flag_bits
                      and info.file_size == info.compress_size and info.file_size <= before[2])
            check({MANIFEST, DB} <= set(z.namelist()) and z.getinfo(MANIFEST).file_size <= MAX_INDEX)
            manifest = json.loads(z.read(MANIFEST), object_pairs_hook=unique_object)
            check(isinstance(manifest, dict) and set(manifest) == {"schema", "files"}
                  and manifest["schema"] == SCHEMA and isinstance(manifest["files"], dict))
            listed = manifest["files"]
            check(set(listed) == set(z.namelist()) - {MANIFEST})

            def extract(name, spec=None):
                entry = listed[name]
                size = z.getinfo(name).file_size
                check(isinstance(entry, dict) and set(entry) == {"bytes", "sha256"}
                      and type(entry["bytes"]) is int and entry["bytes"] == size)
                if spec:
                    check(size == spec[0], DAMAGED)
                save = restore or name == DB
                if save:
                    target = stage / name
                    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with z.open(name) as src, (new_file(target) if save else nullcontext()) as out:
                    result = transfer(src, out, size, *(spec[1:] if spec else ()))
                check(result == entry)
                if save:
                    # Reopen the flushed staging file before publishing restored data.
                    with reader(target, inspect(target)) as written:
                        check(transfer(written, None, size) == entry, DAMAGED)

            extract(DB)
            stats, originals = database(stage)
            check(set(listed) == {DB, *originals}, MISSING)
            for name, spec in originals.items():
                extract(name, spec)
    return {**stats, "archive_sha256": archive_sha}


def create(root, target):
    check(not target.is_relative_to(root), "Save the backup outside the data folder.")
    before = snapshot(root)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp)
        archive = stage / "new.zip"
        files = {}
        with new_file(archive) as out, zipfile.ZipFile(out, "w", allowZip64=True) as z:
            for name, original in sorted(before.items(), key=lambda item: (item[0] != DB, item[0])):
                info = file_info(name)
                info.file_size = original[2]
                with reader(root / name, original, database=name == DB) as src, z.open(info, "w") as sink:
                    files[name] = transfer(src, sink, original[2])
            content = json.dumps({"schema": SCHEMA, "files": files}, sort_keys=True).encode()
            check(len(content) <= MAX_INDEX, "The manifest exceeds this backup format's size limit.")
            z.writestr(file_info(MANIFEST), content)
        stats = read_archive(archive, stage, False)
        check(snapshot(root) == before, CHANGED)
        if os.name == "nt":
            archive.rename(target)  # On Windows, rename refuses an existing destination.
        else:
            os.link(archive, target)  # Atomic no-replace on a local filesystem.
        return stats


def run(args):
    if args.operation == "create":
        return create(location(args.source, directory=True), location(args.destination, new=True))
    archive = location(args.source)
    restoring = args.operation == "restore"
    target = location(args.destination, new=True) if restoring else None
    with tempfile.TemporaryDirectory(dir=target.parent if restoring else None) as tmp:
        stage = Path(tmp)
        stats = read_archive(archive, stage, restoring, args.expect_sha256)
        if restoring:
            (stage / "files" / ".uploads").mkdir(mode=0o700, parents=True)
            # Reserve the destination privately only after verifying every member.
            target.mkdir(mode=0o700)
            try:
                (stage / "files").rename(target / "files")
                (stage / DB).rename(target / DB)
            except OSError:
                if not (stage / "files").exists():
                    (target / "files").rename(stage / "files")
                target.rmdir()
                raise
        return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(required=True, dest="operation")
    for op in ("create", "verify", "restore"):
        sub = cmds.add_parser(op)
        sub.add_argument("source", metavar="DATA_DIR" if op == "create" else "ARCHIVE.zip")
        if op != "verify":
            sub.add_argument("destination", metavar="NEW.zip" if op == "create" else "NEW_FOLDER")
        if op != "create":
            sub.add_argument("--expect-sha256", metavar="HEX", help="Check against an independently saved receipt")
    args = parser.parse_args()
    try:
        print(json.dumps(dict(ok=True, operation=args.operation, **run(args)), sort_keys=True))
        return 0
    except Refused as e:
        message = str(e)
    except sqlite3.Error:
        message = BAD_DB
    except OSError:
        message = "Check the selected folder, missing files, permissions, locks and free disk space."
    except (ValueError, TypeError, KeyError, EOFError, OverflowError, RecursionError, RuntimeError,
            zipfile.BadZipFile, zipfile.LargeZipFile, struct.error):
        message = INVALID
    print(json.dumps(dict(ok=False, operation=args.operation, error=message)), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
