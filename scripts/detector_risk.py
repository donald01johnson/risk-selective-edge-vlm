#!/usr/bin/env python
"""Detector-based risk scorer, alone or stacked on a VLM probe.

Features come from the saved Grounding DINO detections (pedestrian, cyclist, vehicle, obstacle, traffic light): counts by image
third and distance band, central-band counts, and the nearest, largest and most confident detection per class. The model family
and regularisation are chosen on the training frames only, by leave-one-log-out CV on NLL. Test scores are written only with
--include-test.

python scripts/detector_risk.py --det-dir outputs/detections_base --train-manifest manifests/main_train.csv \
   --train-labels labels/train_final.csv --probe-run outputs/probe_4b_train300 --name stack_4b --apply dev,cal
(--probe-run none gives the detector-only model.)  Writes outputs/<name>/{trainoof,dev,cal,poolcal}_score_risk.jsonl
"""
import argparse, csv, json, os, sys, warnings
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grounding_smoke import x_bin, d_bin

warnings.filterwarnings("ignore")
CL = ["low", "moderate", "high"]
HAZ = ("pedestrian", "cyclist", "vehicle")
XB, DB = ("left", "center", "right"), ("near", "mid", "far")


def feats(rec, thr):
    W, H = rec["W"], rec["H"]
    ds = [d for d in rec["dets"] if d["score"] >= thr]
    f = {}
    for c in HAZ + ("obstacle", "traffic_signal"):
        cs = [d for d in ds if d["canon"] == c]
        info = []
        for d in cs:
            x1, y1, x2, y2 = d["box"]
            info.append((x_bin((x1 + x2) / 2, W), d_bin(y2, H), (x1 + x2) / 2 / W, y2 / H, (x2 - x1) * (y2 - y1) / (W * H), d["score"]))
        f[f"{c}_n"] = len(cs)
        f[f"{c}_central_nm"] = sum(1 for t in info if 0.30 <= t[2] <= 0.70 and t[1] in ("near", "mid"))
        f[f"{c}_max_y2"] = max([t[3] for t in info], default=0.0)
        f[f"{c}_max_area"] = max([t[4] for t in info], default=0.0)
        f[f"{c}_max_score"] = max([t[5] for t in info], default=0.0)
        if c in HAZ:
            for xb in XB:
                for db in DB:
                    f[f"{c}_{xb}_{db}"] = sum(1 for t in info if t[0] == xb and t[1] == db)
    return f


def load_det(path, thr):
    out = {}
    for l in open(path):
        if l.strip():
            r = json.loads(l); out[r["id"]] = feats(r, thr)
    return out


def load_scores(path):
    out = {}
    for l in open(path):
        if l.strip():
            r = json.loads(l); v = [r["probs"][c] for c in CL]; s = sum(v)
            out[r["id"]] = [max(x / s, 1e-4) for x in v]
    return out


def make_clf(C):
    try:
        return LogisticRegression(alpha=1.0 / C, max_iter=3000)
    except TypeError:
        return LogisticRegression(C=C, max_iter=3000)


def full_proba(clf, X):
    pr = clf.predict_proba(X); P = np.zeros((len(X), 3))
    for j, c in enumerate(clf.classes_):
        P[:, int(c)] = pr[:, j]
    return P


def fit_predict(spec, Xtr, ytr, Xte):
    kind, C = spec
    if kind == "lr":
        sc = StandardScaler().fit(Xtr)
        return full_proba(make_clf(C).fit(sc.transform(Xtr), ytr), sc.transform(Xte))
    clf = HistGradientBoostingClassifier(max_depth=2, learning_rate=0.05, max_iter=150, l2_regularization=1.0, random_state=0)
    return full_proba(clf.fit(Xtr, ytr), Xte)


def nll(P, y):
    return -np.mean(np.log(np.clip(P[np.arange(len(y)), y], 1e-6, 1)))


