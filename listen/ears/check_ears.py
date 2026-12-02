"""Proof suite for ears. Every check can fail, and each reports what it examined.

  python check_ears.py          run everything (synthetic tracks go to a temp library)
  python check_ears.py --deam   also re-measure the DEAM crowd model on held-out folds
                                (needs reference/deam prepared by deam_fetch.py + deam_run.py)
  python check_ears.py --help   print this text and exit

Synthetic tracks with KNOWN answers: key, tempo, and an emotion ordering the literature predicts
(fast/loud/bright/major should out-arouse and out-valence slow/quiet/dark/minor). A sabotage
control proves the checks bite: flipping the mode rule must flip the valence order.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
sys.stdout.reconfigure(encoding="utf-8")
if any(a in ("-h", "--help") for a in sys.argv[1:]):
    print(__doc__)
    sys.exit(0)

TMP = Path(tempfile.mkdtemp(prefix="ears-check-"))
HERE = Path(__file__).resolve().parent
os.environ["EARS_LIB"] = str(TMP / "lib")

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from ears import core, emotion  # noqa: E402

SR = 44100
results = []


def check(name, ok, detail):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)


def note_freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def tone(freq, dur, bright, amp):
    t = np.arange(int(dur * SR)) / SR
    harmonics = 8 if bright else 2
    y = sum((1 / k ** (1.0 if bright else 2.5)) * np.sin(2 * np.pi * freq * k * t) for k in range(1, harmonics + 1))
    env = np.minimum(1, t / 0.02) * np.exp(-t * (1.5 if bright else 0.6))
    return amp * y * env


def synth(path, root_midi, minor, bpm, bright, amp, bars=16):
    """I-IV-V-I (or i-iv-v-i) block chords, one per bar, with a kick on every beat."""
    beat = 60.0 / bpm
    bar = 4 * beat
    third = 3 if minor else 4
    prog = [0, 5, 7, 0]
    out = np.zeros(int(bars * bar * SR) + SR)
    for b in range(bars):
        r = root_midi + prog[b % 4]
        q = third if prog[b % 4] != 7 else 4          # harmonic minor: major V
        for iv in (0, q, 7, 12):
            for beat_i in range(4):
                s = int((b * bar + beat_i * beat) * SR)
                seg = tone(note_freq(r + iv), beat * 0.95, bright, amp / 4)
                out[s:s + len(seg)] += seg[: len(out) - s]
        for beat_i in range(4):                       # kick
            s = int((b * bar + beat_i * beat) * SR)
            t = np.arange(int(0.12 * SR)) / SR
            k = amp * 0.6 * np.sin(2 * np.pi * (110 * np.exp(-t * 30) + 45) * t) * np.exp(-t * 25)
            out[s:s + len(k)] += k[: len(out) - s]
    out /= max(1e-9, np.max(np.abs(out))) / amp
    sf.write(path, np.stack([out, out], axis=1), SR)


deam_mode = False


def main():
    global deam_mode
    deam_mode = "--deam" in sys.argv

    # 1 CLAP sanity: the collapse that broke larger_clap_music must stay caught
    import torch
    m, p, te, spans = core.clap()
    with torch.no_grad():
        T = m.get_text_features(**p.tokenizer(["piano music", "heavy metal music"], return_tensors="pt", padding=True).to(core.device()))
        T = torch.nn.functional.normalize(T, dim=-1).cpu()
    cos = float(T[0] @ T[1])
    check("clap text tower not collapsed", cos < 0.6, f"piano vs metal cosine {cos:.3f} (collapse reads 0.999), model {core.CLAP_MODEL}")

    # 2 synthetic tracks with known answers
    d = TMP / "synth"
    d.mkdir(parents=True)
    happy, sad = d / "happy_A_major_140.wav", d / "sad_A_minor_66.wav"
    synth(happy, 57, False, 140, True, 0.9)
    synth(sad, 57, True, 66, False, 0.25)
    fh = core.analyze(happy, stems=False)
    fs = core.analyze(sad, stems=False)
    check("key: A major synth", fh["key"]["key"] == "A major", f"got {fh['key']['key']} ({fh['key']['confidence']})")
    check("key: A minor synth", fs["key"]["key"] == "A minor", f"got {fs['key']['key']} ({fs['key']['confidence']})")
    th = fh["tempo_bpm"]
    check("tempo: 140 BPM synth", abs(th - 140) <= 4 or abs(th * 2 - 140) <= 4 or abs(th / 2 - 140) <= 4,
          f"got {th} (octave errors accepted and noted)")
    check("tempo: 66 BPM synth", min(abs(fs["tempo_bpm"] - 66), abs(fs["tempo_bpm"] / 2 - 66), abs(fs["tempo_bpm"] * 2 - 66)) <= 4,
          f"got {fs['tempo_bpm']}")
    check("loudness: quiet synth quieter", fs["loudness"]["integrated_lufs"] < fh["loudness"]["integrated_lufs"] - 6,
          f"{fs['loudness']['integrated_lufs']} vs {fh['loudness']['integrated_lufs']} LUFS")
    check("packet rendered", Path(core.TRACKS / fh["id"] / "packet.png").exists() and "packet_error" not in fh,
          fh.get("packet_error", "packet.png present"))

    # 3 emotion ordering the literature predicts
    eh, es = emotion.read(fh["id"]), emotion.read(fs["id"])
    # synthetic tones are far outside the crowd model's training music, so these test the research rules
    ah, as_ = eh["perceived"]["research"]["arousal"], es["perceived"]["research"]["arousal"]
    vh, vs = eh["perceived"]["research"]["valence"], es["perceived"]["research"]["valence"]
    check("emotion: arousal order", ah - as_ >= 0.3, f"happy {ah} vs sad {as_} (need gap >= 0.3)")
    check("emotion: valence order", vh > vs, f"happy {vh} vs sad {vs}; words {eh['perceived']['words']} / {es['perceived']['words']}")
    n_rules = eh["dimensions"]["arousal"]["rules_applied"] + eh["dimensions"]["valence"]["rules_applied"]
    check("emotion: rules actually applied", n_rules >= 10, f"{n_rules} arousal+valence rules applied")

    # 4 sabotage: flip the mode rule, valence order must flip with it
    rules = json.loads((emotion.KNOW / "cue_rules.json").read_text(encoding="utf-8"))
    sab = json.loads(json.dumps(rules))
    for r in sab["rules"]:
        if r["dimension"] == "valence" and r["feature"] != "mode":
            r["weight"] = 0.0
        if r["feature"] == "mode" and r["dimension"] == "valence":
            r["levels"] = {"major": -1.0, "minor": 1.0}
    vals_h, vals_s = emotion.feature_values(fh), emotion.feature_values(fs)
    sab["_no_extra"] = True                     # binary-mode path
    sv_h = emotion.dimension_scores(vals_h, sab)["valence"]["score"]
    sv_s = emotion.dimension_scores(vals_s, sab)["valence"]["score"]
    ok_v_h = emotion.dimension_scores(vals_h, {**sab, "rules": [r for r in rules["rules"] if r["feature"] == "mode"]})["valence"]["score"]
    check("sabotage: flipped mode rule flips valence", sv_h < sv_s and ok_v_h > 0,
          f"flipped: happy {sv_h} vs sad {sv_s}; unflipped mode-only happy {ok_v_h}")
    # continuous path: mode_strength alone must order the synths, and flipping it must reverse them
    ext = json.loads((emotion.KNOW / "cue_rules_extra.json").read_text(encoding="utf-8"))
    ms = [r for r in ext["rules"] if r["feature"] == "mode_strength"]
    flip = [dict(r, direction="-") for r in ms]
    g = lambda rl, v: emotion.dimension_scores(v, {"dimensions": rules["dimensions"], "rules": rl, "_no_extra": True})["valence"]["score"]
    check("sabotage: mode_strength orders and flips", bool(ms) and g(ms, vals_h) > g(ms, vals_s) and g(flip, vals_h) < g(flip, vals_s),
          f"{len(ms)} rule; normal {g(ms, vals_h)} vs {g(ms, vals_s)}; flipped {g(flip, vals_h)} vs {g(flip, vals_s)}" if ms else "no mode_strength rule")

    # 4b condition parser: the {"eq": "minor"} bug once fired a minor-only rule on a major track
    c = emotion.cond_ok
    cases = [({"eq": "minor"}, "major", False), ({"eq": "minor"}, "minor", True), ({"min": 95}, 89, False),
             ({"min": 95}, 100, True), (">=115", 120, True), ("<=-20", -14, False), ("medium|high", "low", False),
             ("medium|high", "high", True)]
    bad = [(s, x) for s, x, want in cases if bool(c(s, x)) != want]
    check("condition parser", not bad, f"{len(cases)} cases, wrong: {bad}")

    # 5 crowd model (DEAM), opt-in because it needs the DEAM clips analyzed first
    if deam_mode:
        from sklearn.linear_model import Ridge
        from ears import crowd
        dl = HERE / "reference" / "deam" / "lib" / "tracks"
        cr = {}
        with open(HERE / "reference" / "deam" / "raw" / "static_1_2000.csv", encoding="utf-8") as fh:
            next(fh)
            for line in fh:
                c = line.split(",")
                cr[int(c[0])] = (float(c[3]), float(c[1]))
        F, E, Y = [], [], []
        for d in (dl.iterdir() if dl.exists() else []):
            fj = d / "features.json"
            if fj.exists() and (d / "clap.npy").exists():
                f = json.loads(fj.read_text(encoding="utf-8"))
                if f["meta"]["deam_id"] in cr:
                    F.append(f); E.append(np.load(d / "clap.npy").mean(axis=0)); Y.append(cr[f["meta"]["deam_id"]])
        check("crowd: DEAM reference analyzed", len(F) >= 1500, f"{len(F)} rated DEAM clips with features (minimum 1500)")
        if len(F) >= 100:
            Y = np.array(Y); rng = np.random.default_rng(7); perm = rng.permutation(len(F)); folds = np.array_split(perm, 5)
            def cv(y):
                pred = np.zeros(len(y))
                for te in folds:
                    tr = np.setdiff1d(perm, te)
                    Xtr, mu, sd, med = crowd.design([F[j] for j in tr], [E[j] for j in tr])
                    Xte, *_ = crowd.design([F[j] for j in te], [E[j] for j in te], mu, sd, med)
                    pred[te] = Ridge(alpha=1.0).fit(Xtr, y[tr]).predict(Xte)
                return float(np.corrcoef(pred, y)[0, 1])
            ra, rv = cv(Y[:, 0]), cv(Y[:, 1])
            rs = max(cv(rng.permutation(Y[:, 0])) for _ in range(2))
            check("crowd: held-out accuracy above floor", ra >= 0.5 and rv >= 0.3,
                  f"5-fold r arousal {ra:.2f} (floor 0.50), valence {rv:.2f} (floor 0.30)")
            check("crowd: shuffled ratings learn nothing", rs < 0.15, f"best of 2 shuffles r {rs:.2f} (must be < 0.15)")
        if F and crowd.MODEL.exists():
            p = crowd.predict(F[0], emb=E[0])
            check("crowd: shipped model predicts a clip", bool(p) and all(-1 <= p[k] <= 1 for k in ("arousal", "valence")), f"{F[0]['name']}: {p}")
        else:
            print("SKIP  crowd: shipped model predicts a clip (no knowledge/crowd_model.json yet; run deam_train.py)")

    shutil.rmtree(TMP, ignore_errors=True)
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) and len(results) >= (16 if deam_mode else 13) else 1)


if __name__ == "__main__":
    main()
