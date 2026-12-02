# Setup details

Everything below runs from the `ears/` folder of this gift. `EARS_HOME` should point at it.

## 1. Python environment
Python 3.11 (3.12 should work; versions in `ears/requirements.txt` were tested on 3.11).

```
cd ears
python -m venv .venv
# macOS / Linux
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
# Windows
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
```
The pins come from what the code imports: `numpy scipy librosa soundfile pyloudnorm matplotlib` (analysis and
packet), `torch transformers` (CLAP), `demucs` (stems, which pulls `dora_search einops julius lameenc openunmix`),
`scikit-learn` (the optional crowd model). `transformers` must stay below version 5.

## 2. ffmpeg
Audio is decoded by calling `ffmpeg` on PATH, and demucs needs it too.
Use an FFmpeg build that ships its shared libraries (on Windows the `-shared` build, not the static one): with torchaudio 2.11,
demucs writes stems through torchcodec, which loads FFmpeg's DLLs/shared objects.
`brew install ffmpeg`, `sudo apt install ffmpeg`, or `winget install Gyan.FFmpeg`. Check with `ffmpeg -version`.

## 3. Model weights (downloaded on first run, nothing is shipped)
| Model | Used for | Where it comes from | Size, cache |
|---|---|---|---|
| `laion/larger_clap_general` (CLAP) | mood / instrument / genre tags and the embedding that the crowd model and `similar` use | Hugging Face Hub, on the first call to `core.clap()` | under 1 GB, `~/.cache/huggingface` |
| `htdemucs` (demucs v4) | drums / bass / other / vocals stems | Meta's model server through torch hub, on the first stems run | about 80 MB, `~/.cache/torch/hub/checkpoints` |

No account or token is needed for either. Set `HF_HOME` to move the Hugging Face cache. Pass `--no-stems` to
`analyze` or `batch` to skip demucs (the packet then has no stem lanes). Offline machines: run once online first.

## 4. Optional GPU (NVIDIA)
`ears` picks CUDA automatically when `torch.cuda.is_available()`; `EARS_DEVICE=cpu` forces CPU, `EARS_DEVICE=cuda`
forces GPU. The default PyPI torch wheel on Windows is CPU-only, so GPU users install a CUDA build.

Windows, with [uv](https://docs.astral.sh/uv/) and an NVIDIA driver that supports CUDA 13:
```
cd ears
powershell -ExecutionPolicy Bypass -File .\setup-cuda-venv.ps1
.venv-cuda\Scripts\python.exe listen.py listen "C:\path\to\song.mp3"
```
The script builds `.venv-cuda` from `requirements.txt` with torch, torchaudio and torchcodec taken from the
PyTorch CUDA index. For a different CUDA version change `cu130` in the script (see https://pytorch.org/get-started/locally/).
The script also writes a small `sitecustomize.py` that removes `site-packages\nvidia` folders of OTHER Python
installs from PATH, which otherwise shadow the venv's cuDNN (error `SUBLIBRARY_VERSION_MISMATCH`).

Linux: `pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu130` inside the venv, then the rest of `requirements.txt`.
Check: `python -c "import torch; print(torch.cuda.is_available())"`.

## 5. Check it
```
python check_ears.py --help     # needs nothing installed beyond python
python check_ears.py            # synthetic tracks with known answers; downloads CLAP on first run
```
It exits 0 only when every check passes and at least 13 ran.

## 6. Train the crowd model (optional)
```
python deam_fetch.py            # DEAM annotations + metadata + audio from cvml.unige.ch (about 1.3 GB), CC BY-NC 4.0
python deam_run.py 2            # analyze all 1,802 clips with 2 workers; resumable; hours on CPU
python deam_train.py            # writes knowledge/crowd_model.json, prints artist-held-out and shuffled-control scores
python check_ears.py --deam     # re-measures it on held-out folds
```
`deam_train.py` refuses to write a model if fewer than 1,500 clips were analyzed or if the shuffled-rating control
scores above r 0.15. `--no-audio` on `deam_fetch.py` fetches only the ratings and metadata.

## 7. Optional: calibrate to your own collection
After analyzing 12 or more of your tracks: `python listen.py calibrate`. This writes `library/tag_stats.json`
(tag z-scores against your own tracks) and `knowledge/cue_rules_extra.json` anchors from your library's 10th and 90th
percentiles. The shipped `cue_rules_extra.json` already holds DEAM-based anchors; calibrating overwrites them
with yours, so copy the file first if you want to keep the originals.

## Where files land
`library/` (analysis cache and packets), `reference/deam/` (the dataset), both ignored by git via `ears/.gitignore`.
Set `EARS_LIB` to put the library elsewhere.

## Troubleshooting
- `ImportError: TorchCodec is required ...` or `Could not load this library: libtorchcodec_core*.dll` while stems run:
  FFmpeg linkage, not a missing package. `ffmpeg -version` working proves nothing; the static Windows build has no DLLs.
  Put the FFmpeg SHARED DLLs (same major version as torchcodec expects) next to the `ffmpeg.exe` that wins on PATH.
  Until then `--no-stems` still gives a full packet without stem lanes.
- `stems: {"status": "failed"}` in `features.json`: read `error` there; the rest of the analysis stands.
- Tags look flat: you have no calibrated library yet (see section 7).
- CLAP text embeddings all alike: you are on a different CLAP checkpoint; keep `laion/larger_clap_general` and run `check_ears.py`.
