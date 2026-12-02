"""Download the public DEAM dataset (MediaEval 2013-2015, CC BY-NC 4.0) into reference/deam/.

Usage: python deam_fetch.py [--no-audio]

Source: https://cvml.unige.ch/databases/DEAM/ (read the dataset's license and cite it before you use it).
Fetches three zips, then lays them out the way deam_run.py and deam_train.py expect:

  reference/deam/raw/static_1_2000.csv, static_2000_2058.csv    crowd mean arousal / valence per clip
  reference/deam/raw/rater_1_2000.csv, rater_2000_2058.csv      one row per rater per clip
  reference/deam/raw/meta/metadata_2013.csv ... 2015.csv        artist / title (used to hold artists out of CV)
  reference/deam/MEMD_audio/<id>.mp3                            1,802 audio clips (about 1.3 GB download)

Already-present files are skipped, so a dropped download resumes at the next zip.
"""
from __future__ import annotations

import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEAM = ROOT / "reference" / "deam"
RAW = DEAM / "raw"
BASE = "https://cvml.unige.ch/databases/DEAM/"
ANN = "annotations/annotations averaged per song/song_level/static_annotations_averaged_songs_{}.csv"
RATER = "annotations/annotations per each rater/song_level/static_annotations_songs_{}.csv"


def get(name: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"have {dest.name}")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    print(f"downloading {BASE}{name} ...", flush=True)
    with urllib.request.urlopen(BASE + name) as r, open(part, "wb") as out:
        shutil.copyfileobj(r, out, 1 << 20)
    part.replace(dest)
    return dest


def main():
    tmp = DEAM / "download"
    ann = zipfile.ZipFile(get("DEAM_Annotations.zip", tmp / "DEAM_Annotations.zip"))
    for span, out_name in (("1_2000", "1_2000"), ("2000_2058", "2000_2058")):
        (RAW / f"static_{out_name}.csv").write_bytes(ann.read(ANN.format(span)))
        (RAW / f"rater_{out_name}.csv").write_bytes(ann.read(RATER.format(span)))
    meta = zipfile.ZipFile(get("metadata.zip", tmp / "metadata.zip"))
    (RAW / "meta").mkdir(parents=True, exist_ok=True)
    for y in (2013, 2014, 2015):
        (RAW / "meta" / f"metadata_{y}.csv").write_bytes(meta.read(f"metadata/metadata_{y}.csv"))
    print("annotations and metadata ready")
    if "--no-audio" in sys.argv:
        return
    aud = zipfile.ZipFile(get("DEAM_audio.zip", tmp / "DEAM_audio.zip"))
    dest = DEAM / "MEMD_audio"
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for m in aud.namelist():
        if m.lower().endswith(".mp3"):
            (dest / Path(m).name).write_bytes(aud.read(m))
            n += 1
    print(f"audio ready: {n} clips in {dest}")
    print("next: python deam_run.py 2   then   python deam_train.py")


if __name__ == "__main__":
    main()
