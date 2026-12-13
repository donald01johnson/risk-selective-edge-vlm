#!/usr/bin/env python
"""Grounding check over a whole set: unsupported claims, unclaimed hazards, and how they relate to risk-probe errors.

Detector: Grounding DINO, one query per class (no merged phrases), overlapping boxes of one class merged.
Flags (version 0):
  unsupported claim : the model claimed a class (pedestrian, cyclist, vehicle, traffic signal, obstacle, traffic sign) and no
                      detection of that class scores >= --box-thr anywhere in the image.
  unclaimed hazard  : a pedestrian, cyclist or vehicle detection scoring >= --om-thr, at near or mid range, in a frame where
                      the model made no claim of that class.

python scripts/grounding_eval.py --manifest manifests/main_dev.csv --root ~/dissertation/data \
   --describe outputs/dev_4b_describe2/describe.jsonl --out outputs/grounding_dev --model IDEA-Research/grounding-dino-base \
   --scores outputs/probe_4b_train300/dev_score_risk.jsonl --labels labels/dev_final.csv
"""
import argparse, csv, json, os, sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grounding_smoke import canon, parse_where, x_bin, d_bin, nms, find_image

CLASS_PROMPT = {
    "pedestrian": "person. pedestrian.", "cyclist": "cyclist. bicycle. motorcycle.", "vehicle": "car. truck. bus. van.",
    "traffic_signal": "traffic light.", "traffic_sign": "traffic sign.", "obstacle": "traffic cone. barrier.",
}
HAZARD = ("pedestrian", "cyclist", "vehicle")
CL = ["low", "moderate", "high"]


def load_detector(model_id, device):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    proc = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id).to(device).eval()

    def detect(img, box_thr, text_thr):
        dets = []
        for c, prompt in CLASS_PROMPT.items():
            inputs = proc(images=img, text=prompt, return_tensors="pt").to(device)
            with torch.no_grad():
                out = model(**inputs)
            res = proc.post_process_grounded_object_detection(out, inputs.input_ids, threshold=box_thr, text_threshold=text_thr,
                                                              target_sizes=[(img.height, img.width)])[0]
            for b, s in zip(res["boxes"], res["scores"]):
                dets.append({"box": [float(x) for x in b.tolist()], "score": float(s), "canon": c})
        return nms(dets)
    return detect


