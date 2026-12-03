#!/usr/bin/env python
"""Audit DriveLM-nuScenes v1.1 (structure observed 2026-12-03).

Observed structure:
  scene_token -> {scene_description, key_frames}
  key_frames: frame_id -> {key_object_infos, QA, image_paths}
  key_object_infos keys look like "<c1,CAM_BACK,1088.3,497.5>"; values have
    Category, Status, Visual_description, 2d_bbox [x1,y1,x2,y2]
  QA: perception / prediction / planning / behavior -> list of dicts (Q, A, ...)
  image_paths: camera -> "../nuscenes/samples/<CAM>/<file>.jpg"
Nothing beyond that is assumed; unexpected fields are counted, not guessed.
"""
import argparse, csv, json, os, re, statistics
from collections import Counter

TAG = re.compile(r"<(c\d+),(CAM_[A-Z_]+),([-\d.]+),([-\d.]+)>")
FRONT = "CAM_FRONT"
QA_CATS = ["perception", "prediction", "planning", "behavior"]


def resolve(path, root):
    p = path.replace("\\", "/")
    while p.startswith("../"):
        p = p[3:]
    return os.path.join(root, p)


def classify_question(text):
    cams = {m[1] for m in TAG.findall(text or "")}
    if not cams:
        return "no_tag"
    if cams == {FRONT}:
        return "front_only"
    if FRONT in cams:
        return "mixed"
    return "other_cam_only"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--root", required=True, help="folder that contains nuscenes/")
    ap.add_argument("--out", required=True, help="CSV index of key frames")
    a = ap.parse_args()

    data = json.load(open(os.path.expanduser(a.json)))
    root = os.path.expanduser(a.root)

    frames_per_scene = []
    obj_cam = Counter(); obj_cat_all = Counter(); obj_cat_front = Counter()
    obj_status_front = Counter(); front_bbox_missing = 0
    frames_with_cat_front = Counter()
    qa_count = {c: 0 for c in QA_CATS}
    qa_class = {c: Counter() for c in QA_CATS}
    qa_item_keys = Counter(); unexpected_qa_cats = Counter()
    front_paths = set(); exists_n = 0; missing_n = 0
    n_frames = 0; frames_with_front_obj = 0
    rows = []

    for scene_token, scene in data.items():
        kfs = scene.get("key_frames", {})
        frames_per_scene.append(len(kfs))
        for frame_id, fr in kfs.items():
            n_frames += 1
            ip = fr.get("image_paths", {})
            fpath = ip.get(FRONT)
            ex = False
            if fpath:
                front_paths.add(fpath)
                ex = os.path.isfile(resolve(fpath, root))
                exists_n += ex; missing_n += (not ex)

            objs = fr.get("key_object_infos", {}) or {}
            n_front = 0; n_front_bbox = 0; cats_front = set()
            for key, info in objs.items():
                m = TAG.match(key)
                cam = m.group(2) if m else "UNPARSED"
                cat = (info or {}).get("Category", "UNKNOWN")
                obj_cam[cam] += 1; obj_cat_all[cat] += 1
                if cam == FRONT:
                    n_front += 1; cats_front.add(cat)
                    obj_cat_front[cat] += 1
                    obj_status_front[(info or {}).get("Status", "UNKNOWN")] += 1
                    if (info or {}).get("2d_bbox"):
                        n_front_bbox += 1
                    else:
                        front_bbox_missing += 1
            if n_front:
                frames_with_front_obj += 1
            for c in cats_front:
                frames_with_cat_front[c] += 1

            qa = fr.get("QA", {}) or {}
            per_cat = {c: 0 for c in QA_CATS}
            cls_frame = Counter()
            for cat, items in qa.items():
                if cat not in QA_CATS:
                    unexpected_qa_cats[cat] += len(items)
                    continue
                for it in items:
                    qa_item_keys.update(it.keys())
                    per_cat[cat] += 1; qa_count[cat] += 1
                    k = classify_question(f"{it.get('Q','')} {it.get('A','')}")
                    qa_class[cat][k] += 1; cls_frame[k] += 1

            rows.append({
                "scene_token": scene_token, "frame_id": frame_id,
                "front_image": fpath or "", "front_exists": int(ex),
                "n_obj_total": len(objs), "n_obj_front": n_front,
                "n_obj_front_with_bbox": n_front_bbox,
                "front_categories": ";".join(sorted(cats_front)),
                **{f"qa_{c}": per_cat[c] for c in QA_CATS},
                "q_front_only": cls_frame["front_only"],
                "q_mixed": cls_frame["mixed"],
                "q_other_cam_only": cls_frame["other_cam_only"],
                "q_no_tag": cls_frame["no_tag"],
            })

    out = os.path.expanduser(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    def show(title, counter, top=None):
        print(f"\n{title}")
        for k, v in counter.most_common(top):
            print(f"  {k}: {v}")

    print("=== DriveLM-nuScenes audit ===")
    print(f"scenes: {len(data)}")
    print(f"key frames: {n_frames}")
    print(f"key frames per scene: min={min(frames_per_scene)} max={max(frames_per_scene)} "
          f"mean={statistics.mean(frames_per_scene):.2f}")
    print(f"unique CAM_FRONT paths: {len(front_paths)}")
    print(f"CAM_FRONT files found on disk: {exists_n} | missing: {missing_n}")
    show("objects by camera tag", obj_cam)
    show("object categories (all cameras)", obj_cat_all)
    show("object categories on CAM_FRONT", obj_cat_front)
    show("object status on CAM_FRONT", obj_status_front)
    print(f"\nCAM_FRONT objects without a 2d_bbox: {front_bbox_missing}")
    print(f"frames with >=1 CAM_FRONT object: {frames_with_front_obj} "
          f"({100*frames_with_front_obj/max(n_frames,1):.1f}%)")
    show("frames containing each category on CAM_FRONT", frames_with_cat_front)
    print("\nQA items per category:", qa_count)
    for c in QA_CATS:
        tot = sum(qa_class[c].values())
        print(f"  {c}: total={tot} " + " ".join(f"{k}={v}" for k, v in sorted(qa_class[c].items())))
    show("QA item field names seen", qa_item_keys)
    if unexpected_qa_cats:
        show("UNEXPECTED QA categories", unexpected_qa_cats)
    print(f"\nindex written to: {out}")


if __name__ == "__main__":
    main()
