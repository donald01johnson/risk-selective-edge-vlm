#!/usr/bin/env python
"""Evaluate score_<task>.jsonl against final human labels.

python scripts/eval_scores.py --scores outputs/qwen3vl2b_rubric/score_risk.jsonl --labels labels/dev_final.csv --task risk
"""
import argparse, collections, csv, json, math, random

L3 = ["low", "moderate", "high"]
V4 = ["none", "slight", "clear", "severe"]


def wkappa(pairs, k):
    n = len(pairs)
    if n == 0:
        return float("nan")
    do = sum(abs(a - b) for a, b in pairs) / (n * (k - 1))
    pa = collections.Counter(a for a, _ in pairs); pb = collections.Counter(b for _, b in pairs)
    de = sum((pa[i] / n) * (pb[j] / n) * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def ci(vals):
    vals = sorted(v for v in vals if v == v)
    return (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]) if vals else (float("nan"),) * 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--task", choices=["risk", "visibility"], default="risk")
    ap.add_argument("--out-preds")
    a = ap.parse_args()
    scores = {}
    for l in open(a.scores):
        if l.strip():
            r = json.loads(l); scores[r["id"]] = r
    truth = {r["pilot_id"]: r for r in csv.DictReader(open(a.labels, newline=""))}
    classes = L3 if a.task == "risk" else V4[:3]
    key = "label" if a.task == "risk" else "visibility"
    ids = [i for i in scores if i in truth and truth[i][key] in classes]
    n = len(ids)
    print(f"{a.scores}: {n} scored frames with a {'/'.join(classes)} truth label "
          f"({sum(1 for i in scores if i in truth and truth[i][key] not in classes)} other-truth frames excluded)")
    y, p, P = [], [], []
    for i in ids:
        pr = scores[i]["probs"]
        v = [pr[c] for c in classes]; s = sum(v); v = [x / s for x in v]
        P.append(v); p.append(max(range(len(classes)), key=lambda j: v[j])); y.append(classes.index(truth[i][key]))
    acc = sum(1 for a_, b_ in zip(y, p) if a_ == b_) / n
    maj = collections.Counter(y).most_common(1)[0][1] / n
    kap = wkappa(list(zip(y, p)), len(classes))
    mae = sum(abs(a_ - b_) for a_, b_ in zip(y, p)) / n
    nll = -sum(math.log(max(P[t][y[t]], 1e-6)) for t in range(n)) / n
    brier = sum(sum((P[t][j] - (j == y[t])) ** 2 for j in range(len(classes))) for t in range(n)) / n
    bins = [[] for _ in range(10)]
    for t in range(n):
        c = max(P[t]); bins[min(int(c * 10), 9)].append((c, p[t] == y[t]))
    ece = sum(len(b) / n * abs(sum(c for c, _ in b) / len(b) - sum(o for _, o in b) / len(b)) for b in bins if b)
    rng = random.Random(0); ks, ac = [], []
    for _ in range(1000):
        s = [rng.randrange(n) for _ in range(n)]
        ks.append(wkappa([(y[t], p[t]) for t in s], len(classes))); ac.append(sum(y[t] == p[t] for t in s) / n)
    kl, kh = ci(ks); al, ah = ci(ac)
    print(f"accuracy {acc:.3f} (95% {al:.3f}-{ah:.3f}) | majority-class baseline {maj:.3f}")
    print(f"linearly weighted kappa {kap:.3f} (95% {kl:.3f}-{kh:.3f}) | ordinal MAE {mae:.3f}")
    print(f"NLL {nll:.3f} | Brier {brier:.3f} | ECE {ece:.3f}")
    cm = [[0] * len(classes) for _ in classes]
    for a_, b_ in zip(y, p):
        cm[a_][b_] += 1
    print("confusion (rows truth, cols prediction):", classes)
    for j, c in enumerate(classes):
        tp = cm[j][j]; rec = tp / max(sum(cm[j]), 1); prec = tp / max(sum(cm[k][j] for k in range(len(classes))), 1)
        print(f"  {c:9s}", cm[j], f"recall {rec:.2f} precision {prec:.2f}")
    f1 = []
    for j in range(len(classes)):
        tp = cm[j][j]; rec = tp / max(sum(cm[j]), 1); prec = tp / max(sum(cm[k][j] for k in range(len(classes))), 1)
        f1.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    print(f"macro-F1 {sum(f1)/len(f1):.3f} | prediction mix {dict(collections.Counter(classes[j] for j in p))}")
    if a.task == "risk":
        ca = sum(1 for i in ids if scores[i]["probs"].get("cannot_assess", 0) >= max(scores[i]["probs"].values()))
        print(f"frames where cannot_assess has the highest probability: {ca}")
        by = collections.defaultdict(list)
        for t, i in enumerate(ids):
            by[truth[i]["visibility"]].append(y[t] == p[t])
        print("accuracy by human visibility grade:", {k: f"{sum(v)/len(v):.2f} (n={len(v)})" for k, v in sorted(by.items())})
        byg = collections.defaultdict(list)
        for t, i in enumerate(ids):
            byg[truth[i]["group"]].append(y[t] == p[t])
        print("accuracy by group:", {k: f"{sum(v)/len(v):.2f} (n={len(v)})" for k, v in sorted(byg.items())})
    secs = sorted(scores[i]["seconds"] for i in ids)
    print(f"latency per frame (all option orders): median {secs[len(secs)//2]:.2f}s")
    if a.out_preds:
        with open(a.out_preds, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["id", "truth", "pred"] + [f"p_{c}" for c in classes])
            for t, i in enumerate(ids):
                w.writerow([i, classes[y[t]], classes[p[t]]] + [f"{v:.4f}" for v in P[t]])
        print("predictions ->", a.out_preds)


if __name__ == "__main__":
    main()
