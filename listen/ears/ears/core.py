"""ears core: turn an audio file into things Claude can perceive.

Layers
  1  see      packet.png: loudness + sections, mel spectrogram, chroma + chords, stem lanes, CLAP mood lane
  2  measure  tempo, beat regularity, key, chord timeline, sections, loudness, brightness, busyness
  3  stems    demucs htdemucs: per-stem loudness, share and presence over time
  5  compare  CLAP embeddings (laion/larger_clap_music): zero-shot tags and similarity
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LIB = Path(os.environ.get("EARS_LIB", ROOT / "library"))   # tests point this at a temp folder
TRACKS = LIB / "tracks"
INDEX = LIB / "index.json"

SR = 22050          # analysis rate
CLAP_SR = 48000     # CLAP wants 48 kHz
CLAP_WIN = 10.0     # seconds per CLAP window
# larger_clap_music is BROKEN in the HF port on this machine: text embeddings collapse (piano vs metal
# cosine 0.999) on transformers 4.57 and 5.22. larger_clap_general passes the same sanity test (0.20).
CLAP_MODEL = "laion/larger_clap_general"

SECTION_SAME = 0.93  # section-mean correlation above which two sections share a letter
PITCHES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
# Krumhansl-Kessler key profiles
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

# Zero-shot vocabulary, grouped so scores compete only inside a group.
TAGS = {
    "mood": ["cozy", "hopeful", "playful", "dreamy", "melancholy", "tense", "epic",
             "triumphant", "mysterious", "silly", "peaceful", "dark"],
    "energy": ["very calm", "calm and steady", "upbeat and driving", "intense and loud"],
    "texture": ["sparse and minimal", "full and layered", "busy and cluttered"],
    "instruments": ["piano", "acoustic guitar", "electric guitar", "synthesizer", "strings",
                    "drums", "bass", "vocals", "flute", "bells and chimes", "brass", "ukulele",
                    "electric piano", "pads"],
    "genre": ["lo-fi hip hop", "chiptune", "orchestral", "pop", "ambient", "rock", "jazz",
              "electronic dance", "folk", "cinematic", "country", "r&b"],
}
PROMPT = "{} music"


def slug(path: Path) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-")[:40] or "track"
    h = hashlib.sha1(str(path.resolve()).lower().encode()).hexdigest()[:6]
    return f"{base}-{h}"


def file_sha(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode(path: Path, sr: int, mono: bool) -> np.ndarray:
    """Decode anything ffmpeg reads to float32. Returns (n,) mono or (2, n) stereo."""
    ch = 1 if mono else 2
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
           "-ac", str(ch), "-ar", str(sr), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype=np.float32).copy()
    if y.size == 0:
        raise RuntimeError(f"decoded zero samples from {path}")
    return y if mono else y.reshape(-1, 2).T


# ---------------------------------------------------------------- loudness
def loudness(stereo: np.ndarray, sr: int) -> dict:
    import pyloudnorm as pyln
    meter = pyln.Meter(sr)
    x = stereo.T
    integ = float(meter.integrated_loudness(x))
    win, hop = int(3 * sr), int(1 * sr)
    curve, times = [], []
    for s in range(0, max(1, x.shape[0] - win + 1), hop):
        seg = x[s:s + win]
        v = meter.integrated_loudness(seg) if seg.shape[0] >= int(0.4 * sr) else -70.0
        curve.append(float(max(v, -70.0)))
        times.append(round((s + win / 2) / sr, 2))
    c = np.array(curve) if curve else np.array([integ])
    gated = c[c > -60]
    lra = float(np.percentile(gated, 95) - np.percentile(gated, 10)) if gated.size > 3 else 0.0
    peak = float(20 * np.log10(np.max(np.abs(stereo)) + 1e-12))
    return {"integrated_lufs": round(integ, 1), "sample_peak_dbfs": round(peak, 1),
            "loudness_range_lu": round(lra, 1), "short_term": {"t": times, "lufs": [round(v, 1) for v in curve]}}


# ---------------------------------------------------------------- key / chords
def estimate_key(chroma: np.ndarray) -> dict:
    prof = chroma.mean(axis=1)
    prof = prof / (prof.sum() + 1e-9)
    scores = []
    for i in range(12):
        scores.append((float(np.corrcoef(prof, np.roll(KK_MAJOR, i))[0, 1]), f"{PITCHES[i]} major"))
        scores.append((float(np.corrcoef(prof, np.roll(KK_MINOR, i))[0, 1]), f"{PITCHES[i]} minor"))
    scores.sort(reverse=True)
    best, second = scores[0], scores[1]
    return {"key": best[1], "correlation": round(best[0], 3), "runner_up": second[1],
            "margin": round(best[0] - second[0], 3),
            "confidence": "high" if best[0] - second[0] > 0.08 else "medium" if best[0] - second[0] > 0.03 else "low"}


def chord_templates():
    names, temps = [], []
    for i in range(12):
        for q, iv in (("", (0, 4, 7)), ("m", (0, 3, 7))):
            t = np.zeros(12)
            t[[(i + k) % 12 for k in iv]] = 1
            names.append(PITCHES[i] + q)
            temps.append(t / np.linalg.norm(t))
    names.append("N")
    temps.append(np.ones(12) / np.sqrt(12))
    return names, np.array(temps)


def chord_timeline(chroma_sync: np.ndarray, beat_times: np.ndarray, total: float) -> list:
    names, T = chord_templates()
    C = chroma_sync / (np.linalg.norm(chroma_sync, axis=0, keepdims=True) + 1e-9)
    S = T @ C                       # (25, nbeats)
    S[-1] *= 0.80                   # "no chord" only wins on flat chroma
    # Viterbi smoothing: staying is cheap, switching costs
    n, m = S.shape
    stay, switch = 0.0, 0.18
    dp = S[:, 0].copy()
    back = np.zeros((n, m), dtype=int)
    for j in range(1, m):
        best_prev = int(np.argmax(dp))
        cand_switch = dp[best_prev] - switch
        new = np.empty(n)
        for i in range(n):
            if dp[i] - stay >= cand_switch:
                new[i], back[i, j] = dp[i] - stay, i
            else:
                new[i], back[i, j] = cand_switch, best_prev
        dp = new + S[:, j]
    path = [int(np.argmax(dp))]
    for j in range(m - 1, 0, -1):
        path.append(back[path[-1], j])
    path = path[::-1]
    bt = list(beat_times) + [total]
    segs = []
    for j, ci in enumerate(path):
        start, end = float(bt[j]), float(bt[j + 1]) if j + 1 < len(bt) else total
        if segs and segs[-1]["chord"] == names[ci]:
            segs[-1]["end"] = round(end, 2)
        else:
            segs.append({"chord": names[ci], "start": round(start, 2), "end": round(end, 2)})
    return segs


def progression_summary(segs: list, top: int = 4) -> list:
    """Most common 4-chord cycles, which is how a person would describe a song's changes."""
    seq = [s["chord"] for s in segs if s["chord"] != "N" and s["end"] - s["start"] >= 0.4]
    counts: dict = {}
    for i in range(len(seq) - 3):
        k = " - ".join(seq[i:i + 4])
        counts[k] = counts.get(k, 0) + 1
    return [{"cycle": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:top] if v >= 2]


