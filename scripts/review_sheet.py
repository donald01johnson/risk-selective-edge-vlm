#!/usr/bin/env python
"""Contact sheet of pilot frames for rubric review. Writes OUTSIDE the repository
(nuScenes images must not be committed).

Examples:
  --labels A.csv --manifest M.csv --root DATA --group vehicle_only --label high --out sheet.jpg
  --labels A.csv --labels2 B.csv --manifest M.csv --root DATA --ids P001,P002 --out sheet.jpg
  add --json v1_1_train_nus.json to draw the DriveLM CAM_FRONT key-object boxes (red) so you can
  tell which visible objects have NO box.
With --labels2 each caption shows A and B labels ('*' marks borderline) and both notes.
"""
import argparse, csv, json, os, re
from PIL import Image, ImageDraw

TAG = re.compile(r"<(c\d+),(CAM_[A-Z_]+),([-\d.]+),([-\d.]+)>")


def resolve(path, root):
    p = path.replace("\\", "/")
    while p.startswith("../"):
        p = p[3:]
    return os.path.join(root, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--labels2")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", help="DriveLM v1_1_train_nus.json, to draw CAM_FRONT key-object boxes")
    ap.add_argument("--group")
    ap.add_argument("--label")
    ap.add_argument("--ids", help="comma-separated pilot ids, e.g. P001,P002")
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--width", type=int, default=560)
    a = ap.parse_args()

    man = {r["pilot_id"]: r for r in csv.DictReader(open(a.manifest))}
    second = {}
    if a.labels2:
        second = {r["pilot_id"]: r for r in csv.DictReader(open(a.labels2))}
    want = set(a.ids.split(",")) if a.ids else None
    data = json.load(open(os.path.expanduser(a.json))) if a.json else None

    rows = []
    for r in csv.DictReader(open(a.labels)):
        m = man.get(r["pilot_id"])
        if not m or not r["label"]:
            continue
        if want is not None and r["pilot_id"] not in want:
            continue
        if a.group and m["group"] != a.group:
            continue
        if a.label and r["label"] != a.label:
            continue
        rows.append((r, m))
    if not rows:
        raise SystemExit("No frames match the filter.")

    root = os.path.expanduser(a.root)
    tiles = []
    for r, m in rows:
        im = Image.open(resolve(m["front_image"], root)).convert("RGB")
        sc = a.width / im.width
        im = im.resize((a.width, int(im.height * sc)))
        d = ImageDraw.Draw(im)
        nbox = None
        if data is not None:
            fr = data.get(m["scene_token"], {}).get("key_frames", {}).get(m["frame_id"], {})
            nbox = 0
            for k, v in (fr.get("key_object_infos") or {}).items():
                mt = TAG.match(k)
                bb = (v or {}).get("2d_bbox")
                if mt and mt.group(2) == "CAM_FRONT" and bb and len(bb) == 4:
                    x1, y1, x2, y2 = [c * sc for c in bb]
                    d.rectangle([x1, y1, x2, y2], outline=(255, 60, 60), width=2)
                    d.text((x1 + 2, max(y1 - 11, 0)), str(v.get("Category", "?")), fill=(255, 255, 0))
                    nbox += 1
        s2 = second.get(r["pilot_id"])
        if s2:
            cap = (f'{r["pilot_id"]} {m["group"]} | A: {r["label"]}' + ("*" if r.get("borderline") == "1" else "") +
                   f' | B: {s2["label"]}' + ("*" if s2.get("borderline") == "1" else ""))
        else:
            cap = f'{r["pilot_id"]}  {m["group"]}  ->  {r["label"]}' + ("  [borderline]" if r.get("borderline") == "1" else "")
        if nbox is not None:
            cap += f" | boxes: {nbox}"
        d.rectangle([0, 0, a.width, 16], fill=(0, 0, 0))
        d.text((4, 2), cap, fill=(255, 255, 255))
        lines = []
        if r.get("note"):
            lines.append("A: " + r["note"][:85])
        if s2 and s2.get("note"):
            lines.append("B: " + s2["note"][:85])
        if lines:
            h = 14 * len(lines) + 2
            d.rectangle([0, im.height - h, a.width, im.height], fill=(0, 0, 0))
            for i, t in enumerate(lines):
                d.text((4, im.height - h + 2 + 14 * i), t, fill=(255, 220, 80))
        tiles.append(im)

    th = max(t.height for t in tiles)
    nrows = (len(tiles) + a.cols - 1) // a.cols
    sheet = Image.new("RGB", (a.cols * a.width, nrows * th), (20, 20, 20))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % a.cols) * a.width, (i // a.cols) * th))
    out = os.path.expanduser(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out, quality=88)
    print(f"saved {len(tiles)} frames -> {out}")


if __name__ == "__main__":
    main()
