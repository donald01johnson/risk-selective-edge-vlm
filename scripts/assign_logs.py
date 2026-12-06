#!/usr/bin/env python
"""Assign each drive log to a role (test / cal / dev / pool) BEFORE any model is run.

Frames from one log share place, lighting and traffic, so whole logs go to one role.
A seeded random search picks the assignment whose roles look most like the whole dataset
(mean brightness, share of frames with a pedestrian or cyclist, share of the minority log prefix)
and that has enough frames to supply the planned labelled-set size under a per-log cap.

Usage:
  python scripts/assign_logs.py --index manifests/keyframes_index.csv \
     --brightness manifests/front_brightness.csv \
     --roles test=12,cal=14,dev=8,pool=16 --need test=250,cal=200,dev=100 \
     --per-log-cap 25 --seed 42 --trials 50000 --out splits/log_roles_v1.csv
"""
import argparse, csv, os, random
from collections import defaultdict


def log_of(path):
    name = os.path.basename(path)
    return name.split("__CAM_FRONT__")[0]


def parse_kv(s):
    out = {}
    for part in s.split(","):
        k, v = part.split("=")
        out[k.strip()] = int(v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True)
    ap.add_argument("--brightness", required=True)
    ap.add_argument("--roles", required=True)
    ap.add_argument("--need", required=True, help="labelled frames needed per role, e.g. test=250,cal=200,dev=100")
    ap.add_argument("--per-log-cap", type=int, default=25)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--trials", type=int, default=50000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    bright = {r["path"]: float(r["brightness"]) for r in csv.DictReader(open(os.path.expanduser(a.brightness)))}
    logs = defaultdict(lambda: {"n": 0, "vru": 0, "br": 0.0})
    for r in csv.DictReader(open(os.path.expanduser(a.index))):
        lg = log_of(r["front_image"])
        d = logs[lg]
        d["n"] += 1
        cats = r["front_categories"].split(";")
        d["vru"] += int("Pedestrian" in cats or "Cycle" in cats)
        d["br"] += bright[r["front_image"]]
    ids = sorted(logs)
    prefix = {lg: lg.split("-")[0] for lg in ids}
    tot_n = sum(logs[l]["n"] for l in ids)
    pc = defaultdict(int)
    for l in ids:
        pc[prefix[l]] += logs[l]["n"]
    minority = min(pc, key=pc.get) if len(pc) > 1 else None

    def stats(group):
        n = sum(logs[l]["n"] for l in group)
        if n == 0:
            return 0, 0, 0, 0
        br = sum(logs[l]["br"] for l in group) / n
        vru = sum(logs[l]["vru"] for l in group) / n
        pf = (sum(logs[l]["n"] for l in group if prefix[l] == minority) / n) if minority else 0.0
        cap = sum(min(logs[l]["n"], a.per_log_cap) for l in group)
        return br, vru, pf, cap

    g_br, g_vru, g_pf, _ = stats(ids)
    roles = parse_kv(a.roles)
    need = parse_kv(a.need)
    if sum(roles.values()) != len(ids):
        raise SystemExit(f"role counts sum to {sum(roles.values())} but there are {len(ids)} logs")

    def score(assign):
        s = 0.0
        for r, grp in assign.items():
            if r not in need:
                continue
            br, vru, pf, cap = stats(grp)
            s += abs(br - g_br) / g_br + abs(vru - g_vru) / max(g_vru, 1e-9) + abs(pf - g_pf)
            s += 10 * max(0, need[r] - cap) / need[r]
        return s

    rng = random.Random(a.seed)
    best, best_s = None, 1e9
    order = list(roles)
    for _ in range(a.trials):
        perm = ids[:]
        rng.shuffle(perm)
        assign, i = {}, 0
        for r in order:
            assign[r] = perm[i:i + roles[r]]
            i += roles[r]
        sc = score(assign)
        if sc < best_s:
            best, best_s = assign, sc

    os.makedirs(os.path.dirname(os.path.expanduser(a.out)) or ".", exist_ok=True)
    with open(os.path.expanduser(a.out), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["log_id", "role", "frames", "vru_frac", "mean_brightness", "prefix"])
        for r, grp in best.items():
            for l in sorted(grp):
                d = logs[l]
                w.writerow([l, r, d["n"], f"{d['vru']/d['n']:.3f}", f"{d['br']/d['n']:.1f}", prefix[l]])

    print(f"logs: {len(ids)} | frames: {tot_n} | seed {a.seed} | trials {a.trials} | best score {best_s:.4f}")
    print(f"all: mean brightness {g_br:.1f} | pedestrian/cyclist frames {g_vru:.3f} | minority prefix ({minority}) share {g_pf:.3f}")
    print(f"{'role':6s} {'logs':>4s} {'frames':>6s} {'capacity':>8s} {'need':>5s} {'bright':>7s} {'vru':>6s} {'minority':>8s}")
    for r, grp in best.items():
        br, vru, pf, cap = stats(grp)
        print(f"{r:6s} {len(grp):4d} {sum(logs[l]['n'] for l in grp):6d} {cap:8d} {need.get(r, '-'):>5} "
              f"{br:7.1f} {vru:6.3f} {pf:8.3f}")
    print("written:", a.out)


if __name__ == "__main__":
    main()
