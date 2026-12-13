#!/usr/bin/env python
"""Run Grounding DINO (one query per class) on every frame of a manifest and save the raw detections for later use.

python scripts/detect_all.py --manifest manifests/main_dev.csv --root ~/dissertation/data --out outputs/detections_base/dev.jsonl
Resumable: frames already in --out are skipped. Each line: id, W, H, dets [{canon, score, box}] with score >= --box-thr.
"""
import argparse, csv, json, os, sys, time
from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grounding_smoke import find_image
from grounding_eval import load_detector


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--root", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="IDEA-Research/grounding-dino-base")
    ap.add_argument("--box-thr", type=float, default=0.25); ap.add_argument("--text-thr", type=float, default=0.25)
    a = ap.parse_args()
    import torch
    rows = list(csv.DictReader(open(a.manifest, newline="")))
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {json.loads(l)["id"] for l in open(out) if l.strip()}
    todo = [r for r in rows if r["pilot_id"] not in done]
    print(f"{len(rows)} frames | already done {len(done)} | to run {len(todo)} | {a.model}", flush=True)
    if not todo:
        return
    detect = load_detector(a.model, "cuda" if torch.cuda.is_available() else "cpu")
    t0 = time.time()
    with open(out, "a") as fh:
        for k, r in enumerate(todo, 1):
            img = Image.open(find_image(r, a.root)).convert("RGB")
            dets = detect(img, a.box_thr, a.text_thr)
            fh.write(json.dumps({"id": r["pilot_id"], "W": img.width, "H": img.height,
                                 "dets": [{"canon": d["canon"], "score": round(d["score"], 4), "box": [round(x, 1) for x in d["box"]]} for d in dets]}) + "\n")
            fh.flush()
            if k % 25 == 0 or k == len(todo):
                el = time.time() - t0
                print(f"  {k}/{len(todo)}  {el / k:.2f} s per frame  eta {el / k * (len(todo) - k) / 60:.1f} min", flush=True)
    print("saved", out)


if __name__ == "__main__":
    main()
