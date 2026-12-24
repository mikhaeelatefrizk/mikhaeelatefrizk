"""Rebuild and check the source comparison snapshot from a reviewed Git object."""
import argparse
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
import subprocess

REVISION = "7cc81623262463ccfc60bed96b3555442b024dd4"
DIGEST = "eb3361fa50bef81fe576ee1ba576c0aebce65dcb7112ef140af12684d325693c"
PATH = "meta-analysis/source_sensitivity_v1.csv"
OUT = Path(__file__).resolve().parents[2] / "portfolio" / "sources-data.js"
PREFIX = "window.reviewSources = "
COLUMNS = ("paired_r kircanski_contrast tabibnia2008 niles2015 matejka2013 method "
           "studies contrasts g tau2 ci_lo ci_hi q hk_lo hk_hi mkh_lo mkh_hi").split()


def freeze(raw):
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("The source comparison CSV differs from the reviewed table")
    table = csv.DictReader(io.StringIO(raw.decode("ascii")))
    if table.fieldnames != COLUMNS:
        raise ValueError("Unexpected column names")
    records = list(table)
    status = ("included", "omitted")
    expected = set(itertools.product(
        ("0", "0.25", "0.5", "0.75"),
        ("Kircanski 2012 (vs. reappraisal)", "Kircanski 2012 (vs. exposure-only)",
         "Kircanski 2012 (vs. distraction)"),
        status, status, status, ("DL", "REML", "PM")))
    if len(records) != len(expected) or {tuple(r.values())[:6] for r in records} != expected:
        raise ValueError("Missing, duplicate or unexpected source comparison")
    snapshot = {"revision": REVISION, "rows": records}
    return (PREFIX + json.dumps(snapshot, separators=(",", ":")) + ";\n").encode("ascii")


def check_source_data():
    text = OUT.read_text(encoding="ascii")
    snapshot = json.loads(text.removeprefix(PREFIX).removesuffix(";\n"))
    raw = io.StringIO(newline="")
    writer = csv.DictWriter(raw, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(snapshot["rows"])
    if freeze(raw.getvalue().encode("ascii")) != text.encode("ascii"):
        raise ValueError("Stale source comparison snapshot")
    if REVISION not in OUT.with_name("sources.html").read_text(encoding="utf-8"):
        raise ValueError("The static link refers to a different source")
    return snapshot["rows"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--from-repo", type=Path, help="Path to the affect-labeling-review checkout")
    args = cli.parse_args()
    if args.from_repo:
        source = subprocess.check_output(["git", "-C", str(args.from_repo), "show", REVISION + ":" + PATH])
        OUT.write_bytes(freeze(source))
    print("Verified", len(check_source_data()), "source comparisons at", REVISION)