# ---------------------------------------------------------------- sections
def sections(y: np.ndarray, sr: int, beats: np.ndarray, total: float, lufs: dict) -> list:
    import librosa
    if len(beats) < 16:
        return [{"label": "A", "start": 0.0, "end": round(total, 2)}]
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    feat = np.vstack([librosa.util.normalize(librosa.util.sync(chroma, beats), axis=1),
                      librosa.util.normalize(librosa.util.sync(mfcc, beats), axis=1)])
    k = int(np.clip(round(total / 22), 3, 10))
    bounds = librosa.segment.agglomerative(feat, k)
    bt = librosa.frames_to_time(beats, sr=sr)
    # sync pads a column before the first beat, so feature column b starts at beat b-1
    edges = sorted(set([0.0] + [float(bt[b - 1]) for b in bounds if b > 0] + [total]))
    # merge slivers under 6 s
    merged = [edges[0]]
    for e in edges[1:]:
        if e - merged[-1] < 6.0 and e != total:
            continue
        merged.append(e)
    if merged[-1] != total:
        merged[-1] = total
    if len(merged) > 2 and total - merged[-2] < 6.0:   # the end edge is always kept, so fold a closing sliver back
        merged.pop(-2)
    # label by similarity of section mean features (A, B, C ... repeating letters = repeating material)
    segs, means = [], []
    for a, b in zip(merged[:-1], merged[1:]):
        fa = int(np.searchsorted(bt, a, side="right"))          # padded column j spans [beat j-1, beat j)
        fb = max(fa + 1, int(np.searchsorted(bt, b, side="right")))
        means.append(feat[:, fa:fb].mean(axis=1))
        segs.append([a, b])
    labels, protos = [], []
    for m in means:
        for li, p in enumerate(protos):
            if np.corrcoef(m, p)[0, 1] > SECTION_SAME:
                labels.append(chr(65 + li))
                break
        else:
            protos.append(m)
            labels.append(chr(65 + len(protos) - 1))
    t, L = np.array(lufs["short_term"]["t"]), np.array(lufs["short_term"]["lufs"])
    out = []
    for (a, b), lab in zip(segs, labels):
        sel = L[(t >= a) & (t <= b)]
        out.append({"label": lab, "start": round(a, 2), "end": round(b, 2),
                    "lufs": round(float(np.median(sel)), 1) if sel.size else None})
    return out


