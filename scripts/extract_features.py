#!/usr/bin/env python
"""Save frozen hidden-state features of a VLM for each frame (for linear probes).

The features are the hidden state at the last prompt position, which is the position that predicts the
answer letter, taken from three depths of the language model. Uses the same rubric prompt as vlm_risk_baseline.py.

python scripts/extract_features.py --manifest manifests/main_dev.csv --root ~/dissertation/data --run dev_2b_rubric
"""
import argparse, csv, os, sys, time
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlm_risk_baseline import VLM, question, resolve  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-VL-2B-Instruct")
    ap.add_argument("--prompt", choices=["rubric", "plain"], default="rubric")
    ap.add_argument("--max-side", type=int, default=896)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    rows = list(csv.DictReader(open(os.path.expanduser(a.manifest), newline="")))
    if a.limit:
        rows = rows[:a.limit]
    vlm = VLM(a.model, a.dry_run)
    text = question("risk", a.prompt, [0, 1, 2, 3])
    ids, feats, t0 = [], {"last": [], "d75": [], "d50": []}, time.time()
    for k, r in enumerate(rows, 1):
        img = Image.open(resolve(r["front_image"], os.path.expanduser(a.root))).convert("RGB")
        W, H = img.size
        sc = a.max_side / max(W, H)
        small = img.resize((round(W * sc), round(H * sc))) if sc < 1 else img
        if a.dry_run:
            rng = np.random.default_rng(k)
            hs = [rng.normal(size=64) for _ in range(29)]
        else:
            inputs = vlm._inputs(small, text)
            with vlm.torch.no_grad():
                out = vlm.model(**inputs, output_hidden_states=True)
            assert out.hidden_states is not None, "model did not return hidden states"
            hs = [h[0, -1, :].float().cpu().numpy() for h in out.hidden_states]
        n = len(hs) - 1
        feats["last"].append(hs[n]); feats["d75"].append(hs[int(0.75 * n)]); feats["d50"].append(hs[int(0.5 * n)])
        ids.append(r["pilot_id"])
        if k % 25 == 0 or k == len(rows):
            print(f"  {k}/{len(rows)}  {time.time() - t0:.0f}s")
    outdir = Path("outputs") / a.run
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "features_risk.npz"
    np.savez_compressed(p, ids=np.array(ids), **{k: np.stack(v) for k, v in feats.items()})
    print("saved", p, {k: np.stack(v).shape for k, v in feats.items()})


if __name__ == "__main__":
    main()
