#!/usr/bin/env python
"""Two-stage risk-selective policy (defined before any test frame is scored).

Stage 1  high-risk alert: alert (escalate) when p(high) >= t, where t is calibrated on the calibration frames whose true
         label is high, so that at least 1 - alpha_h of true-high frames raise an alert (class-conditional conformal).
Stage 2  for frames without an alert: conformal set over {low, moderate}, calibrated on non-alert calibration frames
         whose true label is low or moderate (marginal threshold, alpha_m). Answer if the set is one level, else abstain.

Reports escalation, abstention and answer rates, accuracy on answered frames, what happens to true-high frames, and a
confidence-threshold baseline with the same non-answer rate on the calibration set.

python scripts/two_stage_eval.py --cal-scores A.jsonl --cal-labels labels/poolcal_labels.csv --scores B.jsonl --labels labels/dev_final.csv
"""
import argparse, csv, json, math

CL = ["low", "moderate", "high"]


def load(sp, lp):
    sc = {}
    for l in open(sp):
        if l.strip():
            r = json.loads(l); sc[r["id"]] = r["probs"]
    truth = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(lp, newline=""))}
    P, Y = [], []
    for i in sc:
        if i in truth and truth[i] in CL:
            v = [sc[i][c] for c in CL]; s = sum(v)
            P.append([x / s for x in v]); Y.append(CL.index(truth[i]))
    return P, Y


def qhat(scores, alpha):
    n = len(scores); k = math.ceil((n + 1) * (1 - alpha))
    return float("inf") if (n == 0 or k > n) else sorted(scores)[k - 1]


def auroc(pos, neg):
    if not pos or not neg:
        return float("nan")
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    ranks, i = {}, 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1
        i = j + 1
    rp = sum(ranks[k] for k, (_, lab) in enumerate(allv) if lab == 1)
    return (rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def fit(Pc, Yc, ah, am):
    t = 1 - qhat([1 - p[2] for p, y in zip(Pc, Yc) if y == 2], ah)
    non = [(p, y) for p, y in zip(Pc, Yc) if p[2] < t and y in (0, 1)]
    qm = qhat([1 - p[y] / (p[0] + p[1]) for p, y in non], am)
    return t, qm, len(non)


def decide(p, t, qm):
    if p[2] >= t:
        return "escalate", None
    r = [p[0] / (p[0] + p[1]), p[1] / (p[0] + p[1])]
    S = [j for j in (0, 1) if 1 - r[j] <= qm]
    return ("answer", S[0]) if len(S) == 1 else ("abstain", None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cal-scores", required=True); ap.add_argument("--cal-labels", required=True)
    ap.add_argument("--scores", required=True); ap.add_argument("--labels", required=True)
    ap.add_argument("--alpha-h", default="0.1,0.2"); ap.add_argument("--alpha-m", default="0.1,0.2")
    a = ap.parse_args()
    Pc, Yc = load(a.cal_scores, a.cal_labels)
    Pe, Ye = load(a.scores, a.labels)
    nh = sum(y == 2 for y in Ye)
    print(f"calibration {len(Yc)} frames ({sum(y == 2 for y in Yc)} high) | evaluation {len(Ye)} frames ({nh} high)")
    print(f"AUROC of p(high) for high vs not-high: evaluation {auroc([p[2] for p, y in zip(Pe, Ye) if y == 2], [p[2] for p, y in zip(Pe, Ye) if y != 2]):.3f}"
          f" | calibration {auroc([p[2] for p, y in zip(Pc, Yc) if y == 2], [p[2] for p, y in zip(Pc, Yc) if y != 2]):.3f}")
    argmax = lambda p: max(range(3), key=lambda j: p[j])
    acc_all = sum(argmax(p) == y for p, y in zip(Pe, Ye)) / len(Ye)
    hi_all = [argmax(p) for p, y in zip(Pe, Ye) if y == 2]
    print(f"always answer: accuracy {acc_all:.3f} | true-high answered correctly {sum(h == 2 for h in hi_all)}, silent miss {sum(h != 2 for h in hi_all)} of {nh}")
    for ah in [float(x) for x in a.alpha_h.split(",")]:
        for am in [float(x) for x in a.alpha_m.split(",")]:
            t, qm, nn = fit(Pc, Yc, ah, am)
            out = [decide(p, t, qm) for p in Pe]
            esc = sum(d == "escalate" for d, _ in out); ab = sum(d == "abstain" for d, _ in out)
            ans = [(y, s) for (d, s), y in zip(out, Ye) if d == "answer"]
            acc = sum(y == s for y, s in ans) / len(ans) if ans else float("nan")
            hi = [d for (d, _), y in zip(out, Ye) if y == 2]
            n = len(Ye)
            print(f"\nalpha_h {ah} (alert if p(high) >= {max(t, 0):.3f}), alpha_m {am} (set threshold from {nn} non-alert calibration frames)")
            print(f"  escalate {esc/n:.2f} | abstain {ab/n:.2f} | answer {len(ans)/n:.2f} | accuracy on answered {acc:.3f}")
            print(f"  true-high frames: escalated {hi.count('escalate')}, abstained {hi.count('abstain')}, answered as low/moderate (silent miss) {hi.count('answer')} of {nh}")
            cal_non = sum(decide(p, t, qm)[0] != "answer" for p in Pc) / len(Pc)
            conf = sorted(max(p) for p in Pc); k = int(round(cal_non * len(conf)))
            tau = conf[min(k, len(conf) - 1)] if k > 0 else 0.0
            ansb = [(y, argmax(p)) for p, y in zip(Pe, Ye) if max(p) >= tau]
            hib = [(y, argmax(p)) for p, y in zip(Pe, Ye) if y == 2]
            sil = sum(1 for p, y in zip(Pe, Ye) if y == 2 and max(p) >= tau and argmax(p) != 2)
            print(f"  confidence-threshold baseline at the same non-answer rate on calibration (tau {tau:.3f}): answer {len(ansb)/n:.2f} | "
                  f"accuracy on answered {(sum(y == s for y, s in ansb)/len(ansb)) if ansb else float('nan'):.3f} | silent high misses {sil} of {nh}")


if __name__ == "__main__":
    main()
