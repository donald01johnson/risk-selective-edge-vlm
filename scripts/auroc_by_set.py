#!/usr/bin/env python
"""Compare how well each scorer ranks and classifies in each data set (training cross-fit, calibration, dev, test).

For every scorer folder and set: number of frames and highs, AUROC of p(high), weighted kappa, accuracy, and the share of frames
that would have to be flagged to catch 90% of the true highs (an oracle, using that set's own labels).

python scripts/auroc_by_set.py --scorer probe_2b=outputs/probe_2b_train300 --scorer stack_2b=outputs/stack_2b --labels-dir labels
"""
import argparse, csv, json, os
import numpy as np
from scipy.stats import rankdata

CL = ["low", "moderate", "high"]
SETS = [("train(oof)", "trainoof_score_risk.jsonl", "train_final.csv"), ("cal", "cal_score_risk.jsonl", "cal_final.csv"),
        ("dev", "dev_score_risk.jsonl", "dev_final.csv"), ("test", "test_score_risk.jsonl", "test_final.csv")]


def wkappa(y, p, k=3):
    n = len(y); do = np.abs(y - p).sum() / (n * (k - 1))
    py = np.bincount(y, minlength=k) / n; pp = np.bincount(p, minlength=k) / n
    de = sum(py[i] * pp[j] * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def auroc(s, pos):
    n1 = int(pos.sum()); n0 = len(pos) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return (r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scorer", action="append", required=True); ap.add_argument("--labels-dir", default="labels")
    a = ap.parse_args()
    print(f"{'scorer':10s} {'set':10s} {'n':>4s} {'high':>4s} {'AUROC':>6s} {'kappa':>6s} {'acc':>5s} {'alert rate for 90% of highs':>28s}")
    for spec in a.scorer:
        name, d = spec.split("=", 1)
        for sname, sf, lf in SETS:
            p = os.path.join(d, sf)
            if not os.path.exists(p):
                continue
            lab = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(os.path.join(a.labels_dir, lf), newline=""))}
            ids, P = [], []
            for l in open(p):
                if l.strip():
                    r = json.loads(l)
                    if lab.get(r["id"]) in CL:
                        v = [r["probs"][c] for c in CL]; s = sum(v); ids.append(r["id"]); P.append([x / s for x in v])
            P = np.array(P); y = np.array([CL.index(lab[i]) for i in ids]); hi = y == 2
            k = int(np.ceil(0.9 * hi.sum())); order = np.argsort(-P[:, 2])
            caught = np.cumsum(hi[order]); n_alert = int(np.argmax(caught >= k)) + 1
            print(f"{name:10s} {sname:10s} {len(y):4d} {int(hi.sum()):4d} {auroc(P[:, 2], hi):6.3f} {wkappa(y, P.argmax(1)):6.3f} "
                  f"{np.mean(P.argmax(1) == y):5.3f} {n_alert / len(y):28.2f}")


if __name__ == "__main__":
    main()
