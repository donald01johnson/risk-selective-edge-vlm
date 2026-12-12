#!/usr/bin/env python
"""Bootstrap by drive log (resample whole logs) for accuracy, weighted kappa and AUROC of p(high), with paired differences.

python scripts/cluster_bootstrap.py --labels labels/test_final.csv --manifest manifests/main_test.csv \
   --score a=path.jsonl --score b=path2.jsonl --diff a-b --boot 4000 --seed 1
"""
import argparse, csv, json
import numpy as np
from scipy.stats import rankdata

CL = ["low", "moderate", "high"]


def wkappa(y, p, k=3):
    n = len(y)
    if n == 0:
        return float("nan")
    do = np.abs(y - p).sum() / (n * (k - 1))
    py = np.bincount(y, minlength=k) / n; pp = np.bincount(p, minlength=k) / n
    de = sum(py[i] * pp[j] * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def auroc(score, pos):
    n1 = int(pos.sum()); n0 = len(pos) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(score)
    return (r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def metrics(P, y, idx):
    yy, PP = y[idx], P[idx]
    pred = PP.argmax(1)
    return np.array([np.mean(pred == yy), wkappa(yy, pred), auroc(PP[:, 2], yy == 2)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True); ap.add_argument("--manifest", required=True)
    ap.add_argument("--score", action="append", required=True, help="name=path")
    ap.add_argument("--diff", action="append", default=[], help="a-b")
    ap.add_argument("--boot", type=int, default=4000); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--where", default="", help="manifest column=value[,value] to restrict the frames, e.g. brightness_tertile=0,1")
    a = ap.parse_args()
    lab = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.labels, newline=""))}
    mrows = list(csv.DictReader(open(a.manifest, newline="")))
    logs = {r["pilot_id"]: r["log_id"] for r in mrows}
    if a.where:
        col, vals = a.where.split("=", 1); vals = set(vals.split(","))
        keep = {r["pilot_id"] for r in mrows if r[col] in vals}
        lab = {i: v for i, v in lab.items() if i in keep}
    S = {}
    for spec in a.score:
        name, path = spec.split("=", 1)
        d = {}
        for l in open(path):
            if l.strip():
                r = json.loads(l); v = [r["probs"][c] for c in CL]; s = sum(v)
                d[r["id"]] = [x / s for x in v]
        S[name] = d
    ids = sorted(i for i in lab if lab[i] in CL and all(i in d for d in S.values()) and i in logs)
    y = np.array([CL.index(lab[i]) for i in ids]); lg = np.array([logs[i] for i in ids])
    P = {n: np.array([d[i] for i in ids]) for n, d in S.items()}
    ulogs = sorted(set(lg)); by = {u: np.where(lg == u)[0] for u in ulogs}
    print(f"{len(ids)} frames ({int((y == 2).sum())} high) in {len(ulogs)} logs; {a.boot} bootstrap draws over logs"
          + (f"; restricted to {a.where}" if a.where else ""))
    rng = np.random.default_rng(a.seed)
    names = list(P)
    pt = {n: metrics(P[n], y, np.arange(len(y))) for n in names}
    draws = {n: [] for n in names}
    for _ in range(a.boot):
        pick = rng.choice(len(ulogs), size=len(ulogs), replace=True)
        idx = np.concatenate([by[ulogs[k]] for k in pick])
        for n in names:
            draws[n].append(metrics(P[n], y, idx))
    D = {n: np.array(v) for n, v in draws.items()}
    ci = lambda x: np.nanpercentile(x, [2.5, 97.5])
    print(f"\n{'model':8s} | {'accuracy':^26s} | {'weighted kappa':^26s} | {'AUROC p(high)':^26s}")
    for n in names:
        cells = []
        for j in range(3):
            lo, hi = ci(D[n][:, j]); cells.append(f"{pt[n][j]:.3f} ({lo:.3f} to {hi:.3f})")
        print(f"{n:8s} | " + " | ".join(f"{c:^26s}" for c in cells))
    if a.diff:
        print("\npaired differences (first minus second), 95% interval over logs")
        for spec in a.diff:
            x, z = spec.split("-", 1)
            out = []
            for j, m in enumerate(["accuracy", "kappa", "AUROC"]):
                dd = D[x][:, j] - D[z][:, j]; lo, hi = ci(dd)
                out.append(f"{m} {pt[x][j] - pt[z][j]:+.3f} ({lo:+.3f} to {hi:+.3f})")
            print(f"  {x} - {z}: " + " | ".join(out))


if __name__ == "__main__":
    main()
