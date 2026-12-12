#!/usr/bin/env python
"""Draw a blind re-label sample from the test set, stratified by the final label, with new neutral ids in shuffled order.

python scripts/make_recheck.py --manifest manifests/main_test.csv --labels labels/test_final.csv --n-per-class 20 \
   --seed 11 --prefix V --out manifests/test_recheck60.csv --map-out labels/test_recheck60_map.csv
"""
import argparse, csv, random

CL = ["low", "moderate", "high"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--labels", required=True)
    ap.add_argument("--n-per-class", type=int, default=20); ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--prefix", default="V"); ap.add_argument("--out", required=True); ap.add_argument("--map-out", required=True)
    a = ap.parse_args()
    rd = csv.DictReader(open(a.manifest, newline=""))
    cols = rd.fieldnames; man = {r["pilot_id"]: r for r in rd}
    lab = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.labels, newline=""))}
    rng = random.Random(a.seed)
    pick = []
    for c in CL:
        pool = sorted(i for i in man if lab.get(i) == c)
        pick += rng.sample(pool, min(a.n_per_class, len(pool)))
        print(f"{c}: {len(pool)} available, {min(a.n_per_class, len(pool))} drawn")
    rng.shuffle(pick)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols + ["orig_id"], lineterminator="\n"); w.writeheader()
        for k, i in enumerate(pick, 1):
            r = dict(man[i]); r["orig_id"] = i; r["pilot_id"] = f"{a.prefix}{k:03d}"; w.writerow(r)
    with open(a.map_out, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["pilot_id", "orig_id", "final_label"])
        for k, i in enumerate(pick, 1):
            w.writerow([f"{a.prefix}{k:03d}", i, lab[i]])
    print(f"{len(pick)} frames -> {a.out} (map: {a.map_out})")


if __name__ == "__main__":
    main()
