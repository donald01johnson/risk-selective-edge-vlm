#!/usr/bin/env python
"""Zero-shot VLM baseline for single-image driving-scene risk assessment (Qwen3-VL family).

Modes
  score     multiple-choice scoring: probabilities over the answer letters from ONE forward pass
            (risk level or visibility grade). Options are asked in two orders and averaged to cancel letter bias.
  describe  greedy generation of a short JSON list of the objects that matter (label + rough position words).
            Boxes are NOT requested: the 2B model's own boxes were unreliable, so object claims are verified later
            by an independent detector. Truncated or messy JSON is salvaged object by object.

Outputs go to outputs/<run>/ as JSONL, one line per frame; reruns skip frames already written.
Use --dry-run to test the plumbing without loading a model.
"""
import argparse, csv, json, os, random, re, time
from pathlib import Path
from PIL import Image, ImageDraw

LABELS = ["low", "moderate", "high", "cannot_assess"]
VIS = ["none", "slight", "clear", "severe"]
LETTERS = ["A", "B", "C", "D"]

RUBRIC = """You assess ONE front-camera driving image. Judge only what is visible in this single frame.
Corridor: the area directly ahead that the vehicle would occupy if it continued straight on the road.
Distance bands use the lowest visible point of an object: far = just below the horizon, mid = middle of the road area, near = lower part of the image.
Levels:
- low: nothing visible calls for more than ordinary caution; visibility is none or slight.
- moderate: any of: a vehicle or obstruction overlapping the corridor at mid range; a vehicle close beside the corridor at near range; a pedestrian or cyclist beside the corridor at mid range (not one on a separate pavement walking along or away from the road); a vehicle at or entering a junction ahead at mid range; clear visibility reduction (night, glare, heavy rain, fog, heavy droplets) even with no actor; the ego vehicle is at or approaching a junction or turn where the view of cross traffic is blocked.
- high: any of: a pedestrian or cyclist in the corridor or at its edge at near or mid range; a vehicle or large obstruction in the corridor at near range; cross traffic in the corridor ahead at near or mid range; a pedestrian or cyclist beside the corridor at mid range together with clear visibility reduction.
- cannot_assess: only if you cannot locate the corridor or cannot tell whether any road user is in or beside it. Unknown motion or intent is never a reason.
A few droplets or mild dimness (slight visibility) does not change the level."""

PLAIN = ("You assess ONE front-camera driving image. Judge only what is visible. How much caution does the scene call for "
         "from a driver-assistance point of view? low = ordinary caution, moderate = noticeable caution, "
         "high = immediate caution, cannot_assess = the frame cannot be judged.")

VIS_DEF = """Grade the visibility in this front-camera driving image.
- none: no visible degradation.
- slight: some degradation (a few droplets, mild dimness) but distant road users are still easy to distinguish.
- clear: night, glare, heavy rain, fog or heavy droplets; distant road users are hard to distinguish.
- severe: the road or road users cannot be located.
Droplets or dirt on the lens count as a visibility reduction."""

DESCRIBE = """List up to 8 road users, vehicles, traffic signals and obstacles in this driving image that matter for assessing driving risk. Do not repeat the same object. For each give a short label and where it is: left, center or right; near, mid or far. Do not output coordinates.
Output JSON only, in exactly this form:
{"objects": [{"label": "pedestrian", "where": "right, mid"}], "risk": "low|moderate|high|cannot_assess", "evidence": "one short sentence naming the objects that justify the risk"}"""


def resolve(path, root):
    p = path.replace("\\", "/")
    while p.startswith("../"):
        p = p[3:]
    return os.path.join(root, p)


def question(task, prompt, order):
    labels = LABELS if task == "risk" else VIS
    opts = [labels[i] for i in order]
    lines = "\n".join(f"{LETTERS[k]}. {opts[k]}" for k in range(len(opts)))
    if task == "risk":
        head = RUBRIC if prompt == "rubric" else PLAIN
        return head + "\n\nWhich level applies?\n" + lines + "\nAnswer with a single letter."
    return VIS_DEF + "\n\nWhich visibility grade applies?\n" + lines + "\nAnswer with a single letter."


class VLM:
    def __init__(self, name, dry):
        self.dry = dry
        if dry:
            return
        import torch
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
        self.torch = torch
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(name, dtype=torch.bfloat16, device_map="cuda")
        self.model.eval()
        self.processor = AutoProcessor.from_pretrained(name)
        tok = self.processor.tokenizer
        self.letter_ids = [tok.convert_tokens_to_ids(l) for l in LETTERS]
        for l, i in zip(LETTERS, self.letter_ids):
            assert isinstance(i, int) and i >= 0 and tok.decode([i]).strip() == l, f"letter {l} is not a single token"

    def _inputs(self, image, text):
        messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": text}]}]
        chat = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=[chat], images=[image], padding=True, return_tensors="pt")
        return inputs.to(self.model.device)

    def mcq(self, image, text, n):
        if self.dry:
            r = [random.random() for _ in range(n)]
            return [x / sum(r) for x in r], 500
        inputs = self._inputs(image, text)
        with self.torch.no_grad():
            logits = self.model(**inputs).logits[0, -1, :].float()
        sel = logits[self.letter_ids[:n]]
        return self.torch.softmax(sel, dim=-1).tolist(), int(inputs["input_ids"].shape[1])

    def generate(self, image, text, max_new_tokens):
        if self.dry:
            if random.random() < 0.5:
                return '```json\n{"objects": [{"label": "car", "where": "left, near"}, {"label": "pedestrian", "where": "right, mid"}], "risk": "high", "evidence": "dry run"}\n```'
            return '```json\n{"objects": [{"label": "car", "where": "left, near", "risk": "low"}, {"label": "bus", "where": "center, far", "bbox_2d": [10, 20, 30, 40]}, {"label": "truck", "where"'
        inputs = self._inputs(image, text)
        with self.torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
        return self.processor.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]


