#!/usr/bin/env python
"""Contact sheet of pilot frames for rubric review. Writes OUTSIDE the repository
(nuScenes images must not be committed).

Examples:
  --labels A.csv --manifest M.csv --root DATA --group vehicle_only --label high --out sheet.jpg
  --labels A.csv --labels2 B.csv --manifest M.csv --root DATA --ids P001,P002 --out sheet.jpg
With --labels2 each caption shows A and B labels ('*' marks borderline) and both notes.
"""
import argparse, csv, os
from PIL import Image, ImageDraw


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
        im = im.resize((a.width, int(im.height * a.width / im.width)))
        s2 = second.get(r["pilot_id"])
        if s2:
            cap = (f'{r["pilot_id"]} {m["group"]} | A: {r["label"]}' + ("*" if r.get("borderline") == "1" else "") +
                   f' | B: {s2["label"]}' + ("*" if s2.get("borderline") == "1" else ""))
        else:
            cap = f'{r["pilot_id"]}  {m["group"]}  ->  {r["label"]}' + ("  [borderline]" if r.get("borderline") == "1" else "")
        d = ImageDraw.Draw(im)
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
