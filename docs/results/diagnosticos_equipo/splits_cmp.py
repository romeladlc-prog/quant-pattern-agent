import json, sys, csv
d = sys.argv[1]
m = json.load(open(f"C:/dev/quant/data/{d}/metadata.json"))
ref = {(r["symbol"], r["ex_date"][:10], float(r["split_ratio"])) for r in csv.DictReader(open("C:/dev/quant/logs/ac06_2_splits_8117eff.csv"))}
got = set()
for s, v in m.items():
    for date, ratio in v.get("splits", {}).items():
        got.add((s, date[:10], float(ratio)))
print("assets", len(m), "refused", [s for s, v in m.items() if len(v) == 1])
print("ref", len(ref), "applied", len(got), "only_ref", sorted(ref - got), "only_applied", sorted(got - ref))
