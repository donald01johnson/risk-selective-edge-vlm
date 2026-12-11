#!/usr/bin/env python
"""Prefilled adjudication sheet: every frame where the two labellers differ in label or visibility.

python scripts/make_adjudication.py --a labels/cal_donald.csv --b labels/cal_magdalene.csv \
   --manifest manifests/main_cal.csv --out labels/cal_adjudication.csv
"""
import argparse, csv

FIELDS = ["pilot_id", "group", "donald", "magdalene", "donald_vis", "magdalene_vis", "consensus_label",
          "consensus_vis", "bullet_cited", "rule_gap", "unboxed_object_visible", "notes"]


def rd(p):
    return {r["pilot_id"]: r for r in csv.DictReader(open(p, newline=""))}


def main():
    ap = argparse.ArgumentParser()
    for k in ("a", "b", "manifest", "out"):
        ap.add_argument("--" + k, required=True)
    g = ap.parse_args()
    a, b, man = rd(g.a), rd(g.b), rd(g.manifest)
    assert set(a) == set(b) == set(man), "id sets differ"
    rows = []
    for i in sorted(a):
        if a[i]["label"] != b[i]["label"] or a[i]["visibility"] != b[i]["visibility"]:
            rows.append({"pilot_id": i, "group": man[i]["group"], "donald": a[i]["label"], "magdalene": b[i]["label"],
                         "donald_vis": a[i]["visibility"], "magdalene_vis": b[i]["visibility"]})
    with open(g.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, restval="", lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    nl = sum(a[i]["label"] != b[i]["label"] for i in a); nv = sum(a[i]["visibility"] != b[i]["visibility"] for i in a)
    print(f"{len(rows)} frames to adjudicate ({nl} label differences, {nv} visibility differences) -> {g.out}")


if __name__ == "__main__":
    main()