# ---------------------------------------------------------------- stems
def run_stems(path: Path, outdir: Path) -> dict:
    """Separate with demucs, then measure each stem. Skips separation if stems exist."""
    stems_dir = outdir / "stems"
    names = ["drums", "bass", "other", "vocals"]
    have = all((stems_dir / f"{n}.mp3").exists() for n in names)
    if not have:
        tmp = Path(tempfile.mkdtemp(prefix="ears-demucs-"))
        try:
            cmd = [sys.executable, "-m", "demucs", "-n", "htdemucs", "--mp3", "-o", str(tmp), str(path)]
            cmd += ["-d", device()]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                return {"status": "failed", "error": r.stderr[-600:]}
            found = list(tmp.glob("htdemucs/*/drums.mp3"))
            if not found:
                return {"status": "failed", "error": "demucs produced no drums.mp3"}
            stems_dir.mkdir(parents=True, exist_ok=True)
            for n in names:
                shutil.move(str(found[0].parent / f"{n}.mp3"), str(stems_dir / f"{n}.mp3"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    import pyloudnorm as pyln
    sr = 22050
    meter = pyln.Meter(sr)
    res, energies = {}, {}
    for n in names:
        y = decode(stems_dir / f"{n}.mp3", sr, mono=True)
        integ = meter.integrated_loudness(y)
        hop = sr
        rms = np.array([np.sqrt(np.mean(y[i:i + hop] ** 2)) for i in range(0, len(y) - hop + 1, hop)])
        db = 20 * np.log10(rms + 1e-9)
        energies[n] = float(np.sum(y.astype(np.float64) ** 2))
        res[n] = {"lufs": round(float(max(integ, -70)), 1),
                  "present_pct": round(float(np.mean(db > -45) * 100), 0),
                  "db_per_sec": [round(float(v), 1) for v in db]}
    tot = sum(energies.values()) + 1e-12
    for n in names:
        res[n]["energy_share_pct"] = round(100 * energies[n] / tot, 1)
        # entrances/exits: runs of presence at least 4 s long
        db = np.array(res[n]["db_per_sec"])
        on = db > -45
        events, i = [], 0
        while i < len(on):
            if on[i]:
                j = i
                while j < len(on) and on[j]:
                    j += 1
                if j - i >= 4:
                    events.append([i, j])
                i = j
            else:
                i += 1
        res[n]["present_spans_s"] = events[:12]
    return {"status": "ok", "stems": res}


# ---------------------------------------------------------------- CLAP
_clap = None


def device() -> str:
    """cuda when torch sees a GPU, else cpu. EARS_DEVICE=cpu|cuda overrides."""
    import torch
    want = os.environ.get("EARS_DEVICE", "").strip().lower()
    if want in ("cpu", "cuda"):
        return want if (want == "cpu" or torch.cuda.is_available()) else "cpu"
    return "cuda" if torch.cuda.is_available() else "cpu"


def clap():
    global _clap
    if _clap is None:
        import logging
        logging.getLogger("transformers").setLevel(logging.ERROR)
        from transformers import ClapModel, ClapProcessor
        import torch
        m = ClapModel.from_pretrained(CLAP_MODEL, attn_implementation="eager").eval().to(device())
        p = ClapProcessor.from_pretrained(CLAP_MODEL)
        texts, spans = [], {}
        for g, words in TAGS.items():
            spans[g] = (len(texts), len(texts) + len(words))
            texts += [PROMPT.format(w) for w in words]
        with torch.no_grad():
            ti = p.tokenizer(texts, return_tensors="pt", padding=True).to(device())
            te = m.get_text_features(**ti)
            te = getattr(te, "pooler_output", te)
            te = torch.nn.functional.normalize(te, dim=-1).cpu()
        _clap = (m, p, te, spans)
    return _clap


def clap_embed_windows(y48: np.ndarray) -> tuple:
    import torch
    m, p, _, _ = clap()
    n = int(CLAP_WIN * CLAP_SR)
    starts = list(range(0, max(1, len(y48) - n // 2), n))
    wins = [y48[s:s + n] for s in starts]
    wins = [w for w in wins if len(w) >= CLAP_SR * 3]
    if not wins:
        wins = [y48]
    embs = []
    with torch.no_grad():
        for i in range(0, len(wins), 8):
            batch = wins[i:i + 8]
            inp = p(audios=batch, sampling_rate=CLAP_SR, return_tensors="pt")
            e = m.get_audio_features(**inp.to(device()))
            e = getattr(e, "pooler_output", e)
            embs.append(torch.nn.functional.normalize(e, dim=-1).cpu().numpy())
    E = np.vstack(embs)
    times = [round(s / CLAP_SR, 1) for s in starts[:len(E)]]
    return E, times


def clap_tags(E: np.ndarray) -> dict:
    import torch
    _, _, te, spans = clap()
    mean = E.mean(axis=0)
    mean = mean / (np.linalg.norm(mean) + 1e-9)
    sims = te.numpy() @ mean
    out = {"raw": {}}
    for g, (a, b) in spans.items():
        s = sims[a:b]
        order = np.argsort(-s)
        # p = cosine ranking inside the group; relative z-scores across the library come from calibrate()
        out[g] = [{"tag": TAGS[g][i], "p": round(float(s[i]), 3)} for i in order[:5]]
        out["raw"][g] = {TAGS[g][i]: round(float(s[i]), 4) for i in range(len(s))}
    # mood per window, for the timeline
    a, b = spans["mood"]
    W = E @ te.numpy()[a:b].T
    out["mood_by_window"] = [TAGS["mood"][int(i)] for i in np.argmax(W, axis=1)]
    return out


# ---------------------------------------------------------------- main analysis
def analyze(path: str | Path, stems: bool = True, force: bool = False, label: str | None = None,
            meta: dict | None = None, packet: bool = True) -> dict:
    import librosa
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError(path)
    tid = slug(path)
    out = TRACKS / tid
    out.mkdir(parents=True, exist_ok=True)
    fj = out / "features.json"
    sha = file_sha(path)
    if fj.exists() and not force:
        prev = json.loads(fj.read_text(encoding="utf-8"))
        if prev.get("sha1") == sha and (not stems or prev.get("stems", {}).get("status") == "ok"):
            return prev

    y = decode(path, SR, mono=True)
    stereo = decode(path, 44100, mono=False)
    total = len(y) / SR

    lufs = loudness(stereo, 44100)
    tempo, beats = librosa.beat.beat_track(y=y, sr=SR, trim=False)
    tempo = float(np.atleast_1d(tempo)[0])
    bt = librosa.frames_to_time(beats, sr=SR)
    ibi = np.diff(bt)
    regularity = float(1 - np.std(ibi) / (np.mean(ibi) + 1e-9)) if ibi.size > 4 else 0.0

    y_h, y_p = librosa.effects.hpss(y)
    perc_ratio = float(np.sum(y_p ** 2) / (np.sum(y ** 2) + 1e-12))
    chroma = librosa.feature.chroma_cqt(y=y_h, sr=SR)
    key = estimate_key(chroma)
    # explicit boundaries (0 ... beats ... end) so sync columns and segment times always line up
    bounds = librosa.util.fix_frames(beats, x_min=0, x_max=chroma.shape[1])
    chords = chord_timeline(librosa.util.sync(chroma, bounds, aggregate=np.median, pad=False),
                            librosa.frames_to_time(bounds[:-1], sr=SR), total)
    onsets = librosa.onset.onset_detect(y=y, sr=SR, units="time")
    cent = librosa.feature.spectral_centroid(y=y, sr=SR)[0]
    secs = sections(y, SR, beats, total, lufs)

    y48 = decode(path, CLAP_SR, mono=True)
    E, etimes = clap_embed_windows(y48)
    tags = clap_tags(E)
    np.save(out / "clap.npy", E)

    feats = {
        "id": tid, "source": str(path), "name": path.stem, "sha1": sha,
        "label": label, "meta": meta or {},
        "duration_s": round(total, 2),
        "loudness": lufs,
        "tempo_bpm": round(tempo, 1), "beat_count": int(len(beats)),
        "beat_regularity": round(regularity, 3),
        "key": key,
        "chords": chords, "progressions": progression_summary(chords),
        "chord_changes_per_min": round(60 * len([c for c in chords if c["chord"] != "N"]) / max(total, 1), 1),
        "sections": secs,
        "brightness_hz": round(float(np.median(cent)), 0),
        "onsets_per_sec": round(len(onsets) / max(total, 1), 2),
        "percussive_share": round(perc_ratio, 3),
        "clap": {"windows_s": etimes, "tags": tags},
    }
    try:
        from .extra import compute as extra_compute
        feats["extra"] = extra_compute(feats, y, SR)
    except Exception as e:
        feats["extra_error"] = repr(e)
    if stems:
        feats["stems"] = run_stems(path, out)
    feats["summary"] = summarize(feats)
    fj.write_text(json.dumps(feats, indent=1), encoding="utf-8")
    if not packet:
        update_index(feats)
        return feats
    try:
        from .packet import render
        render(feats, y, SR, out / "packet.png")
        feats["packet_png"] = str(out / "packet.png")
        fj.write_text(json.dumps(feats, indent=1), encoding="utf-8")
    except Exception as e:  # the packet is a view; the measurements stand without it
        feats["packet_error"] = repr(e)
        fj.write_text(json.dumps(feats, indent=1), encoding="utf-8")
    update_index(feats)
    return feats


def summarize(f: dict) -> str:
    t = f["clap"]["tags"].get("relative") or f["clap"]["tags"]
    top = lambda g, n=2: ", ".join(x["tag"] for x in t[g][:n])
    form = " ".join(s["label"] for s in f["sections"])
    lines = [
        f"{f['name']}: {f['duration_s']:.0f}s, " + (f"{f['tempo_bpm']:.0f} BPM (regularity {f['beat_regularity']:.2f}), " if f['tempo_bpm'] > 0 else "no steady beat, ") +
        f"{f['key']['key']} ({f['key']['confidence']} confidence).",
        f"Loudness {f['loudness']['integrated_lufs']} LUFS, range {f['loudness']['loudness_range_lu']} LU, "
        f"peak {f['loudness']['sample_peak_dbfs']} dBFS.",
        f"Form {form}. Brightness {f['brightness_hz']:.0f} Hz, {f['onsets_per_sec']} onsets/s, "
        f"percussive share {f['percussive_share']:.2f}.",
        f"CLAP hears: mood {top('mood')}; energy {top('energy',1)}; texture {top('texture',1)}; "
        f"instruments {top('instruments',3)}; genre {top('genre',2)}.",
    ]
    if f.get("progressions"):
        lines.append(f"Most repeated changes: {f['progressions'][0]['cycle']}.")
    st = f.get("stems", {})
    if st.get("status") == "ok":
        s = st["stems"]
        lines.append("Stems (energy share): " + ", ".join(f"{n} {s[n]['energy_share_pct']}%" for n in s) + ".")
    return " ".join(lines)


def update_index(f: dict):
    LIB.mkdir(parents=True, exist_ok=True)
    idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
    idx[f["id"]] = {"name": f["name"], "source": f["source"], "label": f.get("label"),
                    "meta": f.get("meta", {}), "summary": f["summary"]}
    INDEX.write_text(json.dumps(idx, indent=1), encoding="utf-8")


def calibrate(min_tracks: int = 12) -> dict:
    """Turn raw tag cosines into z-scores against the whole library.

    A raw CLAP cosine says little alone (every track scores ~0.3 on 'cozy'); 'cozier than 90% of
    our tracks' says a lot. Writes library/tag_stats.json and adds clap.tags.relative to each track.
    """
    idx = load_index()
    feats = {}
    for tid in idx:
        fj = TRACKS / tid / "features.json"
        if fj.exists():
            f = json.loads(fj.read_text(encoding="utf-8"))
            if "raw" in f["clap"]["tags"]:
                feats[tid] = f
    if len(feats) < min_tracks:
        return {"status": "SKIP", "reason": f"only {len(feats)} tracks with raw tags, need {min_tracks}"}
    stats = {}
    for g, words in TAGS.items():
        for w in words:
            vals = np.array([f["clap"]["tags"]["raw"][g][w] for f in feats.values()])
            stats[f"{g}/{w}"] = {"mean": float(vals.mean()), "std": float(vals.std() + 1e-6)}
    (LIB / "tag_stats.json").write_text(json.dumps({"n": len(feats), "stats": stats}, indent=1), encoding="utf-8")
    for tid, f in feats.items():
        rel = {}
        for g, words in TAGS.items():
            zs = [(w, (f["clap"]["tags"]["raw"][g][w] - stats[f"{g}/{w}"]["mean"]) / stats[f"{g}/{w}"]["std"]) for w in words]
            zs.sort(key=lambda t: -t[1])
            rel[g] = [{"tag": w, "z": round(float(z), 2)} for w, z in zs[:4]]
        f["clap"]["tags"]["relative"] = rel
        f["summary"] = summarize(f)
        (TRACKS / tid / "features.json").write_text(json.dumps(f, indent=1), encoding="utf-8")
        update_index(f)
    return {"status": "ok", "n": len(feats)}


def load_index() -> dict:
    return json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}


def mean_emb(tid: str) -> np.ndarray | None:
    p = TRACKS / tid / "clap.npy"
    if not p.exists():
        return None
    E = np.load(p)
    v = E.mean(axis=0)
    return v / (np.linalg.norm(v) + 1e-9)


def similar(tid_or_path: str, k: int = 8) -> list:
    tid = tid_or_path
    if not (TRACKS / tid).exists():
        tid = slug(Path(tid_or_path))
    q = mean_emb(tid)
    if q is None:
        raise SystemExit(f"no embedding for {tid_or_path}; analyze it first")
    idx = load_index()
    rows = []
    for other in idx:
        if other == tid:
            continue
        v = mean_emb(other)
        if v is not None:
            rows.append((float(q @ v), other))
    rows.sort(reverse=True)
    return [{"id": o, "name": idx[o]["name"], "cosine": round(s, 3), "label": idx[o].get("label")} for s, o in rows[:k]]
