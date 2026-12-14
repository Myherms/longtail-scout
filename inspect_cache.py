import json, glob
vals = []
for p in glob.glob('/home/hermes/longtail-scout/out/.cgcache/*.json'):
    try:
        d = json.load(open(p))
    except Exception:
        continue
    if isinstance(d, list) and d and isinstance(d[0], dict) and 'market_cap' in d[0]:
        for r in d:
            vals.append((r.get('market_cap') or 0, r.get('symbol'), r.get('total_volume') or 0))
print("rows:", len(vals))
zs = [v for v in vals if v[0] == 0]
print("mcap 0:", len(zs))
nz = sorted([v for v in vals if v[0] > 0])
print("non-zero:", len(nz), "min:", nz[0][0] if nz else None, "max:", nz[-1][0] if nz else None)
inrange = [v for v in nz if 750_000 <= v[0] <= 60_000_000]
print("dalam rentang 750k-60M:", len(inrange))
for v in inrange[:8]:
    print(f"  {v[1]:12s} mcap=${v[0]:,.0f} vol=${v[2]:,.0f}")
