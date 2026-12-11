#!/usr/bin/env python
"""Join the per-page label CSVs of one labeller and check them against the set's manifest.

python scripts/join_pages.py --glob 'labels/cal/cal_b0*_labels_Donald.csv' --manifest manifests/main_cal.csv --out labels/cal_donald.csv
"""
import argparse, collections, csv, glob

FIELDS = ["pilot_id", "labeller", "label", "visibility", "borderline", "seconds", "note"]


def main():
    ap = argparse.ArgumentParser()
    for k in ("glob", "manifest", "out"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    rows = []
    files = sorted(glob.glob(a.glob))
    assert files, f"no files match {a.glob}"
    for f in files:
        r = list(csv.DictReader(open(f, newline="")))
        assert list(r[0].keys()) == FIELDS, (f, list(r[0].keys()))
        print(f, len(r), "rows"); rows += r
    man = {r["pilot_id"] for r in csv.DictReader(open(a.manifest, newline=""))}
    ids = [r["pilot_id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate ids"
    assert set(ids) == man, f"ids differ from the manifest: missing {sorted(man - set(ids))[:5]}, extra {sorted(set(ids) - man)[:5]}"
    assert all(r["label"] in ("low", "moderate", "high", "cannot_assess") for r in rows), "bad or missing label"
    assert all(r["visibility"] in ("none", "slight", "clear", "severe") for r in rows), "bad or missing visibility"
    rows.sort(key=lambda r: r["pilot_id"])
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    print(f"joined {len(rows)} rows -> {a.out} | labels {dict(collections.Counter(r['label'] for r in rows))} | "
          f"visibility {dict(collections.Counter(r['visibility'] for r in rows))} | "
          f"borderline {sum(int(r['borderline']) for r in rows)}")


if __name__ == "__main__":
    main()