def analyse(claims, dets, box_thr, om_thr):
    claimed = {c["canon"] for c in claims}
    uns = []
    for c in sorted(claimed):
        if c in CLASS_PROMPT and not any(d["canon"] == c and d["score"] >= box_thr for d in dets):
            uns.append(c)
    n_uns_claims = sum(1 for c in claims if c["canon"] in uns)
    unc = [d for d in dets if d["canon"] in HAZARD and d["canon"] not in claimed and d["score"] >= om_thr and d["d"] in ("near", "mid")]
    return uns, n_uns_claims, unc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--root", required=True)
    ap.add_argument("--describe", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="IDEA-Research/grounding-dino-base")
    ap.add_argument("--box-thr", type=float, default=0.30); ap.add_argument("--text-thr", type=float, default=0.25)
    ap.add_argument("--om-thr", type=float, default=0.35)
    ap.add_argument("--scores", default=""); ap.add_argument("--labels", default="")
    ap.add_argument("--overlays", type=int, default=12)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    import torch
    rows = {r["pilot_id"]: r for r in csv.DictReader(open(a.manifest, newline=""))}
    desc = {}
    for l in open(a.describe):
        if l.strip():
            r = json.loads(l); desc[r["id"]] = r
    ids = sorted(desc)[: a.limit or None]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    detect = load_detector(a.model, device)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    recs = []
    for k, fid in enumerate(ids, 1):
        img = Image.open(find_image(rows[fid], a.root)).convert("RGB"); W, H = img.size
        claims = []
        for o in desc[fid]["objects"]:
            xb, db = parse_where(o.get("where", ""))
            claims.append({"label": o["label"], "canon": canon(o["label"]), "x": xb, "d": db})
        dets = detect(img, min(a.box_thr, a.om_thr), a.text_thr)
        for d in dets:
            x1, y1, x2, y2 = d["box"]; d["x"] = x_bin((x1 + x2) / 2, W); d["d"] = d_bin(y2, H)
        uns, n_uns, unc = analyse(claims, dets, a.box_thr, a.om_thr)
        rec = {"id": fid, "n_claims": len(claims), "unsupported_classes": uns, "n_unsupported_claims": n_uns,
               "unclaimed_hazards": [{"canon": d["canon"], "x": d["x"], "d": d["d"], "score": round(d["score"], 3)} for d in unc],
               "claims": claims, "detections": dets}
        recs.append(rec)
        if k <= a.overlays or uns or unc:
            if k <= a.overlays:
                dr = ImageDraw.Draw(img)
                for d in dets:
                    if d["score"] >= a.box_thr:
                        dr.rectangle(d["box"], outline=(255, 0, 0), width=3)
                        dr.text((d["box"][0] + 3, d["box"][1] + 3), f"{d['canon']} {d['score']:.2f}", fill=(255, 255, 0))
                img.save(out / f"{fid}.jpg")
        if k % 10 == 0:
            print(f"  {k}/{len(ids)}")
    with open(out / "results.jsonl", "w") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")

    n = len(recs)
    f_uns = [r for r in recs if r["n_unsupported_claims"] > 0]
    f_unc = [r for r in recs if r["unclaimed_hazards"]]
    f_empty = [r for r in recs if r["n_claims"] == 0]
    tot_claims = sum(r["n_claims"] for r in recs)
    print(f"\n{n} frames | claims {tot_claims} | detector {a.model} | box>={a.box_thr} omission>={a.om_thr}")
    print(f"frames with >=1 unsupported claim: {len(f_uns)} ({len(f_uns)/n:.2f}) | unsupported claims {sum(r['n_unsupported_claims'] for r in recs)} of {tot_claims}")
    print(f"frames with >=1 unclaimed hazard: {len(f_unc)} ({len(f_unc)/n:.2f}) | frames with no claims at all: {len(f_empty)} "
          f"| of those with an unclaimed hazard: {sum(1 for r in f_empty if r['unclaimed_hazards'])}")
    by = {}
    for r in recs:
        for c in r["claims"]:
            if c["canon"] in CLASS_PROMPT:
                b = by.setdefault(c["canon"], [0, 0]); b[0] += 1; b[1] += c["canon"] in r["unsupported_classes"]
    print("claims by class (claimed, unsupported):", {k: tuple(v) for k, v in by.items()})
    with open(out / "grounding_flags.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "n_claims", "n_unsupported_claims", "n_unclaimed_hazards", "any_flag"])
        for r in recs:
            w.writerow([r["id"], r["n_claims"], r["n_unsupported_claims"], len(r["unclaimed_hazards"]),
                        int(r["n_unsupported_claims"] > 0 or len(r["unclaimed_hazards"]) > 0)])

    if a.scores and a.labels:
        sc = {}
        for l in open(a.scores):
            if l.strip():
                r = json.loads(l); sc[r["id"]] = [r["probs"][c] for c in CL]
        truth = {r["pilot_id"]: r["label"] for r in csv.DictReader(open(a.labels, newline=""))}
        print("\nrelation to the risk probe (frames with a low/moderate/high label)")
        for name, sel in (("unsupported claim", lambda r: r["n_unsupported_claims"] > 0), ("unclaimed hazard", lambda r: bool(r["unclaimed_hazards"])),
                          ("any flag", lambda r: r["n_unsupported_claims"] > 0 or bool(r["unclaimed_hazards"]))):
            for state in (True, False):
                g = [r for r in recs if r["id"] in sc and truth.get(r["id"]) in CL and sel(r) == state]
                if not g:
                    continue
                correct = sum(max(range(3), key=lambda j: sc[r["id"]][j]) == CL.index(truth[r["id"]]) for r in g)
                hi = sum(truth[r["id"]] == "high" for r in g)
                hi_miss = sum(truth[r["id"]] == "high" and max(range(3), key=lambda j: sc[r["id"]][j]) != 2 for r in g)
                print(f"  {name:18s} {'flagged ' if state else 'not flagged'}: {len(g):3d} frames | probe accuracy {correct/len(g):.2f} | "
                      f"true highs {hi} (probe missed {hi_miss})")
    print("\nresults.jsonl, grounding_flags.csv and overlays in", out)


if __name__ == "__main__":
    main()
