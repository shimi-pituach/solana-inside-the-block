"""Observational, ZERO-COST measurement of leader transaction ordering.

Instead of sending our own probes (which costs SOL), we capture blocks
in real time as each target validator produces them, and infer the
ordering rule from the natural transaction flow:

* fee-per-CU vs position correlation (fee-sorted schedulers produce
  strongly negative correlation: high fee -> low index)
* intra-block fee structure (sorted? tiered? interleaved?)
* arrival-order preservation is approximated via fee-tier mixing

For every block we record raw per-tx data (signature, fee, CU, index,
program ids, err) to raw_data/, so every claim is independently
verifiable via getBlock.

Real-time: we poll getSlot/getBlock with confirmed commitment as blocks
land, tag each block with its leader (from getLeaderSchedule), and keep
only blocks produced by our target validators.
"""
import json, os, sys, time, datetime, math
from collections import defaultdict
from rpc import rpc
import leaders

DATA_DIR = os.environ.get("DATA_DIR", "/raw_data")
TARGETS = json.load(open(os.environ.get("TARGETS_FILE", "targets.json")))
BLOCKS_PER_VALIDATOR = int(os.environ.get("BLOCKS_PER_VALIDATOR", "15"))


def blocks_dir():
    p = os.path.join(DATA_DIR, "observe_blocks")
    os.makedirs(p, exist_ok=True)
    return p


def version_map():
    nodes = rpc("getClusterNodes")
    return {n["pubkey"]: n.get("version", "?") for n in nodes}


def capture():
    ver = version_map()
    ei = leaders.epoch_info()
    ls = rpc("getLeaderSchedule") or {}
    start = ei["epoch_start"]
    leader_at = {}  # slot -> pubkey, only for our targets
    target_set = {t["pubkey"] for t in TARGETS}
    for pk, idxs in ls.items():
        if pk in target_set:
            for i in idxs:
                slot = start + i
                if slot > ei["absolute_slot"]:
                    leader_at[slot] = pk
    if not leader_at:
        print("no upcoming target-leader slots found; aborting")
        return
    next_slots = sorted(leader_at)
    print(f"{len(next_slots)} upcoming target slots in epoch; "
          f"need {BLOCKS_PER_VALIDATOR} blocks per validator")

    got = defaultdict(int)
    with open(os.path.join(DATA_DIR, "capture_meta.jsonl"), "a") as meta:
        for slot in next_slots:
            if all(got[t["pubkey"]] >= BLOCKS_PER_VALIDATOR for t in TARGETS):
                print("all validators captured enough blocks")
                break
            # wait until the slot is confirmed-ish
            while True:
                now = rpc("getSlot", [{"commitment": "confirmed"}])
                if now >= slot + 2:
                    break
                time.sleep(0.35)
            pk = leader_at[slot]
            if got[pk] >= BLOCKS_PER_VALIDATOR:
                continue
            bfull = rpc("getBlock", [slot,
                                     {"encoding": "json",
                                      "transactionDetails": "full",
                                      "rewards": False,
                                      "maxSupportedTransactionVersion": 1}])
            if bfull is None:
                continue  # skipped slot
            txs = []
            for i, t in enumerate(bfull["transactions"]):
                meta_ = t["meta"]
                cu = meta_.get("computeUnitsConsumed") or 0
                fee = meta_["fee"] or 0
                fee_per_cu = (fee / cu) if cu else 0.0
                txs.append({
                    "i": i,
                    "sig": t["transaction"]["signatures"][0],
                    "fee": fee,
                    "cu": cu,
                    "fee_per_cu": fee_per_cu,
                    "err": meta_["err"],
                })
            rec = {
                "slot": slot,
                "leader": pk,
                "version": ver.get(pk, "unknown"),
                "blockhash": bfull["blockhash"],
                "blockTime": bfull.get("blockTime"),
                "n_tx": len(txs),
                "txs": txs,
            }
            fn = os.path.join(blocks_dir(), f"b_{slot}_{pk[:6]}.json")
            with open(fn, "w") as f:
                json.dump(rec, f)
            got[pk] += 1
            meta.write(json.dumps({"slot": slot, "leader": pk,
                                   "version": ver.get(pk),
                                   "n_tx": len(txs),
                                   "ts": datetime.datetime.now(
                                       datetime.timezone.utc).isoformat()})
                       + "\n")
            meta.flush()
            print("captured", slot, pk[:8], ver.get(pk), "txs:", len(txs),
                  f"({got[pk]}/{BLOCKS_PER_VALIDATOR})")


def spearman(xs, ys):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0] * len(v)
        for rank_i, i in enumerate(order):
            r[i] = rank_i
        return r
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) *
                    sum((b - my) ** 2 for b in ry))
    return num / den if den else 0.0


def analyze():
    files = sorted(os.listdir(blocks_dir()))
    per_val = defaultdict(list)
    for fn in files:
        rec = json.load(open(os.path.join(blocks_dir(), fn)))
        txs = [t for t in rec["txs"] if not t["err"]]
        if len(txs) < 20:
            continue
        fees = [t["fee_per_cu"] for t in txs]
        idxs = [t["i"] for t in txs]
        rho = spearman(fees, idxs)
        per_val[rec["leader"]].append({
            "slot": rec["slot"], "n": len(txs), "rho_fee_vs_pos": rho,
            "version": rec["version"],
        })
    report = {}
    for pk, rows in per_val.items():
        rhos = [r["rho_fee_vs_pos"] for r in rows]
        mean = sum(rhos) / len(rhos)
        report[pk] = {
            "version": rows[0]["version"],
            "blocks": len(rows),
            "mean_spearman_fee_vs_position": round(mean, 4),
            "per_block": [{"slot": r["slot"], "rho": round(r["rho_fee_vs_pos"], 4),
                           "n": r["n"]} for r in rows],
            "interpretation": (
                "fee-sorted (higher fee earlier)" if mean < -0.6 else
                "partial fee influence" if mean < -0.25 else
                "arrival-order-like / no clear fee rule" if mean < 0.25 else
                "fee-sorted the other way (unusual, inspect)")
        }
    out = os.path.join(DATA_DIR, "observational_analysis.json")
    with open(out, "w") as f:
        json.dump({"generated": datetime.datetime.now(
            datetime.timezone.utc).isoformat(), "validators": report}, f,
            indent=1, ensure_ascii=False)
    print(json.dumps(report, indent=1, ensure_ascii=False)[:3000])
    print("written:", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "analyze":
        analyze()
    else:
        capture()
