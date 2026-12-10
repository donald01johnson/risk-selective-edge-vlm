#!/usr/bin/env python
"""Split-conformal prediction sets for the 3-level risk label, with an accept/abstain policy.

Policy: accept the model's answer only when the prediction set is a single level; otherwise abstain.
Methods: LAC (marginal threshold) and class-conditional LAC (one threshold per true class, which gives a
per-class coverage guarantee, including for the high class). Baselines: always answer, and
confidence-threshold abstention at the same abstention rate on the calibration set.

Calibrate on a held-out labelled set (cal), evaluate on another (dev or test):
python scripts/conformal_eval.py --cal-scores outputs/X/score_risk.jsonl --cal-labels labels/cal_final.csv \
   --scores outputs/Y/score_risk.jsonl --labels labels/dev_final.csv --alphas 0.05,0.1,0.2
Code check only (halves of one set, split by log):  add --self-split --manifest manifests/main_dev.csv and omit --cal-*
"""
import argparse, csv, json, math
CL = ["low", "moderate", "high"]


def load(scores_path, labels_path):
    sc = {}
    for l in open(scores_path):
        if l.strip():
            r = json.loads(l); sc[r["id"]] = r["probs"]
    truth = {r["pilot_id"]: r for r in csv.DictReader(open(labels_path, newline=""))}
    ids = [i for i in sc if i in truth and truth[i]["label"] in CL]
    P, Y = [], []
    for i in ids:
        v = [sc[i][c] for c in CL]; s = sum(v)
        P.append([x / s for x in v]); Y.append(CL.index(truth[i]["label"]))
    return ids, P, Y


def qhat(scores, alpha):
    n = len(scores)
    k = math.ceil((n + 1) * (1 - alpha))
    return float("inf") if (n == 0 or k > n) else sorted(scores)[k - 1]


def fit(P, Y, alpha):
    marg = qhat([1 - P[i][Y[i]] for i in range(len(Y))], alpha)
    cond = [qhat([1 - P[i][c] for i in range(len(Y)) if Y[i] == c], alpha) for c in range(3)]
    return marg, cond


def sets_of(P, marg=None, cond=None):
    out = []
    for p in P:
        if cond is None:
            out.append({j for j in range(3) if 1 - p[j] <= marg})
        else:
            out.append({j for j in range(3) if 1 - p[j] <= cond[j]})
    return out


def outcome(S, y):
    if len(S) == 1:
        return "correct" if y in S else "wrong"
    return "abstain"


def report(name, S, Y, P=None):
    n = len(Y)
    cov = sum(y in s for s, y in zip(S, Y)) / n
    sizes = {k: sum(len(s) == k for s in S) for k in range(4)}
    out = [outcome(s, y) for s, y in zip(S, Y)]
    acc_n = sum(o != "abstain" for o in out)
    sel = sum(o == "correct" for o in out) / acc_n if acc_n else float("nan")
    hi = [o for o, y in zip(out, Y) if y == 2]
    per = [sum(c in s_ for s_, y2 in zip(S, Y) if y2 == c) / max(sum(y2 == c for y2 in Y), 1) for c in range(3)]
    print(f"  {name:28s} coverage {cov:.3f} (low {per[0]:.2f} mod {per[1]:.2f} high {per[2]:.2f}) | "
          f"set sizes {sizes} | accepted {acc_n/n:.2f} | accuracy on accepted {sel:.3f} | "
          f"true-high: correct {hi.count('correct')} wrong {hi.count('wrong')} abstain {hi.count('abstain')} of {len(hi)}")
    return {"coverage": cov, "accepted": acc_n / n, "selective_accuracy": sel,
            "high": {"correct": hi.count("correct"), "wrong": hi.count("wrong"), "abstain": hi.count("abstain")}}


