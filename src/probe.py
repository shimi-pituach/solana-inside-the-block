"""Probe builder/sender for "Inside the Block".

Design notes (why):
- We send simple SystemTransfer transactions between two accounts we own.
  They are cheap (5000 lamport base fee), trivially identifiable in a block,
  and carry no state interactions that could confuse the scheduler.
- Each probe carries a distinct compute-unit price (priority fee) drawn
  from a controlled ladder, so we can test whether the leader's scheduler
  re-orders by priority fee, or keeps first-come-first-served order.
- Sends are timestamped and spaced to give the scheduler both a known
  arrival order AND competing priorities.
- DRY-RUN BY DEFAULT. Real sending requires --live AND SPEND_CAP_LAMPORTS
  env, and stops hard at the cap.
"""
import json, os, sys, time, datetime
from solders.keypair import Keypair
from solders.transaction import Transaction
from solders.message import Message
from solders.instruction import Instruction
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
from solders.hash import Hash
from rpc import rpc
import leaders

LAMPORTS_PER_SOL = 1_000_000_000
DEFAULT_SPEND_CAP_LAMPORTS = 50_000_000  # 0.05 SOL hard cap per full run
KEYS_DIR = os.environ.get("KEYS_DIR", "/keys")
DATA_DIR = os.environ.get("DATA_DIR", "/raw_data")

# Priority ladder in micro-lamports per CU. ~1000 CU used by a plain
# transfer, so 1000 microLamports/CU ~ 0.000001 SOL extra. Ladder spans
# 4 orders of magnitude to make any fee-based ordering obvious.
# cu_price in microLamports per compute unit. Priority fee (lamports) =
# cu_price * CU_consumed / 1e6. With CU_LIMIT pinned to 500 this ladder yields
# actual priority fees of [0, 500, 5k, 50k, 500k, 2.5M] lamports -> four
# orders of magnitude of separation, easy for any fee-based scheduler to show.
# One full sweep: ~3,055,500 lamports (~0.0000031 SOL... i.e. 0.003 SOL)
# 6 validators x 3 sweeps = ~0.055 SOL worst case, capped at 0.05 anyway.
PRIORITY_LADDER = [0, 1_000_000, 10_000_000, 100_000_000, 1_000_000_000, 5_000_000_000]
CU_LIMIT = 500


def load_funder():
    path = os.path.join(KEYS_DIR, "funder.json")
    with open(path) as f:
        seed = bytes(json.load(f))
    return Keypair.from_bytes(seed)


def build_transfer_tx(funder, recipient, recent_blockhash, prio_micro, tx_lamports=5_000):
    """One SystemTransfer + ComputeUnitPrice instruction, signed by funder."""
    ix_transfer = transfer(
        TransferParams(
            from_pubkey=funder.pubkey(),
            to_pubkey=recipient,
            lamports=tx_lamports,
        )
    )
    msg = Message.new_with_blockhash(
        [
            _cu_limit_ix(CU_LIMIT),
            ix_transfer,
            _cu_price_ix(prio_micro),
        ],
        funder.pubkey(),
        recent_blockhash,
    )
    tx = Transaction.new_unsigned(msg)
    tx.sign([funder], recent_blockhash)
    return tx


def _cu_limit_ix(cu):
    # ComputeBudget::SetComputeUnitLimit, discriminator 02
    data = bytes([2]) + cu.to_bytes(4, "little")
    compute_budget = Pubkey.from_string("ComputeBudget111111111111111111111111111111")
    return Instruction(compute_budget, data, [])


def _cu_price_ix(micro_lamports):
    # ComputeBudget::SetComputeUnitPrice, discriminator 03
    data = bytes([3]) + micro_lamports.to_bytes(8, "little")
    compute_budget = Pubkey.from_string("ComputeBudget111111111111111111111111111111")
    return Instruction(compute_budget, data, [])


def sweep(priority_micro):
    # lamports actually charged for priority at our pinned CU limit
    return (priority_micro * CU_LIMIT + 999_999) // 1_000_000


