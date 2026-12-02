"""Render the 'see it' packet: one tall PNG Claude reads like a score."""
from __future__ import annotations

import numpy as np

SECTION_COLORS = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756", "#72B7B2", "#EECA3B", "#9D755D",
                  "#BAB0AC", "#FF9DA6"]
STEM_COLORS = {"drums": "#E45756", "bass": "#4C78A8", "other": "#54A24B", "vocals": "#B279A2"}


def render(f: dict, y: np.ndarray, sr: int, out_png):
    import librosa
    import librosa.display
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    total = f["duration_s"]
    has_stems = f.get("stems", {}).get("status") == "ok"
    rows = [1.3, 2.2, 1.6, 0.6] + ([1.4] if has_stems else []) + [0.5]
    fig, axes = plt.subplots(len(rows), 1, figsize=(16, sum(rows) * 1.25 + 1.2), sharex=True,
                             gridspec_kw={"height_ratios": rows})
    fig.patch.set_facecolor("white")
    k = f["key"]
    safe_name = f["name"].replace("$", r"\$")   # a bare $ starts matplotlib mathtext ("Wet A$$ Process")
    fig.suptitle(f"{safe_name}   |   {total:.0f}s   {f['tempo_bpm']:.0f} BPM   {k['key']} ({k['confidence']})   "
                 f"{f['loudness']['integrated_lufs']} LUFS   LRA {f['loudness']['loudness_range_lu']} LU",
                 fontsize=13, x=0.01, ha="left", fontweight="bold")
    ai = 0

    # 1 loudness curve + sections
    ax = axes[ai]; ai += 1
    st = f["loudness"]["short_term"]
    labels = {}
    for s in f["sections"]:
        c = SECTION_COLORS[(ord(s["label"]) - 65) % len(SECTION_COLORS)]
        ax.axvspan(s["start"], s["end"], color=c, alpha=0.18, lw=0)
        ax.text((s["start"] + s["end"]) / 2, 0.92, s["label"], transform=ax.get_xaxis_transform(),
                ha="center", va="top", fontsize=11, fontweight="bold", color=c)
    ax.plot(st["t"], st["lufs"], color="#222", lw=1.6)
    ax.axhline(f["loudness"]["integrated_lufs"], color="#888", ls="--", lw=0.8)
    lo = min([v for v in st["lufs"] if v > -60] or [-40])
    ax.set_ylim(lo - 3, max(st["lufs"] + [-10]) + 3)
    ax.set_ylabel("LUFS (3s)")
    ax.set_title("Loudness and form (letters repeat when material repeats)", loc="left", fontsize=10)

    # 2 mel spectrogram + beats
    ax = axes[ai]; ai += 1
    S = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=sr, n_mels=96, fmax=11000), ref=np.max)
    librosa.display.specshow(S, sr=sr, x_axis="time", y_axis="mel", fmax=11000, ax=ax, cmap="magma")
    ax.set_title("Mel spectrogram", loc="left", fontsize=10)
    ax.set_xlabel("")

    # 3 chroma + chord labels
    ax = axes[ai]; ai += 1
    ch = librosa.feature.chroma_cqt(y=y, sr=sr)
    librosa.display.specshow(ch, sr=sr, x_axis="time", y_axis="chroma", ax=ax, cmap="Greys")
    ax.set_title("Chroma with estimated chords", loc="left", fontsize=10, pad=12)
    ax.set_xlabel("")
    last_x = -99
    for c in f["chords"]:
        if c["chord"] == "N" or c["end"] - c["start"] < 0.8:
            continue
        if c["start"] - last_x < total / 90:
            continue
        ax.text(c["start"], 1.01, c["chord"], fontsize=7, color="#C0392B", va="bottom",
                transform=ax.get_xaxis_transform(), clip_on=False)
        last_x = c["start"]

    # 4 CLAP mood lane
    ax = axes[ai]; ai += 1
    ws = f["clap"]["windows_s"]
    moods = f["clap"]["tags"]["mood_by_window"]
    uniq = list(dict.fromkeys(moods))
    for i, (t0, m) in enumerate(zip(ws, moods)):
        t1 = ws[i + 1] if i + 1 < len(ws) else total
        c = SECTION_COLORS[uniq.index(m) % len(SECTION_COLORS)]
        ax.axvspan(t0, t1, color=c, alpha=0.55, lw=0)
        ax.text((t0 + t1) / 2, 0.5, m, ha="center", va="center", fontsize=8, transform=ax.get_xaxis_transform())
    ax.set_yticks([])
    ax.set_title("CLAP mood per 10s window", loc="left", fontsize=10)

    # 5 stems
    if has_stems:
        ax = axes[ai]; ai += 1
        for n, d in f["stems"]["stems"].items():
            db = np.array(d["db_per_sec"])
            ax.plot(np.arange(len(db)) + 0.5, db, color=STEM_COLORS[n], lw=1.3,
                    label=f"{n} {d['energy_share_pct']}%")
        ax.set_ylim(-60, 0)
        ax.axhline(-45, color="#aaa", lw=0.6, ls=":")
        ax.set_ylabel("dB")
        ax.legend(loc="upper right", fontsize=8, ncol=4, frameon=False)
        ax.set_title("Stems (dotted line = presence threshold)", loc="left", fontsize=10)

    # 6 text strip
    ax = axes[ai]
    ax.axis("off")
    t = f["clap"]["tags"].get("relative") or f["clap"]["tags"]
    val = lambda x: f"z{x['z']:+.1f}" if "z" in x else f"{x['p']:.2f}"
    txt = ("mood: " + ", ".join(f"{x['tag']} {val(x)}" for x in t["mood"][:3]) +
           "    instruments: " + ", ".join(x["tag"] for x in t["instruments"][:4]) +
           "    genre: " + ", ".join(x["tag"] for x in t["genre"][:2]) +
           f"    onsets/s {f['onsets_per_sec']}   perc {f['percussive_share']:.2f}   bright {f['brightness_hz']:.0f} Hz")
    ax.text(0, 0.5, txt, fontsize=9, va="center", transform=ax.transAxes)

    axes[-2].set_xlim(0, total)
    axes[-2].set_xlabel("seconds")
    axes[-2].tick_params(labelbottom=True)   # sharex hides inner labels; the true bottom row is the text strip
    import matplotlib.ticker as mt
    axes[-2].xaxis.set_major_formatter(mt.FuncFormatter(lambda s, _: f"{int(s // 60)}:{int(s % 60):02d}"))
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out_png, dpi=80)
    plt.close(fig)
