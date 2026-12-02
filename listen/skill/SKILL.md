---
name: listen
description: Let Claude "hear" a music track. Runs the ears toolkit (found at $EARS_HOME) on an audio file and returns a packet Claude reads like a score - loudness and form, spectrogram, chords, stems, CLAP mood/instrument/genre tags, an evidence-based emotion read and slot objections. Use when the user shares a song, asks how a track sounds or feels, asks whether music fits a game or video slot, or says /listen.
---

# /listen

Claude cannot take in audio directly. This toolkit turns a track into images, numbers and words.

## Where the toolkit lives (EARS_HOME)
`EARS_HOME` is the folder that holds `listen.py` (the `ears/` folder of this gift, copied or cloned anywhere).
Resolve it in this order and tell the user which one you used:
1. the `EARS_HOME` environment variable,
2. `~/ears`,
3. the folder the user names.
If none has a `listen.py`, stop and point the user at `SETUP.md` in this gift. Do not guess a path.

## Run it
```
cd "$EARS_HOME"
# with the venv from SETUP.md (preferred; GPU build is .venv-cuda, CPU build is .venv):
.venv/bin/python listen.py listen "<path to audio>"          # macOS / Linux
.venv\Scripts\python.exe listen.py listen "<path to audio>"   # Windows
# EARS_DEVICE=cpu forces CPU even when a GPU is present
```
First run on a track takes a few minutes with stems (demucs) and downloads the model weights once.
Then READ the packet image it prints (`library/tracks/<id>/packet.png`) with the Read tool. Do not describe a
track from the summary line alone.

Other commands: `analyze`, `emotion`, `step`, `batch`, `similar`, `calibrate`, `stems-backfill` (see `python listen.py -h`).

## How to read the packet (top to bottom)
1. Loudness (3 s LUFS) with form letters: same letter = repeated material. A deep dip is a breakdown.
2. Mel spectrogram: brightness, density, where instruments enter.
3. Chroma with chord estimates (red labels). Chords are estimates; trust repeated cycles more than single labels.
4. CLAP mood lane per 10 s window.
5. Stems lanes (drums/bass/other/vocals dB) when demucs ran.
6. Text strip: tags. With a calibrated library they are z-scores (z+1.5 = more X than ~90% of the user's own
   tracks); with no library they are raw cosines centered within each tag group, so read them as ordering only.

## Which reading to quote
- Headline arousal/valence = the CROWD MODEL (`perceived.crowd`, `ears/ears/crowd.py`), present only if the user
  trained it from DEAM (`deam_fetch.py`, `deam_run.py`, `deam_train.py`; see SETUP.md). When present, quote it as
  "about ten everyday listeners would likely rate this X of 9", with the artist-held-out r stored beside the
  weights (`cv_pearson`). When absent, the headline is the research rules and you say so.
- `perceived.research` (the cue rules) is the EXPLANATION, not the score. Measured on DEAM it tracks the crowd
  far less well than the crowd model does (see `knowledge/cue_rules.json`, `confidence_model`).
- Mode (major/minor) showed no valence link on DEAM even at high key confidence: the key estimator likely confuses
  relative keys. Do not lean on "it's in minor, so it's sad".

## Rules that keep the read grounded
- Arousal (energy) is predictable from audio; valence (happy/sad) much less. Say so when it matters.
- Measurement can DISQUALIFY a track for a slot, never ELECT one. The user's ear decides fit. Report
  "outside band" objections, not a best slot.
- Never print or quote song lyrics. If the user asks about lyrics, describe the vocal delivery from the packet instead.
- CLAP model is `laion/larger_clap_general`. `laion/larger_clap_music` produced collapsed text embeddings in the
  Hugging Face port used here (piano vs metal cosine 0.999); do not switch without re-running `python check_ears.py`.
- `transformers` is pinned below version 5 (see `requirements.txt`).
- CLAP audio over 10 s is a random slice per run unless windows are cut to 10 s or less; ears cuts its own windows.

## Knowledge base
`$EARS_HOME/knowledge/features-to-emotion.md`, `regulation-and-games.md`, and the machine-readable
`cue_rules.json` / `slot_targets.json` the emotion engine runs on. Read the .md files before giving emotional
or regulation advice about music.

## Optional: if you build a library
Every track you analyze is cached under `$EARS_HOME/library/`. Once it holds 12 or more tracks:
- `python listen.py calibrate` turns raw tags into z-scores against your own collection,
- `python listen.py similar <track>` lists the nearest tracks by CLAP embedding (`listen` prints them too).
With fewer tracks, say that "nearest tracks" is empty rather than inventing neighbours.
A personal taste model is not part of this gift. If the user wants one, it needs their own ratings and a
leave-one-out check against the majority-class baseline before any target counts as learned.

## Proof
`python check_ears.py` runs the synthetic-track suite (known key and tempo, emotion ordering, a mode-flip
sabotage control). `python check_ears.py --deam` adds a held-out re-measurement of the crowd model.