def wkappa(y, p, k=3):
    n = len(y); do = np.abs(y - p).sum() / (n * (k - 1))
    py = np.bincount(y, minlength=k) / n; pp = np.bincount(p, minlength=k) / n
    de = sum(py[i] * pp[j] * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def write(path, ids, P, tag):
    with open(path, "w") as fh:
        for i, p in zip(ids, P):
            pr = {c: float(p[j]) for j, c in enumerate(CL)}; pr["cannot_assess"] = 0.0
            fh.write(json.dumps({"id": i, "task": "risk", "probs": pr, "seconds": 0.0, "model": tag}) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--det-dir", required=True); ap.add_argument("--train-manifest", required=True)
    ap.add_argument("--train-labels", required=True); ap.add_argument("--probe-run", default="none")
    ap.add_argument("--name", required=True); ap.add_argument("--apply", default="dev,cal")
    ap.add_argument("--include-test", action="store_true"); ap.add_argument("--det-thr", type=float, default=0.30)
    a = ap.parse_args()
    use_probe = a.probe_run != "none"
    names = [s for s in a.apply.split(",") if s]
    if a.include_test:
        names.append("test")
    man = {r["pilot_id"]: r for r in csv.DictReader(open(a.train_manifest, newline=""))}
    lab = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.train_labels, newline=""))}
    Ftr = load_det(os.path.join(a.det_dir, "train.jsonl"), a.det_thr)
    ids = [i for i in Ftr if lab.get(i) in CL and i in man]
    keys = sorted(Ftr[ids[0]])
    y = np.array([CL.index(lab[i]) for i in ids]); groups = np.array([man[i]["log_id"] for i in ids])

    def build(F, P, idx):
        X = np.array([[np.log1p(F[i][k]) if k.endswith(("_n", "_nm")) or ("_near" in k or "_mid" in k or "_far" in k) else F[i][k] for k in keys] for i in idx])
        if P is not None:
            X = np.c_[X, np.log(np.array([P[i] for i in idx]))]
        return X

    Poof = load_scores(os.path.join(a.probe_run, "trainoof_score_risk.jsonl")) if use_probe else None
    Xtr = build(Ftr, Poof, ids)
    print(f"{a.name}: {len(ids)} training frames, {len(set(groups))} logs, {Xtr.shape[1]} features, label counts {np.bincount(y, minlength=3).tolist()}")
    grid = [("lr", 0.01), ("lr", 0.1), ("lr", 1.0), ("gbm", 0)]
    best = None
    print("training-set leave-one-log-out CV (selection by NLL):")
    for spec in grid:
        P = np.zeros((len(y), 3))
        for tr, te in LeaveOneGroupOut().split(Xtr, y, groups):
            P[te] = fit_predict(spec, Xtr[tr], y[tr], Xtr[te])
        n_, k_ = nll(P, y), wkappa(y, P.argmax(1))
        print(f"  {spec[0]:3s} C {spec[1]:<5}: NLL {n_:.3f} | kappa {k_:.3f} | acc {np.mean(P.argmax(1) == y):.3f}")
        if best is None or n_ < best[0]:
            best = (n_, spec, P)
    _, spec, Poof_new = best
    print("chosen on training data only:", spec)
    out = Path("outputs") / a.name; out.mkdir(parents=True, exist_ok=True)
    tag = f"{a.name}:{spec[0]}:{spec[1]}"
    write(out / "trainoof_score_risk.jsonl", ids, Poof_new, tag + ":oof")
    for nm in names:
        F = load_det(os.path.join(a.det_dir, f"{nm}.jsonl"), a.det_thr)
        P = load_scores(os.path.join(a.probe_run, f"{nm}_score_risk.jsonl")) if use_probe else None
        tid = [i for i in F if (P is None or i in P)]
        Pn = fit_predict(spec, Xtr, y, build(F, P, tid))
        write(out / f"{nm}_score_risk.jsonl", tid, Pn, tag)
        print("wrote", out / f"{nm}_score_risk.jsonl", f"({len(tid)} frames)")
    if "cal" in names:
        with open(out / "poolcal_score_risk.jsonl", "w") as fh:
            fh.write(open(out / "cal_score_risk.jsonl").read()); fh.write(open(out / "trainoof_score_risk.jsonl").read())
        print("wrote", out / "poolcal_score_risk.jsonl", "(calibration + cross-fitted training frames)")


if __name__ == "__main__":
    main()