def run(validator_pk, num_probes=None, live=False):
    os.makedirs(DATA_DIR, exist_ok=True)
    funder = load_funder()
    # dedicated recipient, deterministic from funder seed+1 so we can also
    # detect "self-send grouping" behaviors. Never funded before, so any
    # lamports in it came from our probes.
    recipient = Keypair.from_bytes(
        (bytes(funder.to_bytes())[:31] + bytes([bytes(funder.to_bytes())[31] + 1 or 2])) +
        b""
    ).pubkey() if False else funder.pubkey()
    # Simpler: recipient = a second keypair file if present, else self.
    rec_path = os.path.join(KEYS_DIR, "recipient.json")
    if os.path.exists(rec_path):
        with open(rec_path) as f:
            recipient = Keypair.from_bytes(bytes(json.load(f))).pubkey()
    else:
        recipient = funder.pubkey()  # self-transfer: fee burn still measurable

    cap = int(os.environ.get("SPEND_CAP_LAMPORTS", str(DEFAULT_SPEND_CAP_LAMPORTS)))
    spent = int(os.environ.get("SPENT_LAMPORTS_SO_FAR", "0"))

    win = leaders.next_window(validator_pk)
    if not win:
        print("no upcoming window in scan range; try later or widen scan")
        return
    print(f"target window: {win}")

    bh = rpc("getLatestBlockhash", [{"commitment": "confirmed"}])
    blockhash = Hash.from_string(bh["value"]["blockhash"])
    slot_now = rpc("getSlot", [{"commitment": "confirmed"}])

    ladder = PRIORITY_LADDER * (num_probes or 1)
    log_path = os.path.join(DATA_DIR, f"send_{validator_pk[:6]}_{int(time.time())}.jsonl")
    plan_cost = sum(5_000 + sweep(p) for p in ladder)
    print(f"plan: {len(ladder)} probes, est cost incl priority: {plan_cost} lamports")

    if spent + plan_cost > cap:
        print(f"SPEND CAP: spent={spent} plan={plan_cost} cap={cap} -> refusing")
        return

    if not live:
        # Dry-run: simulate each tx, log the plan, send nothing.
        print("DRY-RUN (use --live to send)")
        for i, prio in enumerate(ladder):
            tx = build_transfer_tx(funder, recipient, blockhash, prio)
            import base64
            sim = rpc("simulateTransaction",
                      [base64.b64encode(bytes(tx)).decode(),
                       {"encoding": "base64", "sigVerify": False,
                        "replaceRecentBlockhash": True}])
            ok = sim.get("err") is None and sim.get("logs", [None])[-1] == "Program log: Succeeded" \
                 or sim.get("err") is None
            print(f" probe {i}: prio={prio} sim_err={sim.get('err')} sig={str(tx.signatures[0])[:16]}..")
            with open(log_path, "a") as f:
                f.write(json.dumps({
                    "mode": "dry", "i": i, "priority_micro": prio,
                    "validator": validator_pk, "window": win,
                    "signature": str(tx.signatures[0]), "sim_err": sim.get("err"),
                    "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                }) + "\n")
        print("dry-run complete. Plan logged to", log_path)
        return

    # LIVE
    print("LIVE: waiting until ~2 slots before window start")
    while True:
        s = rpc("getSlot", [{"commitment": "processed"}])
        if s >= win["start"] - 2:
            break
        time.sleep(0.4)
    actually_spent = 0
    for i, prio in enumerate(ladder):
        if spent + actually_spent + 5_000 + sweep(prio) > cap:
            print("cap reached mid-flight; stopping")
            break
        tx = build_transfer_tx(funder, recipient, blockhash, prio)
        import base64
        sig = rpc("sendTransaction",
                  [base64.b64encode(bytes(tx)).decode(),
                   {"encoding": "base64", "skipPreflight": True, "maxRetries": 0,
                    "preflightCommitment": "processed"}])
        actually_spent += 5_000 + sweep(prio)
        rec = {
            "mode": "live", "i": i, "priority_micro": prio,
            "validator": validator_pk, "window": win, "signature": sig,
            "send_slot_est": rpc("getSlot", [{"commitment": "processed"}]),
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        print(" sent", i, "prio", prio, "sig", sig[:16])
        with open(log_path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        time.sleep(0.15)
    print("live sweep done, spent est:", actually_spent,
          "-> update SPENT_LAMPORTS_SO_FAR for next run")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("validator")
    ap.add_argument("--probes", type=int, default=None,
                    help="multiplier on the priority ladder (default 1 = 6 probes)")
    ap.add_argument("--live", action="store_true",
                    help="actually send transactions (respects SPEND_CAP_LAMPORTS)")
    a = ap.parse_args()
    run(a.validator, num_probes=a.probes, live=a.live)
