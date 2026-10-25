# Measurement Report — Inside the Block

All measurements taken AFTER the Alpenglow upgrade (2026-10-21). No
pre/post mixing.

## Targets and versions (captured at measurement time)

See README table; full version snapshot in raw_data/versions_<ts>.json.

## Measurements

(date, validator, window slots, probe count, spend)

(To be filled from live sweeps.)

## What went wrong (honest log)

1. First fee model overestimated priority costs by 1e6x (micro-lamport
   confusion); caught by the hard spend cap which refused the run before
   a single transaction was sent. Ladder rescaled to the pinned-CU model.
2. `simulateTransaction` rejects `sigVerify` combined with
   `replaceRecentBlockhash`; dry-run switched to sigVerify=false.
3. (ongoing) Public RPC rate limits force retries with backoff in rpc.py.
