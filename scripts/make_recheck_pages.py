#!/usr/bin/env python
"""Build blind re-label pages for the test re-check sample, reusing the template and image links of the original test pages.

python scripts/make_recheck_pages.py --manifest manifests/test_recheck60.csv \
   --orig-pages ~/dissertation/experiments/main_test/donald --out-dir ~/dissertation/experiments/test_recheck --labellers magdalene
"""
import argparse, csv, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_role_set import HTML


def items_of(page):
    i = page.index('[{"id":')
    obj, _ = json.JSONDecoder().raw_decode(page[i:])
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--orig-pages", required=True)
    ap.add_argument("--out-dir", required=True); ap.add_argument("--labellers", default="magdalene")
    ap.add_argument("--batch-size", type=int, default=30); ap.add_argument("--tag", default="recheck")
    a = ap.parse_args()
    src = {}
    for p in sorted(glob.glob(os.path.join(os.path.expanduser(a.orig_pages), "label_test_b*_*.html"))):
        for it in items_of(open(p).read()):
            src[it["id"]] = it["src"]
    print(f"{len(src)} original frames found in {a.orig_pages}")
    rows = list(csv.DictReader(open(a.manifest, newline="")))
    missing = [r["orig_id"] for r in rows if r["orig_id"] not in src]
    assert not missing, f"no image link for {missing[:5]}"
    items = [{"id": r["pilot_id"], "src": src[r["orig_id"]]} for r in rows]
    batches = [items[k:k + a.batch_size] for k in range(0, len(items), a.batch_size)]
    for name in [x.strip() for x in a.labellers.split(",") if x.strip()]:
        d = os.path.join(os.path.expanduser(a.out_dir), name)
        os.makedirs(d, exist_ok=True)
        for k, chunk in enumerate(batches, 1):
            b = f"b{k:02d}"
            page = (HTML.replace("__ITEMS__", json.dumps(chunk)).replace("__KEY__", f"main_{a.tag}_{b}_{name}")
                    .replace("__TAG__", f"{a.tag}_{b}"))
            out = os.path.join(d, f"label_{a.tag}_{b}_{name}.html")
            open(out, "w").write(page)
            print("wrote", out, f"({len(chunk)} frames)")


if __name__ == "__main__":
    main()
