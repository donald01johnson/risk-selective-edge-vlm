#!/usr/bin/env python
"""Draw a labelled-set (dev / cal / test) from the frozen log roles and build labelling pages.

* only frames from logs whose role matches --role (splits/log_roles_v1.csv)
* excludes every scene in --exclude-manifest files (pilot, batch 1, earlier sets)
* group mix follows the batch design: 40% vru, 30% vehicle_only, 14% static_only, rest no_objects
  (shortfalls are filled from the other groups and reported)
* brightness tertiles are rotated so dark, medium and bright frames are all present
* per-log cap and per-scene cap limit how much any one drive or scene contributes
* items are cut into pages of --batch-size; each labeller gets their own page and storage key
"""
import argparse, csv, json, os, random, re
from collections import Counter, defaultdict
from pathlib import Path
from PIL import Image, ImageStat

TAG = re.compile(r"<(c\d+),(CAM_[A-Z_]+),([-\d.]+),([-\d.]+)>")
SHARE = {"vru": 0.40, "vehicle_only": 0.30, "static_only": 0.14}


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


HTML = r"""<!doctype html><html><head><meta charset="utf-8"><title>Labelling (rubric v0.2.1)</title>
<style>
body{font-family:sans-serif;margin:0;background:#141414;color:#eee}
#bar,#ctl,#vis{padding:8px 12px;background:#222;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
#vis{background:#1b1b1b}
#stage{text-align:center;padding:6px}
button{padding:8px 14px;font-size:15px;cursor:pointer;border:1px solid #666;background:#333;color:#eee;border-radius:4px}
button.sel{background:#2d7d46;border-color:#6c6}
input[type=text]{background:#111;color:#eee;border:1px solid #666;padding:5px}
#note{width:380px}
.k{color:#999}
</style></head><body>
<div id="bar">
 <span>Labeller: <input type="text" id="who" placeholder="your name"></span>
 <span id="prog"></span>
 <label><input type="checkbox" id="ov" checked> corridor guide (T)</label>
 <button id="dl">Download CSV</button>
 <span class="k">Label: 1 low | 2 moderate | 3 high | 4 cannot assess &nbsp; Visibility: 5 none | 6 slight | 7 clear | 8 severe &nbsp; B borderline | arrows move</span>
</div>
<div id="stage"><canvas id="cv"></canvas></div>
<div id="vis"><b>Visibility:</b>
 <button data-v="none">5 none</button><button data-v="slight">6 slight</button>
 <button data-v="clear">7 clear</button><button data-v="severe">8 severe</button>
 <span class="k">droplets or dirt on the lens count as reduced visibility</span>
</div>
<div id="ctl">
 <button id="prev">&larr; Prev</button>
 <button data-l="low">1 Low</button><button data-l="moderate">2 Moderate</button>
 <button data-l="high">3 High</button><button data-l="cannot_assess">4 Cannot assess</button>
 <label><input type="checkbox" id="bord"> borderline (B)</label>
 <input type="text" id="note" placeholder="note: required for borderline, cannot assess, or an object the boxes miss">
 <button id="next">Next &rarr;</button>
</div>
<script>
const ITEMS = __ITEMS__;
const KEY = "__KEY__";
let S = JSON.parse(localStorage.getItem(KEY) || "{}");
S.labels = S.labels || {}; S.vis = S.vis || {}; S.bord = S.bord || {}; S.notes = S.notes || {}; S.secs = S.secs || {}; S.who = S.who || "";
let i = Math.min(S.pos || 0, ITEMS.length - 1), t0 = Date.now(), img = new Image();
const cv = document.getElementById("cv"), cx = cv.getContext("2d");
function save(){ S.pos = i; localStorage.setItem(KEY, JSON.stringify(S)); }
function bank(){ const id = ITEMS[i].id; S.secs[id] = (S.secs[id] || 0) + (Date.now() - t0) / 1000; t0 = Date.now(); }
function draw(){
  const w = Math.min(window.innerWidth - 30, 1100), h = Math.round(w * img.height / img.width);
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
  const done = ITEMS.filter(x => S.labels[x.id] && S.vis[x.id]).length;
  document.getElementById("prog").textContent = "Image " + (i+1) + " / " + ITEMS.length + "  |  complete (label + visibility): " + done;
  document.querySelectorAll("button[data-l]").forEach(b => b.classList.toggle("sel", S.labels[it.id] === b.dataset.l));
  document.querySelectorAll("button[data-v]").forEach(b => b.classList.toggle("sel", S.vis[it.id] === b.dataset.v));
  document.getElementById("bord").checked = !!S.bord[it.id];
  document.getElementById("note").value = S.notes[it.id] || "";
  document.getElementById("who").value = S.who; t0 = Date.now(); save();
}
function go(d){ bank(); i = Math.max(0, Math.min(ITEMS.length - 1, i + d)); show(); }
function setLabel(l){ S.labels[ITEMS[i].id] = l; bank(); show(); }
function setVis(v){ S.vis[ITEMS[i].id] = v; bank(); show(); }
document.querySelectorAll("button[data-l]").forEach(b => b.onclick = () => setLabel(b.dataset.l));
document.querySelectorAll("button[data-v]").forEach(b => b.onclick = () => setVis(b.dataset.v));
document.getElementById("prev").onclick = () => go(-1);
document.getElementById("next").onclick = () => go(1);
document.getElementById("ov").onchange = draw;
document.getElementById("bord").onchange = e => { S.bord[ITEMS[i].id] = e.target.checked; save(); };
document.getElementById("note").oninput = e => { S.notes[ITEMS[i].id] = e.target.value; save(); };
document.getElementById("who").oninput = e => { S.who = e.target.value; save(); };
window.onresize = draw;
const VIS = {"5":"none","6":"slight","7":"clear","8":"severe"};
document.addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT" && e.target.type === "text") return;
  const k = e.key.toLowerCase();
  if (k==="1") setLabel("low"); else if (k==="2") setLabel("moderate"); else if (k==="3") setLabel("high");
  else if (k==="4") setLabel("cannot_assess");
  else if (VIS[k]) setVis(VIS[k]);
  else if (k==="b"){ const id = ITEMS[i].id; S.bord[id] = !S.bord[id]; show(); }
  else if (k==="t"){ const c = document.getElementById("ov"); c.checked = !c.checked; draw(); }
  else if (e.key==="ArrowRight") go(1); else if (e.key==="ArrowLeft") go(-1);
});
document.getElementById("dl").onclick = () => {
  bank(); save();
  const warn = [];
  ITEMS.forEach(it => {
    const id = it.id, w = [];
    if (!S.labels[id]) w.push("no label");
    if (!S.vis[id]) w.push("no visibility");
    if ((S.bord[id] || S.labels[id] === "cannot_assess") && !(S.notes[id] || "").trim()) w.push("note needed");
    if (w.length) warn.push(id + ": " + w.join(", "));
  });
  if (warn.length && !confirm(warn.length + " item(s) incomplete:\n" + warn.slice(0, 15).join("\n") +
      (warn.length > 15 ? "\n..." : "") + "\n\nDownload anyway?")) return;
  const esc = s => '"' + String(s || "").replace(/"/g, '""') + '"';
  const rows = ["pilot_id,labeller,label,visibility,borderline,seconds,note"];
  ITEMS.forEach(it => rows.push([it.id, esc(S.who), S.labels[it.id] || "", S.vis[it.id] || "", S.bord[it.id] ? 1 : 0,
                                 (S.secs[it.id] || 0).toFixed(1), esc(S.notes[it.id])].join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([rows.join("\n")], {type: "text/csv"}));
  a.download = "__TAG___labels_" + (S.who || "labeller").replace(/\W+/g, "_") + ".csv"; a.click();
};
show();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--roles-csv", required=True)
    ap.add_argument("--role", required=True, choices=["dev", "cal", "test", "pool"])
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--per-log-cap", type=int, default=25)
    ap.add_argument("--per-scene-cap", type=int, default=2)
    ap.add_argument("--exclude-manifest", action="append", default=[])
    ap.add_argument("--prefix", required=True, help="item id prefix, e.g. D, C, T")
    ap.add_argument("--manifest-out", required=True)
    ap.add_argument("--html-dir", required=True)
    ap.add_argument("--labellers", default="donald,magdalene")
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--brightness-cache", required=True)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    root = os.path.expanduser(a.root)
    data = json.load(open(os.path.expanduser(a.json)))

    role_logs = {r["log_id"] for r in csv.DictReader(open(os.path.expanduser(a.roles_csv))) if r["role"] == a.role}
    excluded = set()
    for mp in a.exclude_manifest:
        for r in csv.DictReader(open(os.path.expanduser(mp))):
            excluded.add(r["scene_token"])

    frames = []
    for st, scene in data.items():
        for fid, fr in scene.get("key_frames", {}).items():
            p = fr.get("image_paths", {}).get("CAM_FRONT")
            if not p:
                continue
            lg = log_id(p)
            cats = set()
            for k, v in (fr.get("key_object_infos") or {}).items():
                m = TAG.match(k)
                if m and m.group(2) == "CAM_FRONT":
                    cats.add((v or {}).get("Category", "UNKNOWN"))
            frames.append({"scene": st, "frame": fid, "path": p, "abs": resolve(p, root),
                           "log": lg, "group": group_of(cats)})

    cache = os.path.expanduser(a.brightness_cache)
    os.makedirs(os.path.dirname(cache) or ".", exist_ok=True)
    bright = {}
    if os.path.isfile(cache):
        for r in csv.DictReader(open(cache)):
            bright[r["path"]] = float(r["brightness"])
    for f in [f for f in frames if f["path"] not in bright]:
        bright[f["path"]] = brightness(f["abs"])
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

    avail = [f for f in frames if f["log"] in role_logs and f["scene"] not in excluded]
    print(f"role {a.role}: {len(role_logs)} logs | candidate frames after exclusions: {len(avail)} | "
          f"scenes: {len({f['scene'] for f in avail})}")
    print("candidate groups:", dict(Counter(f["group"] for f in avail)))

    rng = random.Random(a.seed)
    quota = {g: round(s * a.n) for g, s in SHARE.items()}
    quota["no_objects"] = a.n - sum(quota.values())
    pools = defaultdict(list)
    for f in avail:
        pools[f["group"]].append(f)
    scene_use, log_use, picks, chosen = Counter(), Counter(), [], set()

    def take(group, k):
        got = 0
        for i in range(k):
            best = None
            for t in [(i + j) % 3 for j in range(3)]:
                cand = [f for f in pools[group] if f["tert"] == t and id(f) not in chosen
                        and scene_use[f["scene"]] < a.per_scene_cap and log_use[f["log"]] < a.per_log_cap]
                if cand:
                    best = min(cand, key=lambda f: (scene_use[f["scene"]], log_use[f["log"]], rng.random()))
                    break
            if best is None:
                break
            chosen.add(id(best)); scene_use[best["scene"]] += 1; log_use[best["log"]] += 1
            picks.append(best); got += 1
        return got

    short = 0
    for g in sorted(quota, key=lambda x: len(pools[x])):   # rarest group first, so it is not starved by the scene cap
        got = take(g, quota[g])
        if got < quota[g]:
            print(f"shortfall in {g}: {got}/{quota[g]}")
            short += quota[g] - got
    for g in sorted(quota, key=lambda x: -len(pools[x])):
        if short <= 0:
            break
        got = take(g, short)
        if got:
            print(f"filled {got} frame(s) from {g}")
        short -= got
    if len(picks) < a.n:
        print(f"WARNING: only {len(picks)} of {a.n} frames available under the caps")

    rng.shuffle(picks)
    for n, f in enumerate(picks, 1):
        f["pid"] = f"{a.prefix}{n:03d}"
        f["batch"] = f"b{(n - 1) // a.batch_size + 1:02d}"

    mp = os.path.expanduser(a.manifest_out)
    os.makedirs(os.path.dirname(mp), exist_ok=True)
    with open(mp, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pilot_id", "scene_token", "frame_id", "log_id", "group", "brightness",
                    "brightness_tertile", "front_image", "role", "batch"])
        for f in picks:
            w.writerow([f["pid"], f["scene"], f["frame"], f["log"], f["group"], f"{f['bright']:.1f}",
                        f["tert"], f["path"], a.role, f["batch"]])

    base = os.path.expanduser(a.html_dir)
    tag = f"{a.role}"
    batches = sorted({f["batch"] for f in picks})
    for name in [x.strip() for x in a.labellers.split(",") if x.strip()]:
        d = os.path.join(base, name)
        os.makedirs(d, exist_ok=True)
        for b in batches:
            items = [{"id": f["pid"], "src": Path(f["abs"]).resolve().as_uri()} for f in picks if f["batch"] == b]
            page = (HTML.replace("__ITEMS__", json.dumps(items)).replace("__KEY__", f"main_{tag}_{b}_{name}")
                    .replace("__TAG__", f"{tag}_{b}"))
            open(os.path.join(d, f"label_{tag}_{b}_{name}.html"), "w").write(page)

    print("selected:", len(picks), "| groups:", dict(Counter(f["group"] for f in picks)))
    print("brightness tertiles (0=darkest):", dict(Counter(f["tert"] for f in picks)))
    print("logs used:", len({f['log'] for f in picks}), "| max frames per log:", max(log_use.values()),
          "| max per scene:", max(scene_use.values()), "| scenes:", len({f['scene'] for f in picks}))
    print("pages:", len(batches), "per labeller in", base)
    print("manifest:", mp)


if __name__ == "__main__":
    main()
