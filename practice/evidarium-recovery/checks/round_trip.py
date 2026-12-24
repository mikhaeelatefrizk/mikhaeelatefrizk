"""Exercise only newly generated fictional records. There is no input data directory option."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
BACKUP = HERE.parent / "backup.py"
SOURCE = "45d46c0346a785c96690c1e6ff43135920e33d11"
MAX_FIXTURE = 16 * 1024 * 1024  # CI example only, never applied to users' backups.


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def clean_environment():
    # Keep the generated archive, GitHub output file and workflow credentials out of children.
    keys = {"PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "TEMP", "TMP", "TMPDIR", "LANG"}
    return {key: value for key, value in os.environ.items() if key.upper() in keys}


def execute(args, cwd):
    data = subprocess.check_output(args, cwd=cwd, env=clean_environment(), timeout=120)
    return json.loads(data)


def companion(mode, checkout, root):
    script = HERE / "companion.mjs"
    return execute([
        "node", "--no-warnings", "--permission",
        "--allow-fs-read=" + str(checkout), "--allow-fs-read=" + str(script),
        "--allow-fs-read=" + str(root), "--allow-fs-write=" + str(root),
        str(script), mode, str(checkout), str(root),
    ], root)


def backup(cwd, *args):
    result = execute([sys.executable, "-I", "-B", "-S", str(BACKUP), *map(str, args)], cwd)
    require(result.get("ok") is True, "Backup operation failed")
    return result


def produce(checkout):
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch).resolve()
        data, archive = root / "sample", root / "sample.zip"
        data.mkdir()
        expected = companion("create", checkout, data)
        require(expected == companion("inspect", checkout, data), "Test data changed after closing")
        result = backup(root, "create", data, archive)
        require(archive.stat().st_size <= MAX_FIXTURE, "Unexpected fixture size")
        raw = archive.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        require(result["archive_sha256"] == digest, "Bad archive digest")
    require(not root.exists(), "The first scratch folder is still present")
    return raw, digest, expected


def receive(checkout, raw, digest, expected):
    require(len(raw) <= MAX_FIXTURE and hashlib.sha256(raw).hexdigest() == digest, "Transfer mismatch")
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch).resolve()
        archive = root / "sample.zip"
        archive.write_bytes(raw)
        result = backup(root, "verify", archive, "--expect-sha256", digest)
        require(result["archive_sha256"] == digest, "Verification digest mismatch")
        target = root / "clean"
        backup(root, "restore", archive, target, "--expect-sha256", digest)
        for attempt in ("first startup", "reopen"):
            actual = companion("inspect", checkout, target)
            require(actual == expected, "Data mismatch on " + attempt)
        require(archive.read_bytes() == raw, "Backup changed during restore")
    require(not root.exists(), "Restore scratch folder not removed")
    print("Recovered and reopened", actual["cases"], "decisions and", actual["bytes"],
          "bytes in", actual["attachments"], "originals")
    print("Verified archive", digest, "and project", actual["identity"])


def pack(raw):
    return base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def unpack(encoded):
    require(0 < len(encoded) < 96000, "Invalid CI example size")
    stream = zlib.decompressobj()
    raw = stream.decompress(base64.b64decode(encoded, validate=True), MAX_FIXTURE + 1)
    require(len(raw) <= MAX_FIXTURE and stream.eof and not stream.unused_data, "Invalid transfer")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Local checkout of the tested companion version")
    parser.add_argument("--mode", choices=("local", "send", "receive"), default="local")
    args = parser.parse_args()
    checkout = args.checkout.resolve(strict=True)

    def revision(opt):
        return subprocess.check_output(
            ["git", "rev-parse", opt], cwd=checkout, env=clean_environment(), text=True,
        ).strip()

    require(Path(revision("--show-toplevel")).resolve() == checkout, "Expected a checkout root")
    head = revision("HEAD")
    require(head == SOURCE, "Unexpected companion revision")
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=checkout, check=True, env=clean_environment())
    if args.mode == "receive":
        digest = os.environ["SAMPLE_DIGEST"]
        require(re.fullmatch("[a-f0-9]{64}", digest), "Missing test fingerprint")
        receive(checkout, unpack(os.environ["SAMPLE_PACKET"]), digest, json.loads(os.environ["SAMPLE_PLAN"]))
        return
    raw, digest, expected = produce(checkout)
    packet = pack(raw)
    require(unpack(packet) == raw, "Fixture transport altered the archive")
    if args.mode == "send":
        # Only the Windows job creates this synthetic fixture, never a user's working folder.
        require(os.environ.get("GITHUB_ACTIONS") == "true" and sys.platform == "win32", "Expected Windows CI")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as output:
            print("packet=" + packet, file=output)
            print("digest=" + digest, file=output)
            print("plan=" + json.dumps(expected, separators=(",", ":")), file=output)
        print("Created synthetic archive", digest, "and project", expected["identity"])
        return
    receive(checkout, unpack(packet), digest, expected)


if __name__ == "__main__":
    main()
