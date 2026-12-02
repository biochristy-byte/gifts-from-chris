"""ears CLI.

  python listen.py listen <file>                 everything at once: analyze + emotion read + nearest tracks (if any)
  python listen.py analyze <file> [--no-stems] [--force]   full packet for one track
  python listen.py emotion <id|file>             evidence-based emotion read (knowledge/cue_rules.json + crowd model)
  python listen.py step <a> <b>                  is moving from track a to b a gentle step (ISO)
  python listen.py batch corpus.json [--no-stems]          analyze every track in a corpus file
  python listen.py similar <id|file> [-k 8]      nearest tracks in YOUR library by CLAP embedding
  python listen.py calibrate                     library-relative tag z-scores (needs 12+ analyzed tracks)
  python listen.py stems-backfill                run demucs on every library track missing stems
  python listen.py extra-backfill                compute the second-wave features on older library tracks

Results are cached under library/ (override with the EARS_LIB environment variable).
A corpus file is {"tracks": [{"path": "song.mp3", "game": "optional label"}]}.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
sys.stdout.reconfigure(encoding="utf-8")

if any(a in ("-h", "--help") for a in sys.argv[1:]):
    # answer before the heavy imports (numpy, librosa, torch) so --help works on a half-installed machine
    pass
else:
    from ears import core  # noqa: E402


def cmd_batch(a):
    corpus = json.loads(Path(a.corpus).read_text(encoding="utf-8"))
    ok, fail = 0, []
    t0 = time.time()
    for i, item in enumerate(corpus["tracks"]):
        try:
            core.analyze(item["path"], stems=not a.no_stems, label=item.get("game"),
                         meta={k: v for k, v in item.items() if k != "path"})
            ok += 1
            print(f"[{i+1}/{len(corpus['tracks'])}] ok   {Path(item['path']).name}  ({time.time()-t0:.0f}s)", flush=True)
        except Exception as e:
            fail.append((item["path"], repr(e)))
            print(f"[{i+1}/{len(corpus['tracks'])}] FAIL {item['path']}: {e!r}", flush=True)
    print(f"batch done: {ok} ok, {len(fail)} failed, of {len(corpus['tracks'])}")
    if ok < len(corpus["tracks"]):
        sys.exit(1)


def cmd_stems_backfill(a):
    idx = core.load_index()
    todo = []
    for tid, row in idx.items():
        f = json.loads((core.TRACKS / tid / "features.json").read_text(encoding="utf-8"))
        if f.get("stems", {}).get("status") != "ok":
            todo.append((tid, row["source"]))
    print(f"{len(todo)} tracks need stems", flush=True)
    for i, (tid, src) in enumerate(todo):
        f = json.loads((core.TRACKS / tid / "features.json").read_text(encoding="utf-8"))
        f["stems"] = core.run_stems(Path(src), core.TRACKS / tid)
        f["summary"] = core.summarize(f)
        (core.TRACKS / tid / "features.json").write_text(json.dumps(f, indent=1), encoding="utf-8")
        core.update_index(f)
        from ears.packet import render   # redraw so the packet gains its stem lanes
        try:
            render(f, core.decode(Path(src), core.SR, mono=True), core.SR, core.TRACKS / tid / "packet.png")
        except Exception as e:
            print(f"   packet redraw failed: {e!r}", flush=True)
        print(f"[{i+1}/{len(todo)}] {f['stems']['status']} {tid}", flush=True)


def resolve(x: str) -> str:
    # A bare track id names a folder under TRACKS. An absolute audio path would
    # also pass .exists() (TRACKS / "<absolute path>" collapses to the path itself).
    if not Path(x).is_absolute() and (core.TRACKS / x).is_dir():
        return x
    tid = core.slug(Path(x))
    if not (core.TRACKS / tid).exists():
        core.analyze(x, stems=True)
    return tid


def main():
    ap = argparse.ArgumentParser(description="ears: let Claude hear a music track (see the module docstring)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("analyze"); p.add_argument("file"); p.add_argument("--no-stems", action="store_true"); p.add_argument("--force", action="store_true")
    p = sp.add_parser("batch"); p.add_argument("corpus"); p.add_argument("--no-stems", action="store_true")
    sp.add_parser("stems-backfill")
    sp.add_parser("calibrate")
    sp.add_parser("extra-backfill")
    p = sp.add_parser("similar"); p.add_argument("x"); p.add_argument("-k", type=int, default=8)
    p = sp.add_parser("emotion"); p.add_argument("x")
    p = sp.add_parser("listen"); p.add_argument("x")
    p = sp.add_parser("step"); p.add_argument("a"); p.add_argument("b")
    a = ap.parse_args()

    if a.cmd == "analyze":
        f = core.analyze(a.file, stems=not a.no_stems, force=a.force)
        print(f["summary"]); print("packet:", f.get("packet_png"))
    elif a.cmd == "batch":
        cmd_batch(a)
    elif a.cmd == "stems-backfill":
        cmd_stems_backfill(a)
    elif a.cmd == "calibrate":
        print(json.dumps(core.calibrate()))
        from ears import emotion
        print(json.dumps(emotion.calibrate_extra()))
    elif a.cmd == "extra-backfill":
        from ears.extra import compute
        idx = core.load_index()
        for i, (tid, row) in enumerate(idx.items()):
            fj = core.TRACKS / tid / "features.json"
            f = json.loads(fj.read_text(encoding="utf-8"))
            if f.get("extra") and not f.get("extra_error"):
                continue
            f["extra"] = compute(f, core.decode(Path(row["source"]), core.SR, mono=True), core.SR)
            f.pop("extra_error", None)
            fj.write_text(json.dumps(f, indent=1), encoding="utf-8")
            print(f"[{i+1}/{len(idx)}] {tid} {len(f['extra'])} features", flush=True)
    elif a.cmd == "similar":
        for r in core.similar(resolve(a.x), a.k):
            print(f"{r['cosine']:.3f}  {r['name']}  [{r['label']}]")
    elif a.cmd == "emotion":
        from ears import emotion
        print(json.dumps(emotion.read(resolve(a.x)), indent=1))
    elif a.cmd == "step":
        from ears import emotion
        print(json.dumps(emotion.transition(resolve(a.a), resolve(a.b)), indent=1))
    elif a.cmd == "listen":
        from ears import emotion
        tid = resolve(a.x)
        f = json.loads((core.TRACKS / tid / "features.json").read_text(encoding="utf-8"))
        print(f["summary"])
        print("packet:", core.TRACKS / tid / "packet.png")
        print("emotion:", json.dumps(emotion.read(tid), indent=1))
        # Optional: only meaningful once you have analyzed other tracks of your own.
        try:
            near = core.similar(tid, 5)
        except SystemExit:
            near = []
        if near:
            print("nearest in your library:")
            for r in near:
                print(f"  {r['cosine']:.3f}  {r['name']}  [{r['label']}]")
        else:
            print("nearest in your library: none yet (analyze more tracks to build one)")


if __name__ == "__main__":
    main()
