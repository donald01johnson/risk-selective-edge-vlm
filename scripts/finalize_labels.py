#!/usr/bin/env python
"""Build final labels for a labelled set: agreed frames keep the shared label, differing frames take the adjudicated one.

python scripts/finalize_labels.py --a labels/batch1_v0_2_donald.csv --b labels/batch1_v0_2_magdalene.csv \
   --adj labels/batch1_v0_2_adjudication.csv --manifest manifests/batch1_v0_2.csv --out labels/batch1_final.csv
"""
import argparse, collections, csv


def rd(p):
    return {r["pilot_id"]: r for r in csv.DictReader(open(p, newline=""))}


def main():
    ap = argparse.ArgumentParser()
    for k in ("a", "b", "adj", "manifest", "out"):
        ap.add_argument("--" + k, required=True)
    g = ap.parse_args()
    a, b, adj, man = rd(g.a), rd(g.b), rd(g.adj), rd(g.manifest)
    L = {"low", "moderate", "high", "cannot_assess"}
    V = {"none", "slight", "clear", "severe"}
    assert set(a) == set(b) == set(man), "id sets differ between labellers and manifest"
    rows = []
    for i in sorted(a):
        if i in adj:
            lab, vis, src = adj[i]["consensus_label"].strip(), adj[i]["consensus_vis"].strip(), "adjudicated"
        else:
            assert a[i]["label"] == b[i]["label"] and a[i]["visibility"] == b[i]["visibility"], \
                f"{i} differs between labellers but is not in the adjudication file"
            lab, vis, src = a[i]["label"], a[i]["visibility"], "agreed"
        assert lab in L and vis in V, f"{i}: missing or invalid consensus ({lab!r}, {vis!r})"
        rows.append({"pilot_id": i, "group": man[i]["group"], "label": lab, "visibility": vis, "source": src,
                     "donald": a[i]["label"], "magdalene": b[i]["label"]})
    with open(g.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    print(len(rows), "rows | labels", dict(collections.Counter(r["label"] for r in rows)),
          "| visibility", dict(collections.Counter(r["visibility"] for r in rows)),
          "| adjudicated", sum(r["source"] == "adjudicated" for r in rows), "->", g.out)


if __name__ == "__main__":
    main()