def parse_objects(text):
    """Return (objects, risk, evidence, strict_ok). Complete JSON is used when valid; otherwise every
    complete {...} object that has a label is salvaged, so a truncated answer still yields its first objects."""
    t = text.strip()
    s, e = t.find("{"), t.rfind("}")
    js = None
    if s >= 0 and e > s:
        try:
            js = json.loads(t[s:e + 1])
        except Exception:
            js = None
    objs = []
    if js is not None and isinstance(js.get("objects"), list):
        cand = [o for o in js["objects"] if isinstance(o, dict)]
        risk, evid = js.get("risk"), js.get("evidence")
        strict = True
    else:
        cand = []
        for m in re.finditer(r"\{[^{}]*\}", t):
            try:
                o = json.loads(m.group(0))
            except Exception:
                continue
            if isinstance(o, dict) and "label" in o:
                cand.append(o)
        risk, evid = None, None   # per-object fields can be mistaken for the frame-level ones, so leave them empty
        strict = False
    for o in cand:
        if "label" not in o:
            continue
        rec = {"label": str(o.get("label", "")), "where": str(o.get("where", ""))}
        bb = o.get("bbox_2d")
        if isinstance(bb, list) and len(bb) == 4 and all(isinstance(v, (int, float)) for v in bb):
            rec["bbox_rel1000"] = bb
        objs.append(rec)
    return objs, risk, evid, strict


def sync(vlm):
    if not vlm.dry:
        vlm.torch.cuda.synchronize()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-VL-2B-Instruct")
    ap.add_argument("--mode", choices=["score", "describe"], default="score")
    ap.add_argument("--task", choices=["risk", "visibility"], default="risk")
    ap.add_argument("--prompt", choices=["rubric", "plain"], default="rubric")
    ap.add_argument("--max-side", type=int, default=896, help="longest image side sent to the model")
    ap.add_argument("--no-debias", action="store_true", help="ask options in one order only")
    ap.add_argument("--max-new-tokens", type=int, default=500)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    root = os.path.expanduser(a.root)
    rows = list(csv.DictReader(open(os.path.expanduser(a.manifest), newline="")))
    if a.limit:
        rows = rows[:a.limit]
    outdir = Path("outputs") / a.run
    outdir.mkdir(parents=True, exist_ok=True)
    fname = f"score_{a.task}.jsonl" if a.mode == "score" else "describe.jsonl"
    outp = outdir / fname
    done = set()
    if outp.exists():
        done = {json.loads(l)["id"] for l in open(outp) if l.strip()}
    todo = [r for r in rows if r["pilot_id"] not in done]
    print(f"{len(rows)} frames | already done {len(done)} | to run {len(todo)} | model {a.model} | {a.mode}")

    vlm = VLM(a.model, a.dry_run)
    n_opts = 4
    orders = [list(range(n_opts))] + ([] if a.no_debias else [list(reversed(range(n_opts)))])
    labels = LABELS if a.task == "risk" else VIS
    times = []
    with open(outp, "a") as fh:
        for k, r in enumerate(todo, 1):
            img = Image.open(resolve(r["front_image"], root)).convert("RGB")
            W, H = img.size
            sc = a.max_side / max(W, H)
            small = img.resize((round(W * sc), round(H * sc))) if sc < 1 else img
            sync(vlm); t0 = time.time()
            if a.mode == "score":
                acc = {l: 0.0 for l in labels}
                per_order, ntok = [], 0
                for order in orders:
                    p, ntok = vlm.mcq(small, question(a.task, a.prompt, order), n_opts)
                    d = {labels[order[j]]: p[j] for j in range(n_opts)}
                    per_order.append(d)
                    for l in labels:
                        acc[l] += d[l] / len(orders)
                rec = {"id": r["pilot_id"], "task": a.task, "prompt": a.prompt, "probs": acc,
                       "probs_by_order": per_order, "n_tokens": ntok}
            else:
                raw = vlm.generate(small, DESCRIBE, a.max_new_tokens)
                objs, risk, evid, strict = parse_objects(raw)
                rec = {"id": r["pilot_id"], "raw": raw, "parse_ok": strict, "salvaged": (not strict) and len(objs) > 0,
                       "n_objects": len(objs), "objects": objs, "risk": risk, "evidence": evid, "size": [W, H]}
            sync(vlm)
            rec["seconds"] = round(time.time() - t0, 3)
            rec["model"] = a.model
            rec["max_side"] = a.max_side
            times.append(rec["seconds"])
            fh.write(json.dumps(rec) + "\n"); fh.flush()
            if k % 10 == 0 or k == len(todo):
                print(f"  {k}/{len(todo)}  last {rec['seconds']}s")
    if times:
        times.sort()
        msg = f"done: median {times[len(times)//2]:.2f}s per frame over {len(times)} frames"
        if not a.dry_run:
            msg += f" | peak GPU memory {vlm.torch.cuda.max_memory_allocated() / 2**30:.1f} GiB"
        print(msg, "->", outp)


if __name__ == "__main__":
    main()