def baselines(Pc, Yc, Pe, Ye, abst_rate):
    pred = [max(range(3), key=lambda j: p[j]) for p in Pe]
    acc = sum(a == b for a, b in zip(pred, Ye)) / len(Ye)
    hi = [(pr, y) for pr, y in zip(pred, Ye) if y == 2]
    print(f"  {'always answer':28s} accuracy {acc:.3f} | accepted 1.00 | true-high: correct {sum(pr == 2 for pr, _ in hi)} "
          f"wrong {sum(pr != 2 for pr, _ in hi)} abstain 0 of {len(hi)}")
    conf_c = sorted(max(p) for p in Pc)
    k = int(round(abst_rate * len(conf_c)))
    tau = conf_c[min(k, len(conf_c) - 1)] if k > 0 else 0.0
    out = []
    for p, y in zip(Pe, Ye):
        out.append("abstain" if max(p) < tau else ("correct" if max(range(3), key=lambda j: p[j]) == y else "wrong"))
    an = sum(o != "abstain" for o in out)
    hiout = [o for o, y in zip(out, Ye) if y == 2]
    print(f"  {'confidence threshold':28s} tau {tau:.3f} | accepted {an/len(Ye):.2f} | accuracy on accepted "
          f"{(sum(o == 'correct' for o in out)/an) if an else float('nan'):.3f} | true-high: correct {hiout.count('correct')} "
          f"wrong {hiout.count('wrong')} abstain {hiout.count('abstain')} of {len(hiout)}")


def run(Pc, Yc, Pe, Ye, alphas):
    print(f"calibration frames {len(Yc)} (high {sum(y == 2 for y in Yc)}) | evaluation frames {len(Ye)} (high {sum(y == 2 for y in Ye)})")
    for alpha in alphas:
        print(f"\nalpha = {alpha} (target coverage {1 - alpha:.2f})")
        marg, cond = fit(Pc, Yc, alpha)
        report("LAC (marginal)", sets_of(Pe, marg=marg), Ye)
        S_cond = sets_of(Pe, cond=cond)
        report("LAC class-conditional", S_cond, Ye)
        Sc = sets_of(Pc, cond=cond)
        rate = sum(len(s) != 1 for s in Sc) / len(Sc)
        baselines(Pc, Yc, Pe, Ye, rate)
    order = sorted(range(len(Ye)), key=lambda i: -max(Pe[i]))
    print("\nrisk-coverage on the evaluation set (answer the most confident frames first):")
    for cov in (1.0, 0.8, 0.6, 0.4):
        m = max(int(round(cov * len(order))), 1)
        acc = sum(max(range(3), key=lambda j: Pe[i][j]) == Ye[i] for i in order[:m]) / m
        print(f"  coverage {cov:.1f}: accuracy {acc:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cal-scores"); ap.add_argument("--cal-labels")
    ap.add_argument("--scores", required=True); ap.add_argument("--labels", required=True)
    ap.add_argument("--alphas", default="0.05,0.1,0.2")
    ap.add_argument("--self-split", action="store_true")
    ap.add_argument("--manifest")
    a = ap.parse_args()
    alphas = [float(x) for x in a.alphas.split(",")]
    ids, P, Y = load(a.scores, a.labels)
    if a.self_split:
        man = {r["pilot_id"]: r["log_id"] for r in csv.DictReader(open(a.manifest, newline=""))}
        logs = sorted({man[i] for i in ids})
        half = set(logs[::2])
        A = [k for k, i in enumerate(ids) if man[i] in half]; B = [k for k, i in enumerate(ids) if man[i] not in half]
        for name, (c, e) in {"logs A -> logs B": (A, B), "logs B -> logs A": (B, A)}.items():
            print("\n=== self-split code check:", name, "(far too small for conclusions) ===")
            run([P[k] for k in c], [Y[k] for k in c], [P[k] for k in e], [Y[k] for k in e], alphas)
        return
    _, Pc, Yc = load(a.cal_scores, a.cal_labels)
    run(Pc, Yc, P, Y, alphas)


if __name__ == "__main__":
    main()
