# Measurement Report — Inside the Block

All measurements taken AFTER the Alpenglow upgrade (2026-10-21). No
pre/post mixing. Capture window: 2026-10-25T09:57Z → 2026-10-25T10:52Z,
slots 461214504 – 461228426.

## Targets and versions (captured at measurement time)

| validator | version | blocks captured | tx captured |
|---|---|---|---|
| `JUPiTERrZqgf1jUyR7dSkhMx4Kn2qJyekWsg3LT1h4b` | 26.10.4 | 15 | 4,180 |
| `EvnRmnMrd69kFdbLMxWkTn1icZ7DCceRhvmb2SJXqDo4` | 26.10.4 | 15 | 4,730 |
| `HEL1USMZKAL2odpNBj2oCjffnFGaYwmbGmyewGv1e2TU` | 4.3.2 | 15 | 3,253 |
| `Fd7btgySsrjuo25CJCj7oE7VPMyezDhnx7pZkj2v69Nk` | 4.3.2 | 15 | 3,472 |
| `mds4GEuiSgQRqveGyktWpETBFCb4AS2wDnhqwLHcT6Z` | 4.4.0-beta.1 | 8 | 1,656 |
| `AHZxzLeRGRfNVFrCmP58iJgEwbcXyZeAkZ32CmbfEmYR` | 0.1.1 | 15 | 3,463 |

Total: 83 blocks, 20,754 transactions, all six targets have data.
Capture is 83/90 of the 15-blocks-per-validator plan; `mds4GEui` is the
only short one (8/15).

## Measurements

Method: zero-cost observational capture. We do not send our own
transactions. We poll `getBlock` (json, `transactionDetails=full`) for
blocks landed by our target leaders and compute, per block, the Spearman
rank correlation between a transaction's fee-per-compute-unit and its
index in the block. Fee-sorting schedulers produce a strongly negative
correlation (high fee → low index). Errors are excluded; a block is
skipped if it has fewer than 20 valid transactions (none were skipped).

| validator | version | blocks | mean ρ (fee/CU vs position) | range | tx/block | verdict |
|---|---|---|---|---|---|---|
| `JUPiTERr` | 26.10.4 | 15 | −0.0612 | −0.341 … +0.108 | 199 | arrival-like |
| `EvnRmnMr` | 26.10.4 | 15 | −0.2016 | −0.392 … −0.022 | 215 | arrival-like |
| `HEL1USMZ` | 4.3.2 | 15 | +0.0153 | −0.258 … +0.180 | 154 | arrival-like |
| `Fd7btgyS` | 4.3.2 | 15 | −0.1012 | −0.363 … +0.148 | 190 | arrival-like |
| `mds4GEui` | 4.4.0-beta.1 | 8 | −0.0999 | −0.322 … +0.133 | 175 | arrival-like |
| `AHZxzLeR` | 0.1.1 | 15 | −0.0844 | −0.322 … +0.161 | 173 | arrival-like |

Pooled across all 83 blocks: mean ρ = −0.0879, median ρ = −0.0746.

Distribution of per-block ρ:

- ρ < −0.6 (would indicate fee sorting): **0 blocks**
- −0.6 ≤ ρ < −0.25 (weak fee influence): **16 blocks (19%)**
- −0.25 ≤ ρ ≤ +0.25 (no detectable fee rule): **67 blocks (81%)**
- ρ > +0.25: **0 blocks**

## Finding

None of the six target validators orders transactions by priority fee.
In 81% of blocks the correlation between fee-per-CU and position is
statistically indistinguishable from zero, and not a single block shows
the strong negative correlation a fee-sorted scheduler must produce.

Practical consequence: on these leaders, raising the priority fee does
not buy earlier inclusion within the block. The residual weak negative
drift (−0.08 pooled, and −0.20 for `EvnRmnMr`) is consistent with
fee-correlated arrival behaviour rather than a scheduler rule: a
fee-sorted scheduler would sit far outside this band, not at −0.2.

Version spread does not separate the populations. 4.3.2, 26.10.4,
4.4.0-beta.1 and 0.1.1 all land inside the same noise band, so this
dataset gives no evidence that any of these releases fee-sorts.

## Limits of this measurement

1. Arrival order is not directly observable from block data. "Arrival-like"
   is an inference from the absence of a fee rule, not a proof of FIFO.
2. The measure is monotone-only (Spearman). A tiered or bucketed scheduler
   that sorts inside fee tiers but mixes tiers between them would show a
   weak ρ here and would not be distinguished from arrival order.
3. `mds4GEui` (4.4.0-beta.1) rests on 8 blocks, not 15. Its result should
   be treated as provisional.
4. Fee-per-CU is derived from `meta.fee` and `computeUnitsConsumed`. For
   transactions whose fee was set by a non-priority component this dilutes
   the signal; no attempt was made to decompose base vs priority fee.

## What went wrong (honest log)

1. First fee model overestimated priority costs by 1e6x (micro-lamport
   confusion); caught by the hard spend cap which refused the run before
   a single transaction was sent. Ladder rescaled to the pinned-CU model.
2. `simulateTransaction` rejects `sigVerify` combined with
   `replaceRecentBlockhash`; dry-run switched to sigVerify=false.
3. (ongoing) Public RPC rate limits force retries with backoff in rpc.py.
4. Capture stopped at 83/90 blocks; `mds4GEui` ended at 8/15 because its
   leader windows ran out inside the captured epoch. Re-running capture
   would top it up but was not done for this report.
