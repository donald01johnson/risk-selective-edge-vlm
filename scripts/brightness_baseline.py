#!/usr/bin/env python
"""Brightness-only baseline: a multinomial logistic regression on mean image brightness (and its square), trained on the
labelled training frames, applied to other sets. Writes score files in the same format as the probes, so every evaluation
script runs on it unchanged. Shows how much of the result a darkness shortcut alone could explain.

python scripts/brightness_baseline.py --train-manifest manifests/main_train.csv --train-labels labels/train_final.csv \
   --apply dev=manifests/main_dev.csv --apply cal=manifests/main_cal.csv --apply test=manifests/main_test.csv --out-run brightness_baseline
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

CL = ["low", "moderate", "high"]


def feats(rows):
    if "brightness" not in rows[0]:
        raise SystemExit("manifest has no 'brightness' column")
    b = np.array([float(r["brightness"]) for r in rows])
    return np.c_[b, b ** 2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-manifest", required=True); ap.add_argument("--train-labels", required=True)
    ap.add_argument("--apply", action="append", default=[]); ap.add_argument("--out-run", required=True)
    a = ap.parse_args()
    man = list(csv.DictReader(open(a.train_manifest, newline="")))
    lab = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.train_labels, newline=""))}
    rows = [r for r in man if lab.get(r["pilot_id"]) in CL]
    X = feats(rows); y = np.array([CL.index(lab[r["pilot_id"]]) for r in rows])
    sc = StandardScaler().fit(X)
    clf = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(X), y)
    print(f"trained on {len(y)} frames, label counts {np.bincount(y, minlength=3).tolist()}")
    out = Path("outputs") / a.out_run; out.mkdir(parents=True, exist_ok=True)
    for spec in a.apply:
        name, path = spec.split("=", 1)
        rs = list(csv.DictReader(open(path, newline="")))
        pr = clf.predict_proba(sc.transform(feats(rs)))
        P = np.zeros((len(rs), 3))
        for j, c in enumerate(clf.classes_):
            P[:, c] = pr[:, j]
        with open(out / f"{name}_score_risk.jsonl", "w") as fh:
            for r, p in zip(rs, P):
                probs = {c: float(p[j]) for j, c in enumerate(CL)}; probs["cannot_assess"] = 0.0
                fh.write(json.dumps({"id": r["pilot_id"], "task": "risk", "probs": probs, "seconds": 0.0, "model": "brightness"}) + "\n")
        print("wrote", out / f"{name}_score_risk.jsonl", f"({len(rs)} frames)")


if __name__ == "__main__":
    main()
