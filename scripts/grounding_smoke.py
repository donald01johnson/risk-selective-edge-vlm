#!/usr/bin/env python
"""First grounding check: compare the objects the 4B model claims (describe mode) with Grounding DINO detections.

python scripts/grounding_smoke.py --manifest manifests/main_dev.csv --root ~/dissertation/data \
   --describe outputs/dev_4b_describe2/describe.jsonl --ids D001,D003,D005 --out outputs/grounding_smoke
Writes an overlay image and a results.jsonl per run; prints claimed objects, detections and which claims are supported.
"""
import argparse, json, os, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CANON = [
    ("cyclist", ("cyclist", "bicycle", "bike", "rider", "motorcycle", "motorbike", "scooter")),
    ("pedestrian", ("pedestrian", "person", "people", "walker", "child", "jogger")),
    ("traffic_signal", ("traffic signal", "traffic light", "signal")),
    ("traffic_sign", ("traffic sign", "sign")),
    ("obstacle", ("obstacle", "barrier", "cone", "barricade", "construction", "debris", "bollard")),
    ("vehicle", ("vehicle", "car", "truck", "bus", "van", "suv", "taxi", "trailer", "lorry")),
]
PROMPTS = {
    "pedestrian": ["a person"], "cyclist": ["a cyclist", "a motorcycle", "a bicycle"],
    "vehicle": ["a car", "a truck", "a bus"], "traffic_signal": ["a traffic light"],
    "traffic_sign": ["a traffic sign"], "obstacle": ["a traffic cone", "a barrier"],
}
PHRASE2CANON = {p.replace("a ", "", 1): c for c, ps in PROMPTS.items() for p in ps}


def canon(label):
    s = re.sub(r"[^a-z ]", " ", str(label).lower())
    for c, keys in CANON:
        if any(k in s for k in keys):
            return c
    return "other"


def phrase_canon(phrase):
    p = str(phrase).lower().strip()
    for core, c in PHRASE2CANON.items():
        if core in p:
            return c
    return "other"


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def nms(dets, thr=0.5):
    keep = []
    for d in sorted(dets, key=lambda d: -d["score"]):
        if all(not (k["canon"] == d["canon"] and iou(k["box"], d["box"]) > thr) for k in keep):
            keep.append(d)
    return keep


def x_bin(cx, w):
    return "left" if cx < w / 3 else ("right" if cx > 2 * w / 3 else "center")


def d_bin(y2, h):
    return "near" if y2 / h >= 0.75 else ("mid" if y2 / h >= 0.55 else "far")


def parse_where(where):
    s = str(where).lower()
    xs = [t for t in ("left", "center", "right") if t in s]
    ds = [t for t in ("near", "mid", "far") if t in s]
    return (xs[0] if xs else None), (ds[0] if ds else None)


def find_image(row, root):
    root = os.path.expanduser(root)
    p = row.get("front_image") or row.get("path")
    if not p:
        raise SystemExit(f"no front_image column in manifest; columns: {list(row)}")
    try:
        from make_role_set import resolve
        q = Path(str(resolve(p, root)))
        if q.exists():
            return q
    except Exception:
        pass
    for q in (Path(root) / p, Path(p)):
        if q.exists():
            return q
    raise SystemExit(f"image not found for {p}")


def load_detector(model_id, device):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    proc = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id).to(device).eval()

    def detect(img, classes, box_thr, text_thr):
        text = [[p for c in classes for p in PROMPTS[c]]]
        inputs = proc(images=img, text=text, return_tensors="pt").to(device)
        with torch.no_grad():
            out = model(**inputs)
        res = proc.post_process_grounded_object_detection(out, inputs.input_ids, threshold=box_thr,
                                                          text_threshold=text_thr, target_sizes=[(img.height, img.width)])[0]
        labels = res.get("text_labels", res.get("labels"))
        dets = []
        for b, s, l in zip(res["boxes"], res["scores"], labels):
            dets.append({"box": [float(x) for x in b.tolist()], "score": float(s), "phrase": str(l), "canon": phrase_canon(l)})
        return dets
    return detect


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--root", required=True)
    ap.add_argument("--describe", required=True); ap.add_argument("--ids", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--model", default="IDEA-Research/grounding-dino-tiny")
    ap.add_argument("--box-thr", type=float, default=0.35); ap.add_argument("--text-thr", type=float, default=0.25)
    ap.add_argument("--scan", action="store_true", help="query every class, not only the claimed ones, to find unclaimed objects")
    a = ap.parse_args()
    import csv, torch
    rows = {r["pilot_id"]: r for r in csv.DictReader(open(a.manifest, newline=""))}
    desc = {}
    for l in open(a.describe):
        if l.strip():
            r = json.loads(l); desc[r["id"]] = r
    device = "cuda" if torch.cuda.is_available() else "cpu"
    detect = load_detector(a.model, device)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fh = open(out / "results.jsonl", "w")
    for fid in [x.strip() for x in a.ids.split(",") if x.strip()]:
        img = Image.open(find_image(rows[fid], a.root)).convert("RGB")
        W, H = img.size
        claims = []
        for o in desc[fid]["objects"]:
            c = canon(o["label"]); xb, db = parse_where(o.get("where", ""))
            claims.append({"label": o["label"], "canon": c, "x": xb, "d": db})
        claimed = {c["canon"] for c in claims}
        need = sorted(PROMPTS) if a.scan else sorted(c for c in claimed if c in PROMPTS)
        dets = nms(detect(img, need, a.box_thr, a.text_thr)) if need else []
        for d in dets:
            x1, y1, x2, y2 = d["box"]; d["x"] = x_bin((x1 + x2) / 2, W); d["d"] = d_bin(y2, H)
        uniq = {}
        for c in claims:
            uniq.setdefault((c["canon"], c["x"]), []).append(c)
        print(f"\n=== {fid}  ({W}x{H})  claims {len(claims)}  detections {len(dets)}")
        for (cn, xb), items in sorted(uniq.items(), key=lambda t: str(t[0])):
            if cn not in PROMPTS:
                print(f"  claim {cn:15s} {str(xb):7s} x{len(items)}  -> not checkable"); continue
            hit = [d for d in dets if d["canon"] == cn and (xb is None or d["x"] == xb)]
            anyhit = [d for d in dets if d["canon"] == cn]
            state = "SUPPORTED" if hit else ("class seen elsewhere" if anyhit else "UNSUPPORTED")
            print(f"  claim {cn:15s} {str(xb):7s} x{len(items)}  -> {state}"
                  + (f" (best {max(d['score'] for d in (hit or anyhit)):.2f})" if (hit or anyhit) else ""))
        counts = {}
        for d in dets:
            counts[d["canon"]] = counts.get(d["canon"], 0) + 1
        print("  detections by class:", counts)
        unc = [d for d in dets if d["canon"] not in claimed]
        if unc:
            print("  UNCLAIMED (detected, never mentioned):", ", ".join(f"{d['canon']} {d['x']}/{d['d']} {d['score']:.2f}" for d in unc))
        dr = ImageDraw.Draw(img)
        for d in dets:
            dr.rectangle(d["box"], outline=(255, 0, 0), width=3)
            dr.text((d["box"][0] + 3, d["box"][1] + 3), f"{d['canon']} {d['score']:.2f}", fill=(255, 255, 0))
        img.save(out / f"{fid}.jpg")
        fh.write(json.dumps({"id": fid, "claims": claims, "detections": dets}) + "\n")
    fh.close()
    print("\noverlays and results.jsonl in", out)


if __name__ == "__main__":
    main()
