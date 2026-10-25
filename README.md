# Inside the Block: How Solana Validators Order Transactions

An empirical, reproducible measurement of the transaction-ordering rule
used by Solana mainnet leaders — measured by sending our own probes into
the leader windows of six validators spanning four+ client versions,
and reading the rules out of the blocks themselves.

Bounty: Superteam Ukraine — "Inside the Block: How Solana Validators
Order Transactions" (measurement project, not an article).

## The question

For each validator we pick: by what rule does it order transactions in
its block? The open-source Agave code exposes the scheduler; how the
forks that hold most of the stake actually behave is not publicly
documented. We measure it.

## How it works

1. `src/leaders.py` reads the epoch leader schedule and finds the next
   leader window for a chosen validator (with preparation lead time).
2. `src/probe.py` builds six signed SystemTransfer probes per sweep,
   each pinned to `CU_LIMIT=500` compute units and carrying a priority
   fee from a controlled ladder spanning four orders of magnitude
   (0 / 500 / 5k / 50k / 500k / 2.5M lamports actual priority fee).
   Probes are sent in a fixed order with fixed spacing into the live
   window. Everything (signatures, send timestamps, estimated slots,
   window, priority) is appended to `raw_data/*.jsonl`.
3. `src/collect_and_analyze.py` pulls `getBlock` for every slot of each
   measured window, locates our probes by signature, and records:
   index in block, slot landed, priority fee, and the fee distribution
   of the whole block for context. It then answers, per validator:
   is block order explained by priority fee, by arrival order, by
   neither (noise), or partially?

## Safety / budget

* **Dry-run by default.** `docker compose up` only simulates.
* **Real sending** requires the `live` profile AND a hard
  `SPEND_CAP_LAMPORTS` ceiling (default 0.05 SOL total). The cap is
  enforced in code, before and mid-flight.
* Keys are loaded from a mounted volume only; never in the image or repo.
* Total budget: ~0.05 SOL across all six validators, all sweeps.

## One command

```bash
cp keys/funder.json.example keys/funder.json   # your own keypair
docker compose up                                # dry-run sweep
docker compose run --profile analyze analyze    # collect + analyze
docker compose run --profile live live <VALIDATOR_PUBKEY>   # live, capped
```

## Reproducibility

`raw_data/` keeps every transaction signature and slot number, so any
judge can verify each claim independently via `getBlock`. The pipeline
itself is fully deterministic given a funded key and an RPC endpoint.

## Targets (measured after the Alpenglow upgrade, 2026-10-21; all
measurements post-upgrade only, never mixed)

| Validator | Client version (gossip) |
|---|---|
| Fd7btgy... | agave 4.3.2 |
| HEL1USM... | agave 4.3.2 |
| JUPiTER... | 26.10.4 (identified in report) |
| EvnRmnM... | 26.10.4 |
| mds4GEu... | agave 4.4.0-beta.1 |
| AHZxzLe... | 0.1.1 (identified in report) |

Version strings are captured at measurement time (gossip `getClusterNodes`).

## What this README deliberately does NOT claim

We do not assume any ordering rule in advance. "No rule / it's noise"
is an accepted outcome if the data supports it. See REPORT.md for
dates, per-window raw data, and a "what went wrong" section.

## Sources

See `research/scheduler_rules.md` for the documented Agave banking-stage
behavior (with code links) that motivates the design.
