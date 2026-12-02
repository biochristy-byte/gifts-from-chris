"""Second-wave features from knowledge/cue_rules.json "recommended_new_features".

Each feature follows the recipe the research pass wrote down. Anchors are NOT fit to anyone's
ratings: cue_rules gets them from the library's own 10th/90th percentiles (calibrate_extra), and
weights come from the evidence grade alone.
"""
from __future__ import annotations

import numpy as np

from . import core


def _roughness(S_mag: np.ndarray, freqs: np.ndarray, n_peaks: int = 12) -> float:
    """Plomp-Levelt / Sethares sensory dissonance over the strongest spectral peaks per frame."""
    vals = []
    for col in S_mag.T:
        idx = np.argpartition(col, -n_peaks)[-n_peaks:]
        f, a = freqs[idx], col[idx]
        keep = f > 50
        f, a = f[keep], a[keep]
        if f.size < 2:
            continue
        a = a / (a.max() + 1e-12)
        fi, fj = np.meshgrid(f, f)
        ai, aj = np.meshgrid(a, a)
        fmin = np.minimum(fi, fj)
        s = 0.24 / (0.021 * fmin + 19)
        d = np.abs(fi - fj)
        diss = ai * aj * (np.exp(-3.5 * s * d) - np.exp(-5.75 * s * d))
        vals.append(float(np.triu(diss, 1).sum()))
    return float(np.median(vals)) if vals else 0.0


def compute(f: dict, y: np.ndarray, sr: int) -> dict:
    import librosa
    out = {}
    hop = 512
    y_h, y_p = librosa.effects.hpss(y)

    # high/low energy ratio (alpha-ratio style split at 1 kHz), median dB
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    hi = S[freqs >= 1000].sum(axis=0)
    lo = S[freqs < 1000].sum(axis=0) + 1e-12
    out["high_low_energy_ratio_db"] = round(float(np.median(10 * np.log10(hi / lo + 1e-12))), 2)

    # roughness on the harmonic part, frames every ~0.5 s
    Sh = np.abs(librosa.stft(y_h, n_fft=4096, hop_length=int(sr * 0.5)))
    out["roughness"] = round(_roughness(Sh, librosa.fft_frequencies(sr=sr, n_fft=4096)), 4)

    # pitch register: magnitude-weighted median of piptrack pitches on the harmonic part, as MIDI
    pitches, mags = librosa.piptrack(y=y_h, sr=sr, hop_length=hop, fmin=80, fmax=2000)
    sel = mags > np.percentile(mags[mags > 0], 90) if np.any(mags > 0) else mags > 0
    pv = pitches[sel]
    if pv.size:
        out["pitch_register_midi"] = round(float(np.median(librosa.hz_to_midi(pv))), 1)

    # mode strength: best major correlation minus best minor correlation (continuous majorness)
    chroma = librosa.feature.chroma_cqt(y=y_h, sr=sr)
    prof = chroma.mean(axis=1)
    maj = max(np.corrcoef(prof, np.roll(core.KK_MAJOR, i))[0, 1] for i in range(12))
    mnr = max(np.corrcoef(prof, np.roll(core.KK_MINOR, i))[0, 1] for i in range(12))
    out["mode_strength"] = round(float(maj - mnr), 3)

    # onsets and attack slope (10-90% rise of onset strength within 80 ms before each peak)
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop)
    fps = sr / hop
    look = max(2, int(0.08 * fps))
    slopes = []
    for o in on:
        a, b = max(0, o - look), o + 1
        seg = env[a:b]
        if seg.size < 3 or seg.max() <= 0:
            continue
        pk = seg.max()
        try:
            t10 = np.argmax(seg >= 0.1 * pk)
            t90 = np.argmax(seg >= 0.9 * pk)
        except ValueError:
            continue
        dt = max(1, t90 - t10) / fps
        slopes.append(0.8 * pk / dt)
    if slopes:
        out["attack_slope"] = round(float(np.median(slopes)), 2)

    # articulation: fraction of each inter-onset interval the harmonic RMS stays above half its local peak
    rms = librosa.feature.rms(y=y_h, hop_length=256)[0]
    on256 = librosa.onset.onset_detect(y=y, sr=sr, hop_length=256)
    fr = []
    for a, b in zip(on256[:-1], on256[1:]):
        seg = rms[a:b]
        if seg.size >= 4 and seg.max() > 0:
            fr.append(float(np.mean(seg >= 0.5 * seg.max())))
    if fr:
        out["articulation_ratio"] = round(float(np.median(fr)), 3)   # 1 = legato, low = staccato

    # pulse clarity: tempogram peak at the beat lag relative to the mean
    tg = librosa.feature.tempogram(onset_envelope=env, sr=sr, hop_length=hop)
    if f["tempo_bpm"] > 0:
        lag = int(round(60.0 / f["tempo_bpm"] * fps))
        if 0 < lag < tg.shape[0]:
            out["pulse_clarity"] = round(float(np.median(tg[lag] / (tg[1:].mean(axis=0) + 1e-9))), 3)

    # crescendo / sudden-rise events per minute, from the 3 s loudness curve already measured
    st = f["loudness"]["short_term"]
    L, T = np.array(st["lufs"]), np.array(st["t"])
    events, i = 0, 0
    while i < len(L):
        j = np.searchsorted(T, T[i] + 8.0, side="right")
        if j > i + 1 and np.max(L[i + 1:j]) - L[i] >= 6:
            events += 1
            i = j
        else:
            i += 1
    out["crescendo_events_per_min"] = round(60 * events / max(f["duration_s"], 1), 2)

    # silence fraction: frames 30 dB below the 95th percentile RMS
    r = librosa.feature.rms(y=y, hop_length=hop)[0]
    ref = np.percentile(r, 95) + 1e-12
    out["silence_fraction"] = round(float(np.mean(20 * np.log10(r / ref + 1e-12) < -30)), 3)

    # syncopation: share of percussive onset strength landing off the 8th-note grid
    _, beats = librosa.beat.beat_track(y=y_p, sr=sr, hop_length=hop, trim=False)
    if len(beats) > 8:
        grid = []
        for a, b in zip(beats[:-1], beats[1:]):
            grid += [a, (a + b) / 2]
        grid = np.array(grid)
        envp = librosa.onset.onset_strength(y=y_p, sr=sr, hop_length=hop)
        onp = librosa.onset.onset_detect(onset_envelope=envp, sr=sr, hop_length=hop)
        if onp.size:
            dist = np.min(np.abs(onp[:, None] - grid[None, :]), axis=1)
            tol = max(1, int(0.05 * fps))
            w = envp[onp]
            out["syncopation_index"] = round(float(np.sum(w[dist > tol]) / (np.sum(w) + 1e-9)), 3)

    # harmonic surprise: mean surprisal of chord transitions under the track's own bigram model
    ch = [c["chord"] for c in f["chords"] if c["chord"] != "N"]
    if len(ch) > 8:
        from collections import Counter
        big = Counter(zip(ch[:-1], ch[1:]))
        uni = Counter(ch[:-1])
        V = len(set(ch))
        s = [-np.log2((big[(a, b)] + 0.5) / (uni[a] + 0.5 * V)) for a, b in zip(ch[:-1], ch[1:])]
        out["harmonic_surprise_bits"] = round(float(np.mean(s)), 2)
    return out
