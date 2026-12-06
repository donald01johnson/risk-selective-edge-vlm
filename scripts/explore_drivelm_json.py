import json, sys
from collections import Counter

path = sys.argv[1]
with open(path) as f:
    data = json.load(f)

print("Top-level type:", type(data).__name__, "| size:", len(data))

def describe(x, depth=0, max_depth=4, key="root"):
    pad = "  " * depth
    if isinstance(x, dict):
        print(f"{pad}{key}: dict({len(x)}) keys[:6]={list(x)[:6]}")
        if depth < max_depth and x:
            k = next(iter(x))
            describe(x[k], depth + 1, max_depth, f"[first] {k}")
    elif isinstance(x, list):
        print(f"{pad}{key}: list({len(x)})")
        if depth < max_depth and x:
            describe(x[0], depth + 1, max_depth, "[0]")
    else:
        print(f"{pad}{key}: {type(x).__name__} = {str(x)[:80]!r}")

describe(data)
