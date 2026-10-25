"""Collect blocks for every recorded window and analyze ordering.

Reads raw_data/*.jsonl (send records), fetches getBlock for each slot
in each measured window, locates our probes by signature, and writes:
  raw_data/blocks/  - full raw block summaries (all txs, fees, positions)
  raw_data/analysis.json - per-validator verdict + evidence
"""
import json, os, glob, datetime
from collections import defaultdict
from rpc import rpc

DATA_DIR = os.environ.get("DATA_DIR", "/raw_data")


def blocks_dir():
    p = os.path.join(DATA_DIR, "blocks")
    os.makedirs(p, exist_ok=True)
    return p


def collect():
    sends = []
    for f in glob.glob(os.path.join(DATA_DIR, "send_*.jsonl")):
        for line in open(f):
            line = line.strip()
            if line:
                sends.append(json.loads(line))
    if not sends:
        print("no send records found")
        return []
    by_window = defaultdict(list)
    for s in sends:
        if s.get("mode") != "live":
            continue
        w = s["window"]
        by_window[(s["validator"], w["start"], w["end"])].append(s)
    results = []
    for (val, wstart, wend), recs in by_window.items():
        for slot in range(wstart, wend + 1):
            out = os.path.join(blocks_dir(), f"block_{slot}.json")
            if os.path.exists(out):
                continue
            b = rpc("getBlock", [slot, {"encoding": "json",
                                        "transactionDetails": "full",
                                        "rewards": False,
                                        "maxSupportedTransactionVersion": 0}])
            if b is None:
                print("slot", slot, "not available (skipped)")
                continue
            slim = {
                "slot": slot,
                "blockhash": b["blockhash"],
                "blockTime": b.get("blockTime"),
                "parentSlot": b.get("parentSlot"),
                "txs": [
                    {
                        "sig": t["transaction"]["signatures"][0],
                        "fee": t["meta"]["fee"],
                        "cu_consumed": t["meta"].get("computeUnitsConsumed"),
                        "index": i,
                        "err": t["meta"]["err"],
                    }
                    for i, t in enumerate(b["transactions"])
                ],
            }
            with open(out, "w") as fh:
                json.dump(slim, fh)
            print("saved block", slot, "txs:", len(slim["txs"]))
        results.append((val, wstart, wend, recs))
    return results


def analyze(results):
    verdicts = []
    for val, wstart, wend, recs in results:
        probes = []
        for r in recs:
            for slot in range(wstart, wend + 1):
                bf = os.path.join(blocks_dir(), f"block_{slot}.json")
                if not os.path.exists(bf):
                    continue
                b = json.load(open(bf))
                for tx in b["txs"]:
                    if tx["sig"] == r["signature"]:
                        probes.append({
                            "sig": r["signature"],
                            "prio_micro": r["priority_micro"],
                            "sent_i": r["i"],
                            "send_ts": r["ts"],
                            "landed_slot": slot,
                            "index_in_block": tx["index"],
                            "fee_paid": tx["fee"],
                        })
        probes.sort(key=lambda p: (p["landed_slot"], p["index_in_block"]))
        # correlations: does higher priority land earlier?
        import math
        n = len(probes)
        if n >= 3:
            xs = [p["prio_micro"] for p in probes]
            ys = [-(p["landed_slot"] * 10_000 + p["index_in_block"]) for p in probes]
            mx, my = sum(xs) / n, sum(ys) / n
            cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
            sy = math.sqrt(sum((y - my) ** 2 for y in ys))
            r_prio = cov / (sx * sy) if sx and sy else 0.0
            # arrival-order preservation
            landed = [p["sent_i"] for p in probes]
            inversions = sum(
                1 for a in range(n) for b_ in range(a + 1, n)
                if landed[a] > landed[b_])
            verdicts.append({
                "validator": val,
                "window": [wstart, wend],
                "probes": probes,
                "pearson_prio_vs_position": round(r_prio, 4),
                "arrival_inversions": inversions,
                "n": n,
                "verdict": "see analysis below",
            })
        else:
            verdicts.append({"validator": val, "window": [wstart, wend],
                             "probes": probes, "n": n,
                             "note": "insufficient probes"})
    out = os.path.join(DATA_DIR, "analysis.json")
    with open(out, "w") as f:
        json.dump({
            "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "verdicts": verdicts,
        }, f, indent=1)
    print("analysis written:", out)
    for v in verdicts:
        print(json.dumps({k: v[k] for k in v if k != "probes"},
                         ensure_ascii=False))


if __name__ == "__main__":
    res = collect()
    if res:
        analyze(res)
    else:
        print("nothing to analyze yet (live sweeps only)")
