# listen: let Claude hear your music

Claude cannot take in audio. `/listen` turns a song into things it can perceive: an image it reads like a score,
measurements, and an evidence-based emotion read. You get a Claude that can say "the breakdown at 1:40 drops the
drums and bass and leaves a pad, the chords cycle Am-F-C-G, and about ten everyday listeners would rate it calm
rather than tense", and mean it.

## What the packet contains
Running `/listen song.mp3` writes `library/tracks/<id>/packet.png` plus `features.json`:

| Part | What it is |
|---|---|
| Loudness and form | 3-second LUFS curve with form letters (same letter = repeated material) |
| Mel spectrogram | brightness, density, where instruments enter |
| Chroma and chords | chord estimates per bar, most repeated chord cycle, key and tempo |
| CLAP lane | zero-shot mood, energy, texture, instrument and genre tags per 10 s window |
| Stems | drums / bass / other / vocals loudness over time (demucs) |
| Emotion read | arousal, valence and tension from graded research cue rules, with the evidence behind each |
| Crowd model (optional) | what ~10 everyday listeners would rate arousal and valence, trained by you on the public DEAM dataset |
| Slot objections | where a track falls outside published bands for a game or video slot (it can disqualify, never elect) |
| Nearest tracks (optional) | closest tracks in your own analyzed library |

## Requirements
- Python 3.11, `ffmpeg` on PATH, about 6 GB of disk for packages and model weights.
- Works on CPU (a few minutes per track with stems). An NVIDIA GPU makes it much faster.
- Claude Code, to use the `/listen` skill.

## Install (6 steps)
1. Copy this `listen/` folder somewhere permanent, for example `~/listen`.
2. `cd ~/listen/ears` and create the environment: `python -m venv .venv` then `.venv/bin/pip install -r requirements.txt`
   (Windows: `.venv\Scripts\pip`). GPU users see `SETUP.md`.
3. Install ffmpeg (`brew install ffmpeg`, `apt install ffmpeg`, or `winget install ffmpeg`).
4. Set `EARS_HOME` to the `ears` folder (`export EARS_HOME=~/listen/ears`, or `setx EARS_HOME ...` on Windows).
5. Copy `skill/` to `~/.claude/skills/listen/` so the file is `~/.claude/skills/listen/SKILL.md`.
6. Prove it: `cd "$EARS_HOME" && .venv/bin/python check_ears.py` (downloads the CLAP weights on first run, then runs the synthetic-track checks).

## Example
In Claude Code:
```
/listen ~/Music/some-song.mp3
```
Claude runs `listen.py listen`, opens the packet image, and answers from what it sees: form, chords, instrument
entries, mood tags, and the emotion read with its evidence. Or run it yourself:
```
cd "$EARS_HOME" && .venv/bin/python listen.py listen ~/Music/some-song.mp3
```

## The crowd model (optional, trained by you)
The arousal/valence "about ten listeners would rate this" read comes from a ridge model trained on DEAM
(1,802 clips, each rated by about ten crowd workers). DEAM is public but licensed CC BY-NC 4.0, so this gift ships
the recipe, not the weights:
```
python deam_fetch.py      # downloads DEAM (about 1.3 GB audio) into reference/deam/
python deam_run.py 2      # analyzes every clip, 2 workers; hours on CPU, resumable
python deam_train.py      # trains, prints artist-held-out accuracy, writes knowledge/crowd_model.json
```
Without it, `/listen` still works and the headline read falls back to the research rules.

## Limits
- Arousal (energy) is predictable from audio. Valence (happy versus sad) is much harder; expect weaker agreement.
- Chord and key estimates are estimates. The key estimator can confuse relative major and minor, so mode is not
  evidence of mood here.
- Claude reads a picture and numbers, not sound. It can describe structure and likely feel; it cannot judge
  performance quality, mix taste or whether a track is good.
- CLAP tags are zero-shot guesses. With under 12 analyzed tracks they are not calibrated to your collection.
- Lyrics are never transcribed or quoted. Vocals appear only as a stem lane.
- The first run downloads model weights and is slow; later runs of the same file reuse the cache in `library/`.
- Tested on Windows with Python 3.11; macOS and Linux paths are written but not run by the author.
