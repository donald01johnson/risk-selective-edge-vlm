#!/usr/bin/env python
"""High-risk alert policy: raise an alert whenever 'high' is in the class-conditional conformal prediction set.

The threshold on p(high) is calibrated on frames whose true label is high, so (under exchangeability) the share of
true-high frames that raise an alert is at least 1 - alpha. The price is false alerts on other frames; this script
reports both, next to two naive rules (high is the top class; p(high) >= 0.5).

python scripts/high_alert_eval.py --cal-scores A.jsonl --cal-labels labels/cal_final.csv --scores B.jsonl --labels labels/dev_final.csv
"""
import argparse, csv, json, math

CL = ["low", "moderate", "high"]


def load(sp, lp):
    sc = {}
    for l in open(sp):
        if l.strip():
            r = json.loads(l); sc[r["id"]] = r["probs"]
    truth = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(lp, newline=""))}
    ids = [i for i in sc if i in truth and truth[i] in CL]
    ph, top, y = [], [], []
    for i in ids:
        v = [sc[i][c] for c in CL]; s = sum(v)
        ph.append(v[2] / s); top.append(max(range(3), key=lambda j: v[j]) == 2); y.append(truth[i] == "high")
    return ph, top, y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cal-scores", required=True); ap.add_argument("--cal-labels", required=True)
    ap.add_argument("--scores", required=True); ap.add_argument("--labels", required=True)
    ap.add_argument("--alphas", default="0.05,0.1,0.2")
    a = ap.parse_args()
    pc, _, yc = load(a.cal_scores, a.cal_labels)
    pe, tope, ye = load(a.scores, a.labels)
    hi_scores = sorted(1 - p for p, y in zip(pc, yc) if y)
    n = len(hi_scores)
    nh, nn = sum(ye), len(ye) - sum(ye)
    print(f"calibration: {len(pc)} frames, {n} high | evaluation: {len(pe)} frames, {nh} high")

    def rep(name, alert):
        tp = sum(1 for al, y in zip(alert, ye) if al and y)
        fp = sum(1 for al, y in zip(alert, ye) if al and not y)
        print(f"  {name:30s} alerts {sum(alert):3d} ({sum(alert)/len(ye):.2f}) | high caught {tp}/{nh} (recall {tp/max(nh,1):.2f}) "
              f"| false alerts {fp}/{nn} ({fp/max(nn,1):.2f}) | alert precision {tp/max(tp+fp,1):.2f}")

    for alpha in [float(x) for x in a.alphas.split(",")]:
        k = math.ceil((n + 1) * (1 - alpha))
        q = float("inf") if k > n else hi_scores[k - 1]
        t = 1 - q
        print(f"\nalpha = {alpha}: calibrated alert threshold p(high) >= {max(t, 0):.3f} (target recall {1-alpha:.2f})")
        rep("conformal alert", [1 - p <= q for p in pe])
    print("\nnaive rules")
    rep("p(high) >= 0.5", [p >= 0.5 for p in pe])
    rep("high is the top class", tope)


if __name__ == "__main__":
    main()
