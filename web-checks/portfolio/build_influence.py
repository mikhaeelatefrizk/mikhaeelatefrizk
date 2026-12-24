"""Freeze the review's narrow, numeric influence table without any network requests."""
import argparse
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
import subprocess

REVISION = "4b11aba1316d80272063dbfdd20b78a8af6c9242"
DIGEST = "2c9a7774022f470f420a7a2bbd6121675052b1acd3c6fa1a1ff9301366d78424"
PATH = "meta-analysis/study_influence_v1.csv"
OUT = Path(__file__).resolve().parents[2] / "portfolio" / "influence-data.js"
PREFIX = "window.influenceSnapshot = "


def freeze(source):
    if hashlib.sha256(source).hexdigest() != DIGEST:
        raise ValueError("Influence table differs from reviewed revision")
    data = source.decode("ascii")
    rows = list(csv.DictReader(io.StringIO(data)))
    expected = set(itertools.product(
        ("0", "0.25", "0.5", "0.75"),
        ("Kircanski 2012 (vs. reappraisal)", "Kircanski 2012 (vs. exposure-only)",
         "Kircanski 2012 (vs. distraction)"),
        ("DL", "PM", "REML"),
        ("kircanski2012", "tabibnia2008", "niles2015", "plaisted2022", "fitzpatrick2019", "matejka2013")
    ))
    if len(rows) != len(expected) or {tuple(row.values())[:4] for row in rows} != expected:
        raise ValueError("Missing or duplicate omission")
    payload = {"revision": REVISION, "sha256": DIGEST, "csv": data}
    return (PREFIX + json.dumps(payload, separators=(",", ":")) + ";\n").encode("ascii")


def check_influence_data():
    actual = OUT.read_text("ascii").encode("ascii")
    table = json.loads(actual.decode("ascii").removeprefix(PREFIX).removesuffix(";\n"))["csv"]
    if actual != freeze(table.encode("ascii")):
        raise ValueError("Stale study influence snapshot")
    if REVISION not in OUT.with_name("influence.js").read_text("utf-8"):
        raise ValueError("Chart expects a different revision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-repo", type=Path, help="Local affect-labeling-review checkout")
    args = parser.parse_args()
    if args.from_repo:
        raw = subprocess.check_output(["git", "-C", str(args.from_repo), "show", REVISION + ":" + PATH])
        OUT.write_bytes(freeze(raw))
    check_influence_data()
    print("Verified all 216 comparisons at", REVISION)
