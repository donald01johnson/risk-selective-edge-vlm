#!/usr/bin/env python
"""Leave-one-log-out linear probe on frozen VLM features; writes out-of-fold probabilities in the
score_risk.jsonl format so that eval_scores.py can score them.

python scripts/probe_cv.py --features outputs/dev_2b_rubric/features_risk.npz --labels labels/dev_final.csv \
   --manifest manifests/main_dev.csv --layer last --C 0.01 --out-run dev_2b_probe_cv
The main setting (layer last, C 0.01) is fixed in advance; the grid printed afterwards is sensitivity only.
"""
import argparse, csv, json, os, warnings
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=FutureWarning)
CL = ["low", "moderate", "high"]


def make_clf(C):
    """scikit-learn 1.10 renamed C to alpha (alpha = 1/C); older versions only know C."""
    try:
        return LogisticRegression(alpha=1.0 / C, max_iter=3000)
    except TypeError:
        return LogisticRegression(C=C, max_iter=3000)


def wkappa(y, p, k=3):
    n = len(y)
    do = np.abs(np.array(y) - np.array(p)).sum() / (n * (k - 1))
    py = np.bincount(y, minlength=k) / n; pp = np.bincount(p, minlength=k) / n
    de = sum(py[i] * pp[j] * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def oof(X, y, groups, C):
    P = np.zeros((len(y), 3))
    for tr, te in LeaveOneGroupOut().split(X, y, groups):
        sc = StandardScaler().fit(X[tr])
        clf = make_clf(C).fit(sc.transform(X[tr]), y[tr])
        pr = clf.predict_proba(sc.transform(X[te]))
        for j, c in enumerate(clf.classes_):
            P[te, c] = pr[:, j]
    return P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--layer", choices=["last", "d75", "d50"], default="last")
    ap.add_argument("--C", type=float, default=0.01)
    ap.add_argument("--out-run", required=True)
    a = ap.parse_args()

    z = np.load(a.features, allow_pickle=True)
    ids = [str(i) for i in z["ids"]]
    truth = {r["pilot_id"]: r for r in csv.DictReader(open(a.labels, newline=""))}
    man = {r["pilot_id"]: r for r in csv.DictReader(open(a.manifest, newline=""))}
    keep = [k for k, i in enumerate(ids) if i in truth and truth[i]["label"] in CL]
    y = np.array([CL.index(truth[ids[k]]["label"]) for k in keep])
    groups = np.array([man[ids[k]]["log_id"] for k in keep])
    print(f"{len(keep)} frames, {len(set(groups))} logs, label counts {np.bincount(y, minlength=3).tolist()}")

    P = oof(z[a.layer][keep], y, groups, a.C)
    outdir = Path("outputs") / a.out_run
    outdir.mkdir(parents=True, exist_ok=True)
    with open(outdir / "score_risk.jsonl", "w") as fh:
        for t, k in enumerate(keep):
            probs = {c: float(P[t, j]) for j, c in enumerate(CL)}
            probs["cannot_assess"] = 0.0
            fh.write(json.dumps({"id": ids[k], "task": "risk", "probs": probs, "seconds": 0.0,
                                 "model": f"probe:{a.layer}:C={a.C}"}) + "\n")
    print("main setting:", a.layer, "C =", a.C, "-> wrote", outdir / "score_risk.jsonl")

    print("\nsensitivity (out-of-fold weighted kappa / accuracy / NLL):")
    for layer in ("last", "d75", "d50"):
        for C in (0.001, 0.01, 0.1):
            Pq = oof(z[layer][keep], y, groups, C)
            pq = Pq.argmax(1)
            nll = -np.mean(np.log(np.clip(Pq[np.arange(len(y)), y], 1e-6, 1)))
            print(f"  layer {layer:4s} C {C:<6}: kappa {wkappa(y, pq):.3f} | acc {np.mean(pq == y):.3f} | NLL {nll:.3f}")


if __name__ == "__main__":
    main()
