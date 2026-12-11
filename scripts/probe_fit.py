#!/usr/bin/env python
"""Train a linear probe on labelled training frames and score other sets (dev, cal, test).

Layer and regularisation are chosen on the TRAINING set only, by leave-one-log-out cross-validation,
using negative log-likelihood (a proper scoring rule). The chosen probe is refit on all training frames
and applied to each --apply set. Nothing from dev, cal or test is used to choose anything.
Also writes the cross-fitted (leave-one-log-out) scores of the training frames themselves
(trainoof_score_risk.jsonl), which can enlarge a calibration set.

python scripts/probe_fit.py --train-features outputs/train_2b/features_risk.npz --train-labels labels/train_final.csv \
   --train-manifest manifests/main_train.csv --apply dev=outputs/dev_2b_rubric/features_risk.npz --out-run probe_2b_train300
"""
import argparse, csv, json, warnings
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=FutureWarning)
CL = ["low", "moderate", "high"]
LAYERS = ["last", "d75", "d50"]
CS = [0.001, 0.01, 0.1]


def make_clf(C):
    try:
        return LogisticRegression(alpha=1.0 / C, max_iter=3000)
    except TypeError:
        return LogisticRegression(C=C, max_iter=3000)


def full_proba(clf, X):
    pr = clf.predict_proba(X)
    P = np.zeros((len(X), 3))
    for j, c in enumerate(clf.classes_):
        P[:, c] = pr[:, j]
    return P


def cv_nll(X, y, groups, C):
    P = np.zeros((len(y), 3))
    for tr, te in LeaveOneGroupOut().split(X, y, groups):
        sc = StandardScaler().fit(X[tr])
        P[te] = full_proba(make_clf(C).fit(sc.transform(X[tr]), y[tr]), sc.transform(X[te]))
    return -np.mean(np.log(np.clip(P[np.arange(len(y)), y], 1e-6, 1))), P


def wkappa(y, p, k=3):
    n = len(y)
    do = np.abs(np.array(y) - np.array(p)).sum() / (n * (k - 1))
    py = np.bincount(y, minlength=k) / n; pp = np.bincount(p, minlength=k) / n
    de = sum(py[i] * pp[j] * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def write_scores(path, ids, P, tag):
    with open(path, "w") as fh:
        for i, p in zip(ids, P):
            probs = {c: float(p[j]) for j, c in enumerate(CL)}
            probs["cannot_assess"] = 0.0
            fh.write(json.dumps({"id": i, "task": "risk", "probs": probs, "seconds": 0.0, "model": tag}) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-features", required=True)
    ap.add_argument("--train-labels", required=True)
    ap.add_argument("--train-manifest", required=True)
    ap.add_argument("--apply", action="append", default=[], help="name=features.npz")
    ap.add_argument("--out-run", required=True)
    a = ap.parse_args()

    z = np.load(a.train_features, allow_pickle=True)
    ids = [str(i) for i in z["ids"]]
    truth = {r["pilot_id"]: r for r in csv.DictReader(open(a.train_labels, newline=""))}
    man = {r["pilot_id"]: r for r in csv.DictReader(open(a.train_manifest, newline=""))}
    keep = [k for k, i in enumerate(ids) if i in truth and truth[i]["label"] in CL]
    y = np.array([CL.index(truth[ids[k]]["label"]) for k in keep])
    groups = np.array([man[ids[k]]["log_id"] for k in keep])
    print(f"train: {len(keep)} frames, {len(set(groups))} logs, label counts {np.bincount(y, minlength=3).tolist()}")

    best = None
    print("training-set leave-one-log-out CV (selection by NLL):")
    for layer in LAYERS:
        for C in CS:
            nll, P = cv_nll(z[layer][keep], y, groups, C)
            print(f"  layer {layer:4s} C {C:<6}: NLL {nll:.3f} | kappa {wkappa(y, P.argmax(1)):.3f} | acc {np.mean(P.argmax(1) == y):.3f}")
            if best is None or nll < best[0]:
                best = (nll, layer, C, P)
    _, layer, C, Poof = best
    tag = f"probe:{layer}:C={C}:train={len(keep)}"
    print(f"chosen on training data only: layer {layer}, C {C}")
    sc = StandardScaler().fit(z[layer][keep])
    clf = make_clf(C).fit(sc.transform(z[layer][keep]), y)

    outdir = Path("outputs") / a.out_run
    outdir.mkdir(parents=True, exist_ok=True)
    write_scores(outdir / "trainoof_score_risk.jsonl", [ids[k] for k in keep], Poof, tag + ":oof")
    print("wrote", outdir / "trainoof_score_risk.jsonl", f"({len(keep)} cross-fitted training frames)")
    for spec in a.apply:
        name, path = spec.split("=", 1)
        t = np.load(path, allow_pickle=True)
        tids = [str(i) for i in t["ids"]]
        P = full_proba(clf, sc.transform(t[layer]))
        write_scores(outdir / f"{name}_score_risk.jsonl", tids, P, tag)
        print("wrote", outdir / f"{name}_score_risk.jsonl", f"({len(tids)} frames)")


if __name__ == "__main__":
    main()
