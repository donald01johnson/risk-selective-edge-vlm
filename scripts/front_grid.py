#!/usr/bin/env python
"""Contact sheet of CAM_FRONT frames with CAM_FRONT boxes drawn.
Writes OUTSIDE the Git repository: nuScenes images must not be redistributed."""
import argparse, json, os, random, re
from PIL import Image, ImageDraw

TAG = re.compile(r"<(c\d+),(CAM_[A-Z_]+),([-\d.]+),([-\d.]+)>")


def resolve(path, root):
    p = path.replace("\\", "/")
    while p.startswith("../"):
        p = p[3:]
    return os.path.join(root, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--width", type=int, default=560)
    a = ap.parse_args()

    data = json.load(open(os.path.expanduser(a.json)))
    root = os.path.expanduser(a.root)
    rng = random.Random(a.seed)

    scenes = list(data.keys()); rng.shuffle(scenes)
    picks = []
    for s in scenes:                       # at most one frame per scene
        frames = list(data[s].get("key_frames", {}).items()); rng.shuffle(frames)
        for fid, fr in frames:
            path = fr.get("image_paths", {}).get("CAM_FRONT")
            if not path or not os.path.isfile(resolve(path, root)):
                continue
            objs = []
            for k, v in (fr.get("key_object_infos") or {}).items():
                m = TAG.match(k)
                if m and m.group(2) == "CAM_FRONT":
                    objs.append((k, v))
            if objs:
                picks.append((s, fid, path, objs)); break
        if len(picks) >= a.n:
            break

    tiles = []
    for s, fid, path, objs in picks:
        im = Image.open(resolve(path, root)).convert("RGB")
        sc = a.width / im.width
        im = im.resize((a.width, int(im.height * sc)))
        d = ImageDraw.Draw(im)
        for k, info in objs:
            bb = (info or {}).get("2d_bbox")
            if bb and len(bb) == 4:
                x1, y1, x2, y2 = [v * sc for v in bb]
                d.rectangle([x1, y1, x2, y2], outline=(255, 60, 60), width=2)
                d.text((x1 + 2, max(y1 - 11, 0)), str((info or {}).get("Category", "?")), fill=(255, 255, 0))
        d.text((6, 6), f"{s[:8]}/{fid[:8]}", fill=(255, 255, 255))
        tiles.append(im)

    if not tiles:
        raise SystemExit("No frames with CAM_FRONT objects found. Check --root and the unzip step.")
    th = max(t.height for t in tiles)
    rows = (len(tiles) + a.cols - 1) // a.cols
    sheet = Image.new("RGB", (a.cols * a.width, rows * th), (20, 20, 20))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % a.cols) * a.width, (i // a.cols) * th))
    out = os.path.expanduser(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out, quality=88)
    print(f"saved {len(tiles)} frames -> {out}")


if __name__ == "__main__":
    main()
