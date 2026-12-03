#!/usr/bin/env python
"""Select a 50-frame pilot from DriveLM-nuScenes v1.1 and build a labelling page.

Design (enriched for rubric development, NOT natural prevalence):
  groups by CAM_FRONT key objects: vru (pedestrian/cycle), vehicle_only,
  static_only (traffic element/others), no_objects.
  Brightness tertile (mean grey level) is a crude visibility proxy.
  One frame per scene; frames are spread across drive logs where possible.
Outputs:
  manifest CSV (tokens, paths, group; no images, no QA text)
  HTML labelling page (outside the repo; image paths are local file URIs)
"""
import argparse, csv, json, os, random, re
from collections import Counter, defaultdict
from pathlib import Path
from PIL import Image, ImageStat

TAG = re.compile(r"<(c\d+),(CAM_[A-Z_]+),([-\d.]+),([-\d.]+)>")
TARGETS = {"vru": 20, "vehicle_only": 15, "static_only": 7, "no_objects": 8}


def resolve(path, root):
    p = path.replace("\\", "/")
    while p.startswith("../"):
        p = p[3:]
    return os.path.join(root, p)


def log_id(path):
    name = os.path.basename(path)
    return name.split("__CAM_FRONT__")[0] if "__CAM_FRONT__" in name else "unknown"


def group_of(cats):
    if cats & {"Pedestrian", "Cycle"}:
        return "vru"
    if "Vehicle" in cats:
        return "vehicle_only"
    if cats:
        return "static_only"
    return "no_objects"


def brightness(path):
    im = Image.open(path)
    im.draft("L", (200, 120))
    return ImageStat.Stat(im.convert("L")).mean[0]


