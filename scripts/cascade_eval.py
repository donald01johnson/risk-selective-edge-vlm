#!/usr/bin/env python
"""Edge cascade for the high-risk alert: a small model screens every frame, a larger model re-scores only the alerts.

Stage A (small model): alert when p_A(high) >= t_A, calibrated on true-high calibration frames at alpha_A.
Stage B (large model): applied only to alerted frames; final alert when p_B(high) >= t_B, calibrated on the true-high
calibration frames that stage A alerted, at alpha_B. Nominal recall on highs is at least (1 - alpha_A)(1 - alpha_B).
Reports the final alert rate, high recall, false-alert rate, precision and the share of frames the large model must
process, next to single-model alerts at the same nominal recall.

python scripts/cascade_eval.py --small-cal A_cal.jsonl --large-cal B_cal.jsonl --cal-labels labels/poolcal_labels.csv \
   --small A_dev.jsonl --large B_dev.jsonl --labels labels/dev_final.csv
"""
import argparse, csv, json, math

CL = ["low", "moderate", "high"]


def load(path):
    out = {}
    for l in open(path):
        if l.strip():
            r = json.loads(l); v = [r["probs"][c] for c in CL]; out[r["id"]] = v[2] / sum(v)
    return out


def qhat(scores, alpha):
    n = len(scores); k = math.ceil((n + 1) * (1 - alpha))
    return float("inf") if (n == 0 or k > n) else sorted(scores)[k - 1]


def main():
    ap = argparse.ArgumentParser()
    for k in ("small-cal", "large-cal", "cal-labels", "small", "large", "labels"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--pairs", default="0.05:0.05,0.1:0.1,0.1:0.05")
    a = ap.parse_args()
    sc, lc, s, l = load(a.small_cal), load(a.large_cal), load(a.small), load(a.large)
    ct = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.cal_labels, newline=""))}
    et = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.labels, newline=""))}
    cids = [i for i in sc if i in lc and ct.get(i) in CL]
    eids = [i for i in s if i in l and et.get(i) in CL]
    yh = {i: et[i] == "high" for i in eids}
    nh = sum(yh.values()); nn = len(eids) - nh
    print(f"calibration {len(cids)} frames ({sum(ct[i]=='high' for i in cids)} high) | evaluation {len(eids)} frames ({nh} high)")

    def rep(name, alert, large_share=None):
        tp = sum(1 for i in eids if alert[i] and yh[i]); fp = sum(1 for i in eids if alert[i] and not yh[i]); n = sum(alert.values())
        extra = f" | large model runs on {large_share:.2f} of frames" if large_share is not None else ""
        print(f"  {name:34s} alert rate {n/len(eids):.2f} | high caught {tp}/{nh} | false alerts {fp}/{nn} ({fp/max(nn,1):.2f}) | precision {tp/max(n,1):.2f}{extra}")

    def single(P, Pcal, alpha):
        q = qhat([1 - Pcal[i] for i in cids if ct[i] == "high"], alpha)
        return {i: 1 - P[i] <= q for i in eids}

    for pair in a.pairs.split(","):
        aA, aB = [float(x) for x in pair.split(":")]
        qA = qhat([1 - sc[i] for i in cids if ct[i] == "high"], aA)
        calA = {i: 1 - sc[i] <= qA for i in cids}
        qB = qhat([1 - lc[i] for i in cids if ct[i] == "high" and calA[i]], aB)
        stageA = {i: 1 - s[i] <= qA for i in eids}
        final = {i: stageA[i] and (1 - l[i] <= qB) for i in eids}
        nominal = (1 - aA) * (1 - aB)
        print(f"\nalpha_A {aA}, alpha_B {aB}: nominal recall >= {nominal:.2f}")
        rep("cascade (small, then large)", final, sum(stageA.values()) / len(eids))
        al = 1 - nominal
        rep(f"small alone, alpha {al:.2f}", single(s, sc, al), 0.0)
        rep(f"large alone, alpha {al:.2f}", single(l, lc, al), 1.0)


if __name__ == "__main__":
    main()
