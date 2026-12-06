#!/usr/bin/env python
"""Summarise labels; with a second labeller, compute agreement.

Works with v0.1 files (no visibility column) and v0.2 files (with visibility).

Usage:
  python scripts/label_stats.py --labels A.csv --manifest M.csv
  python scripts/label_stats.py --labels A.csv --labels2 B.csv --manifest M.csv

Timing: images over --idle-cutoff seconds are excluded from timing statistics
and listed (they may be real deliberation).
"""
import argparse, csv, statistics
from collections import Counter, defaultdict

LEVELS = ["low", "moderate", "high"]
ORD = {l: i for i, l in enumerate(LEVELS)}
VIS = ["none", "slight", "clear", "severe"]
VORD = {v: i for i, v in enumerate(VIS)}


def read_labels(path):
    out = {}
    for r in csv.DictReader(open(path)):
        if r["label"]:
            out[r["pilot_id"]] = {"label": r["label"], "vis": (r.get("visibility") or "").strip(),
                                  "bord": int(r["borderline"] or 0),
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


def cohen_kappa(pairs):
    """Unweighted Cohen's kappa for nominal labels."""
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(1 for x, y in pairs if x == y) / n
    pa = Counter(x for x, _ in pairs); pb = Counter(y for _, y in pairs)
    pe = sum((pa[c] / n) * (pb[c] / n) for c in set(pa) | set(pb))
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def timing(label, d, cutoff):
    idle = {k: v["secs"] for k, v in d.items() if v["secs"] > cutoff}
    secs = sorted(v["secs"] for v in d.values() if v["secs"] <= cutoff)
    if idle:
        print(f"{label}: images over {cutoff:.0f}s (excluded from timing, may be real deliberation): {idle}")
    if secs:
        print(f"{label}: timing over {len(secs)} images: total={sum(secs):.0f}s median={statistics.median(secs):.1f}s "
              f"mean={statistics.mean(secs):.1f}s p90={secs[max(int(0.9*len(secs))-1,0)]:.1f}s "
              f"max={secs[-1]:.1f}s; under 3s: {sum(1 for x in secs if x < 3)}")


def missing_notes(d):
    return sorted(k for k, v in d.items() if (v["bord"] or v["label"] == "cannot_assess") and not v["note"].strip())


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
    if any(v["vis"] for v in A.values()):
        print("visibility:", dict(Counter(v["vis"] or "MISSING" for v in A.values())))
    mn = missing_notes(A)
    if mn:
        print("borderline/cannot_assess without a note:", mn)
    timing("A", A, a.idle_cutoff)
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
        print("labels B:", dict(Counter(B[k]["label"] for k in common)),
              "| borderline flags B:", sum(B[k]["bord"] for k in common))
        if any(B[k]["vis"] for k in common):
            print("visibility B:", dict(Counter(B[k]["vis"] or "MISSING" for k in common)))
        mnb = missing_notes(B)
        if mnb:
            print("B borderline/cannot_assess without a note:", mnb)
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

        four = [(A[k]["label"], B[k]["label"]) for k in common]
        print(f"\nall labels incl. cannot_assess: raw agreement={sum(1 for x,y in four if x==y)/len(four):.3f} "
              f"| unweighted kappa={cohen_kappa(four):.3f}")
        cap = [(A[k]["label"] == "cannot_assess", B[k]["label"] == "cannot_assess") for k in common]
        print(f"cannot_assess as yes/no: raw agreement={sum(1 for x,y in cap if x==y)/len(cap):.3f} "
              f"| kappa={cohen_kappa(cap):.3f} | uses A={sum(x for x,_ in cap)} B={sum(y for _,y in cap)}")
        print("(the 3-level kappa above excludes every frame where either labeller used cannot_assess)")

        vk = [k for k in common if A[k]["vis"] in VORD and B[k]["vis"] in VORD]
        if vk:
            vp = [(VORD[A[k]["vis"]], VORD[B[k]["vis"]]) for k in vk]
            print(f"\nvisibility ({len(vk)} frames): raw agreement={sum(1 for x,y in vp if x==y)/len(vp):.3f} "
                  f"| linearly weighted kappa={weighted_kappa(vp, 4):.3f}")
            print("visibility confusion (rows = A, cols = B):", VIS)
            for i, v in enumerate(VIS):
                print(f"  {v:7s}", [sum(1 for x, y in vp if x == i and y == j) for j in range(4)])
            big = [k for k in vk if abs(VORD[A[k]["vis"]] - VORD[B[k]["vis"]]) >= 2]
            print("visibility differs by 2+ grades:", big)

        print("\nframes to review (label or visibility differs):")
        for k in common:
            if A[k]["label"] != B[k]["label"] or (A[k]["vis"] and B[k]["vis"] and A[k]["vis"] != B[k]["vis"]):
                g = man.get(k, {}).get("group", "?")
                va = f" vis={A[k]['vis']}" if A[k]["vis"] else ""
                vb = f" vis={B[k]['vis']}" if B[k]["vis"] else ""
                print(f"  {k} {g:12s} A={A[k]['label']}({A[k]['bord']}){va} B={B[k]['label']}({B[k]['bord']}){vb} "
                      f"| A: {A[k]['note'][:60]} | B: {B[k]['note'][:60]}")
        timing("B", B, a.idle_cutoff)


if __name__ == "__main__":
    main()