HTML = r"""<!doctype html><html><head><meta charset="utf-8"><title>Pilot labelling v0.1</title>
<style>
body{font-family:sans-serif;margin:0;background:#141414;color:#eee}
#bar,#ctl{padding:8px 12px;background:#222;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
#stage{text-align:center;padding:6px}
button{padding:8px 14px;font-size:15px;cursor:pointer;border:1px solid #666;background:#333;color:#eee;border-radius:4px}
button.sel{background:#2d7d46;border-color:#6c6}
input[type=text]{background:#111;color:#eee;border:1px solid #666;padding:5px}
#note{width:340px}
</style></head><body>
<div id="bar">
 <span>Labeller: <input type="text" id="who" placeholder="your name"></span>
 <span id="prog"></span>
 <label><input type="checkbox" id="ov" checked> corridor guide (T)</label>
 <button id="dl">Download CSV</button>
 <span style="color:#999">Keys: 1 low | 2 moderate | 3 high | 4 cannot assess | B borderline | arrows move</span>
</div>
<div id="stage"><canvas id="cv"></canvas></div>
<div id="ctl">
 <button id="prev">&larr; Prev</button>
 <button data-l="low">1 Low</button><button data-l="moderate">2 Moderate</button>
 <button data-l="high">3 High</button><button data-l="cannot_assess">4 Cannot assess</button>
 <label><input type="checkbox" id="bord"> borderline (B)</label>
 <input type="text" id="note" placeholder="optional note: unannotated objects, cue, why unsure">
 <button id="next">Next &rarr;</button>
</div>
<script>
const ITEMS = __ITEMS__;
const KEY = "pilot_state_v0_1";
let S = JSON.parse(localStorage.getItem(KEY) || "{}");
S.labels = S.labels || {}; S.bord = S.bord || {}; S.notes = S.notes || {}; S.secs = S.secs || {}; S.who = S.who || "";
let i = Math.min(S.pos || 0, ITEMS.length - 1), t0 = Date.now(), img = new Image();
const cv = document.getElementById("cv"), cx = cv.getContext("2d");
function save(){ S.pos = i; localStorage.setItem(KEY, JSON.stringify(S)); }
function bank(){ const id = ITEMS[i].id; S.secs[id] = (S.secs[id] || 0) + (Date.now() - t0) / 1000; t0 = Date.now(); }
function draw(){
  const w = Math.min(window.innerWidth - 30, 1150), h = Math.round(w * img.height / img.width);
  cv.width = w; cv.height = h; cx.drawImage(img, 0, 0, w, h);
  if (document.getElementById("ov").checked){
    const P = [[0.30,1.0],[0.70,1.0],[0.53,0.52],[0.47,0.52]];
    cx.beginPath(); P.forEach((p,k)=>{ k? cx.lineTo(p[0]*w,p[1]*h) : cx.moveTo(p[0]*w,p[1]*h); }); cx.closePath();
    cx.fillStyle = "rgba(60,160,255,0.18)"; cx.fill(); cx.strokeStyle = "rgba(60,160,255,0.9)"; cx.lineWidth = 2; cx.stroke();
    [0.58,0.72].forEach(f=>{ cx.beginPath(); cx.moveTo(0,f*h); cx.lineTo(w,f*h); cx.strokeStyle="rgba(255,220,60,0.5)"; cx.setLineDash([6,6]); cx.stroke(); cx.setLineDash([]); });
  }
}
function show(){
  const it = ITEMS[i]; img = new Image(); img.onload = draw; img.src = it.src;
  const done = Object.keys(S.labels).length;
  document.getElementById("prog").textContent = "Image " + (i+1) + " / " + ITEMS.length + "  |  labelled " + done;
  document.querySelectorAll("button[data-l]").forEach(b => b.classList.toggle("sel", S.labels[it.id] === b.dataset.l));
  document.getElementById("bord").checked = !!S.bord[it.id];
  document.getElementById("note").value = S.notes[it.id] || "";
  document.getElementById("who").value = S.who; t0 = Date.now(); save();
}
function go(d){ bank(); i = Math.max(0, Math.min(ITEMS.length - 1, i + d)); show(); }
function setLabel(l){ S.labels[ITEMS[i].id] = l; bank(); show(); }
document.querySelectorAll("button[data-l]").forEach(b => b.onclick = () => setLabel(b.dataset.l));
document.getElementById("prev").onclick = () => go(-1);
document.getElementById("next").onclick = () => go(1);
document.getElementById("ov").onchange = draw;
document.getElementById("bord").onchange = e => { S.bord[ITEMS[i].id] = e.target.checked; save(); };
document.getElementById("note").oninput = e => { S.notes[ITEMS[i].id] = e.target.value; save(); };
document.getElementById("who").oninput = e => { S.who = e.target.value; save(); };
window.onresize = draw;
document.addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT" && e.target.type === "text") return;
  const k = e.key.toLowerCase();
  if (k==="1") setLabel("low"); else if (k==="2") setLabel("moderate"); else if (k==="3") setLabel("high");
  else if (k==="4") setLabel("cannot_assess");
  else if (k==="b"){ const id = ITEMS[i].id; S.bord[id] = !S.bord[id]; show(); }
  else if (k==="t"){ const c = document.getElementById("ov"); c.checked = !c.checked; draw(); }
  else if (e.key==="ArrowRight") go(1); else if (e.key==="ArrowLeft") go(-1);
});
document.getElementById("dl").onclick = () => {
  bank(); save();
  const esc = s => '"' + String(s || "").replace(/"/g, '""') + '"';
  const rows = ["pilot_id,labeller,label,borderline,seconds,note"];
  ITEMS.forEach(it => rows.push([it.id, esc(S.who), S.labels[it.id] || "", S.bord[it.id] ? 1 : 0,
                                 (S.secs[it.id] || 0).toFixed(1), esc(S.notes[it.id])].join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([rows.join("\n")], {type: "text/csv"}));
  a.download = "pilot_labels_" + (S.who || "labeller").replace(/\W+/g, "_") + ".csv"; a.click();
};
show();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--manifest-out", required=True)
    ap.add_argument("--html-out", required=True)
    ap.add_argument("--brightness-cache", required=True)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    root = os.path.expanduser(a.root)
    data = json.load(open(os.path.expanduser(a.json)))

    frames = []
    for st, scene in data.items():
        for fid, fr in scene.get("key_frames", {}).items():
            p = fr.get("image_paths", {}).get("CAM_FRONT")
            if not p:
                continue
            cats = set()
            for k, v in (fr.get("key_object_infos") or {}).items():
                m = TAG.match(k)
                if m and m.group(2) == "CAM_FRONT":
                    cats.add((v or {}).get("Category", "UNKNOWN"))
            frames.append({"scene": st, "frame": fid, "path": p, "abs": resolve(p, root),
                           "log": log_id(p), "group": group_of(cats)})

    cache = os.path.expanduser(a.brightness_cache)
    bright = {}
    if os.path.isfile(cache):
        for r in csv.DictReader(open(cache)):
            bright[r["path"]] = float(r["brightness"])
    todo = [f for f in frames if f["path"] not in bright]
    for n, f in enumerate(todo, 1):
        bright[f["path"]] = brightness(f["abs"])
        if n % 500 == 0:
            print(f"brightness {n}/{len(todo)}")
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["path", "brightness"])
        for p, b in bright.items():
            w.writerow([p, f"{b:.2f}"])

    vals = sorted(bright[f["path"]] for f in frames)
    t1, t2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
    for f in frames:
        b = bright[f["path"]]
        f["bright"] = b
        f["tert"] = 0 if b < t1 else (1 if b < t2 else 2)

    rng = random.Random(a.seed)
    print("frames:", len(frames), "| distinct logs:", len({f['log'] for f in frames}),
          "| scenes:", len(data))
    print("group counts:", dict(Counter(f["group"] for f in frames)))

    used_scenes, log_use, picks = set(), Counter(), []
    for g, target in TARGETS.items():
        pool = defaultdict(list)
        for f in frames:
            if f["group"] == g:
                pool[f["tert"]].append(f)
        for lst in pool.values():
            rng.shuffle(lst)
        got = 0
        while got < target and any(pool.values()):
            for tert in (0, 1, 2):
                if got >= target:
                    break
                cand = [f for f in pool[tert] if f["scene"] not in used_scenes]
                if not cand:
                    continue
                best = min(cand, key=lambda f: (log_use[f["log"]], rng.random()))
                pool[tert].remove(best)
                used_scenes.add(best["scene"]); log_use[best["log"]] += 1
                picks.append(best); got += 1
            if not any([f for f in pool[t] if f["scene"] not in used_scenes] for t in (0, 1, 2)):
                break
        if got < target:
            print(f"WARNING: group {g} short: {got}/{target}")

    rng.shuffle(picks)
    for n, f in enumerate(picks, 1):
        f["pid"] = f"P{n:03d}"

    mp = os.path.expanduser(a.manifest_out)
    os.makedirs(os.path.dirname(mp), exist_ok=True)
    with open(mp, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pilot_id", "scene_token", "frame_id", "log_id", "group",
                    "brightness", "brightness_tertile", "front_image"])
        for f in picks:
            w.writerow([f["pid"], f["scene"], f["frame"], f["log"], f["group"],
                        f"{f['bright']:.1f}", f["tert"], f["path"]])

    items = [{"id": f["pid"], "src": Path(f["abs"]).resolve().as_uri()} for f in picks]
    hp = os.path.expanduser(a.html_out)
    os.makedirs(os.path.dirname(hp), exist_ok=True)
    open(hp, "w").write(HTML.replace("__ITEMS__", json.dumps(items)))

    print("selected:", len(picks), "| by group:", dict(Counter(f["group"] for f in picks)))
    print("by brightness tertile (0=darkest):", dict(Counter(f["tert"] for f in picks)))
    print("distinct logs in pilot:", len({f['log'] for f in picks}))
    print("manifest:", mp)
    print("labelling page:", hp)


if __name__ == "__main__":
    main()
