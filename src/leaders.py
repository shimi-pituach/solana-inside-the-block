"""Leader-window finder for the "Inside the Block" experiment.

Given target validator pubkeys, compute their upcoming leader windows
in the current epoch (absolute slots), so probes can be fired just
before/during each window.
"""
import time
from collections import defaultdict
from rpc import rpc


def epoch_info():
    ei = rpc("getEpochInfo")
    return {
        "epoch": ei["epoch"],
        "absolute_slot": ei["absoluteSlot"],
        "epoch_start": ei["absoluteSlot"] - ei["slotIndex"],
        "slots_in_epoch": ei["slotsInEpoch"],
    }


def leader_slots_by_validator(target_pubkeys):
    """Returns {pubkey: [absolute_slots...] sorted, only future slots}."""
    ei = epoch_info()
    ls = rpc("getLeaderSchedule") or {}
    start = ei["epoch_start"]
    now = ei["absolute_slot"]
    out = {}
    for pk in target_pubkeys:
        idxs = ls.get(pk)
        out[pk] = sorted(start + i for i in idxs if start + i > now) if idxs else []
    return out, ei


def next_window(pubkey, min_lead_slots=8, scan_limit=200):
    """Next contiguous leader window (list of consecutive slots) for pubkey,
    leaving at least min_lead_slots of preparation time before it starts."""
    slots, ei = leader_slots_by_validator([pubkey])
    fut = slots.get(pubkey, [])
    ei2 = epoch_info()
    now = ei2["absolute_slot"]
    # group consecutive slots into windows
    windows = []
    for s in fut[:scan_limit]:
        if windows and s == windows[-1][-1] + 1:
            windows[-1].append(s)
        else:
            windows.append([s])
    for w in windows:
        if w[0] > now + min_lead_slots:
            return {"start": w[0], "end": w[-1], "len": len(w), "now": now}
    return None


if __name__ == "__main__":
    import json, sys
    targets = sys.argv[1:] or ["Fd7btgySsrjuo25CJCj7oE7VPMyezDhnx7pZkj2v69Nk"]
    slots, ei = leader_slots_by_validator(targets)
    for pk, ss in slots.items():
        w = next_window(pk)
        print(pk, "next window:", json.dumps(w) if w else "none in range", "future slots:", len(ss))
