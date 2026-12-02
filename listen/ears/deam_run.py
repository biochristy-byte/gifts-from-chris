"""Analyze every DEAM clip into reference/deam/lib (no stems, no packet). Resumable: done clips are skipped.

Usage: python deam_run.py [workers]
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUDIO = ROOT / "reference" / "deam" / "MEMD_audio"
LIB = ROOT / "reference" / "deam" / "lib"
os.environ["EARS_LIB"] = str(LIB)


def done_ids() -> set:
    out = set()
    if (LIB / "tracks").exists():
        for d in (LIB / "tracks").iterdir():
            fj = d / "features.json"
            if fj.exists():
                try:
                    out.add(json.loads(fj.read_text(encoding="utf-8"))["meta"]["deam_id"])
                except Exception:
                    pass
    return out


def work(p: str):
    import warnings
    warnings.filterwarnings("ignore")
    import torch
    torch.set_num_threads(2)
    from ears import core
    core.update_index = lambda f: None      # shared index.json races across workers; membership comes from tracks/
    sid = int(Path(p).stem)
    t = time.time()
    try:
        core.analyze(p, stems=False, packet=False, label="deam", meta={"deam_id": sid})
        return sid, round(time.time() - t, 1), None
    except Exception as e:
        return sid, round(time.time() - t, 1), repr(e)


if __name__ == "__main__":
    import multiprocessing as mp
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    rev = "--reverse" in sys.argv          # a second runner can work from the far end; overlap only near the meeting point
    have = done_ids()
    todo = sorted((str(p) for p in AUDIO.glob("*.mp3") if int(p.stem) not in have), key=lambda s: int(Path(s).stem), reverse=rev)
    print(f"{len(have)} done, {len(todo)} to go, {n} workers", flush=True)
    t0, k, errs = time.time(), 0, 0
    # the shared index.json is rewritten per track; one writer at a time is not guaranteed across
    # processes, so the analysis below rebuilds membership from tracks/*/features.json, not the index
    with mp.get_context("spawn").Pool(n, maxtasksperchild=200) as pool:
        for sid, dt, err in pool.imap_unordered(work, todo):
            k += 1
            if err:
                errs += 1
                print(f"ERR {sid}: {err}", flush=True)
            if k % 25 == 0 or k == len(todo):
                rate = (time.time() - t0) / k
                print(f"{k}/{len(todo)}  {rate:.1f}s/clip  eta {rate * (len(todo) - k) / 60:.0f} min  errors {errs}", flush=True)
    print(f"finished: {len(done_ids())} analyzed, {errs} errors", flush=True)
