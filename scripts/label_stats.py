#!/usr/bin/env python
"""Summarise pilot labels; with a second labeller, compute agreement.

Usage:
  python scripts/label_stats.py --labels pilot_labels_Donald.csv --manifest manifests/pilot_v0_1.csv
  python scripts/label_stats.py --labels A.csv --labels2 B.csv --manifest manifests/pilot_v0_1.csv

Timing: any image with more than --idle-cutoff seconds is treated as an idle
page (tab left open), listed, and excluded from timing statistics.
"""
import argparse, csv, statistics
from collections import Counter, defaultdict

LEVELS = ["low", "moderate", "high"]
ORD = {l: i for i, l in enumerate(LEVELS)}


def read_labels(path):
    out = {}
    for r in csv.DictReader(open(path)):
        if r["label"]:
            out[r["pilot_id"]] = {"label": r["label"], "bord": int(r["borderline"] or 0),
                                  "secs": float(r["seconds"] or 0), "note": r.get("note", "")}
    return out


def weighted_kappa(pairs, k=3):
    """Linearly weighted Cohen's kappa for ordinal labels 0..k-1."""
    n = len(pairs)
    if n == 0:
        return float("nan")
    do = sum(abs(a - b) for a, b in pairs) / (n * (k - 1))
    pa = Counter(a for a, _ in pairs); pb = Counter(b for _, b in pairs)
    de = sum((pa[i] / n) * (pb[j] / n) * abs(i - j) / (k - 1) for i in range(k) for j in range(k))
    return float("nan") if de == 0 else 1 - do / de


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--labels2")
    ap.add_argument("--manifest")
    ap.add_argument("--idle-cutoff", type=float, default=120.0)
    a = ap.parse_args()

    A = read_labels(a.labels)
    man = {}
    if a.manifest:
        man = {r["pilot_id"]: r for r in csv.DictReader(open(a.manifest))}

    print(f"=== Labeller A: {a.labels} ===")
    print("labelled:", len(A), "| labels:", dict(Counter(v["label"] for v in A.values())))
    print("borderline flags used:", sum(v["bord"] for v in A.values()))
    idle = {k: v["secs"] for k, v in A.items() if v["secs"] > a.idle_cutoff}
    secs = [v["secs"] for v in A.values() if v["secs"] <= a.idle_cutoff]
    if idle:
        print(f"idle (> {a.idle_cutoff:.0f}s, excluded from timing):", idle)
    if secs:
        s = sorted(secs)
        print(f"timing over {len(s)} images: total={sum(s):.0f}s median={statistics.median(s):.1f}s "
              f"mean={statistics.mean(s):.1f}s p90={s[max(int(0.9*len(s))-1,0)]:.1f}s max={s[-1]:.1f}s; "
              f"under 3s: {sum(1 for x in s if x < 3)}")
    notes = {k: v["note"] for k, v in A.items() if v["note"]}
    if notes:
        print("notes:", notes)

    if man:
        for col, title in (("group", "group"), ("brightness_tertile", "brightness tertile (0=darkest)")):
            tab = defaultdict(Counter)
            for k, v in A.items():
                if k in man:
                    tab[man[k][col]][v["label"]] += 1
            print(f"\nlabels by {title}:")
            for g in sorted(tab):
                print(f"  {g}: " + ", ".join(f"{l}={tab[g][l]}" for l in LEVELS + ["cannot_assess"]))

    if a.labels2:
        B = read_labels(a.labels2)
        common = sorted(set(A) & set(B))
        print(f"\n=== Agreement with {a.labels2} ===")
        print("images labelled by both:", len(common))
        both3 = [k for k in common if A[k]["label"] in ORD and B[k]["label"] in ORD]
        ca_both = sum(1 for k in common if A[k]["label"] == B[k]["label"] == "cannot_assess")
        ca_a = sum(1 for k in common if A[k]["label"] == "cannot_assess" and B[k]["label"] != "cannot_assess")
        ca_b = sum(1 for k in common if B[k]["label"] == "cannot_assess" and A[k]["label"] != "cannot_assess")
        print(f"cannot_assess: both={ca_both} only A={ca_a} only B={ca_b}")
        pairs = [(ORD[A[k]["label"]], ORD[B[k]["label"]]) for k in both3]
        if pairs:
            raw = sum(1 for x, y in pairs if x == y) / len(pairs)
            print(f"3-level items: {len(pairs)} | raw agreement={raw:.3f} | "
                  f"linearly weighted kappa={weighted_kappa(pairs):.3f}")
            print("confusion (rows = A, cols = B):", LEVELS)
            for i, l in enumerate(LEVELS):
                print(f"  {l:9s}", [sum(1 for x, y in pairs if x == i and y == j) for j in range(3)])
            two = [k for k in both3 if abs(ORD[A[k]["label"]] - ORD[B[k]["label"]]) == 2]
            one = [k for k in both3 if abs(ORD[A[k]["label"]] - ORD[B[k]["label"]]) == 1]
            print("two-level differences (review each):", two)
            print("one-level differences:", len(one))
            print("borderline rate A/B:",
                  f"{sum(A[k]['bord'] for k in both3)}/{len(both3)}", f"{sum(B[k]['bord'] for k in both3)}/{len(both3)}")


if __name__ == "__main__":
    main()
