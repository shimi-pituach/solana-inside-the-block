"""Minimal Solana JSON-RPC client with retry + polite rate limiting."""
import json, time, urllib.request, urllib.error, os

RPC_URL = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
_MAX_RETRIES = int(os.environ.get("RPC_RETRIES", "5"))


def rpc(method, params=None, timeout=45):
    payload = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": method,
        "params": params if params is not None else [],
    }).encode()
    last_err = None
    for attempt in range(_MAX_RETRIES):
        req = urllib.request.Request(
            RPC_URL, data=payload,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.load(r)
            if "error" in d:
                # 429-ish service errors: back off and retry
                if attempt < _MAX_RETRIES - 1:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise RuntimeError(f"RPC error: {d['error']}")
            return d["result"]
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"RPC failed after {_MAX_RETRIES} attempts: {method}: {last_err}")
