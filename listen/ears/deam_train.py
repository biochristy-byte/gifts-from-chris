"""Train the crowd model (what ~10 everyday listeners would rate a track) from the public DEAM dataset.

Run after:  python deam_fetch.py   then   python deam_run.py 2
Usage:      python deam_train.py [--min 1500]

Reads  reference/deam/raw/*.csv and the analyzed clips in reference/deam/lib/tracks/
Writes knowledge/crowd_model.json (ridge on the mean CLAP embedding plus measured features)
The scores printed are 10-fold cross-validated with WHOLE ARTISTS held out of each test fold, so the
model cannot score by recognising a band's sound. A shuffled-rating control is printed beside them: it
must sit near zero, or the pipeline is leaking. Quote the artist-grouped number with any prediction.

Nothing here touches your own library. The weights are derived from DEAM only, so they are not shipped
in this repo: DEAM is CC BY-NC 4.0, and you should train your own copy.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import pearsonr, spearmanr

from ears import core
from ears.crowd import EXK, SCAL, design as _design

ROOT = Path(__file__).resolve().parent
DEAM = ROOT / "reference" / "deam"
RAW = DEAM / "raw"
DLIB = DEAM / "lib" / "tracks"
OUT = ROOT / "knowledge" / "crowd_model.json"
RNG = np.random.default_rng(20261102)
MIN_DEAM = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 1500   # refuse to train below this


def read_csv(p: Path) -> list:
    with open(p, newline="", encoding="utf-8", errors="replace") as fh:
        r = csv.reader(fh)
        head = [h.strip().replace(" ", "") for h in next(r)]
        return [dict(zip(head, [c.strip() for c in row])) for row in r if row]


def crowd_means() -> dict:
    out = {}
    for p in ("static_1_2000.csv", "static_2000_2058.csv"):
        for row in read_csv(RAW / p):
            out[int(row["song_id"])] = {"valence": float(row["valence_mean"]), "arousal": float(row["arousal_mean"])}
    return out


def deam_meta() -> dict:
    """song_id -> artist, from the three DEAM metadata CSVs (their layouts differ by year)."""
    out = {}
    for y in (2013, 2014, 2015):
        for d in read_csv(RAW / "meta" / f"metadata_{y}.csv"):
            d = {k.lower(): v.strip('"').strip() for k, v in d.items()}
            try:
                sid = int(d.get("song_id") or d.get("id"))
            except (TypeError, ValueError):
                continue
            out[sid] = d.get("artist") or d.get("file_name", "")
    return out


def load_deam() -> dict:
    out = {}
    if not DLIB.exists():
        return out
    for t in DLIB.iterdir():
        fj = t / "features.json"
        if fj.exists() and (t / "clap.npy").exists():
            f = json.loads(fj.read_text(encoding="utf-8"))
            f["_emb"] = np.load(t / "clap.npy").mean(axis=0)
            out[int(f["meta"]["deam_id"])] = f
    return out


def design(F, mu=None, sd=None, med=None):
    return _design(F, [f["_emb"] for f in F], mu, sd, med)


def train(rows: list, cr: dict, folds=10) -> tuple:
    from sklearn.linear_model import RidgeCV
    F = [f for _, f in rows]
    ids = [i for i, _ in rows]
    meta = deam_meta()
    art = [" ".join((meta.get(i) or f"unknown-{i}").lower().split()) for i in ids]
    alphas = np.logspace(-3, 2, 12)
    uniq = sorted(set(art)); RNG.shuffle(uniq)
    gfold = {a: k % folds for k, a in enumerate(uniq)}
    grouped = [np.array([j for j in range(len(F)) if gfold[art[j]] == k]) for k in range(folds)]
    n_emb = len(F[0]["_emb"])
    cols = {"all": slice(None), "embedding_only": slice(0, n_emb), "measurements_only": slice(n_emb, None)}

    def cv(yy, which="all"):
        pred = np.zeros(len(yy))
        for te in grouped:
            tr = np.setdiff1d(np.arange(len(yy)), te)
            Xtr, mu, sd, med = design([F[j] for j in tr])
            Xte, *_ = design([F[j] for j in te], mu, sd, med)
            c = cols[which]
            pred[te] = RidgeCV(alphas=alphas).fit(Xtr[:, c], yy[tr]).predict(Xte[:, c])
        return {"pearson": round(float(pearsonr(pred, yy)[0]), 3), "spearman": round(float(spearmanr(pred, yy)[0]), 3),
                "rmse": round(float(np.sqrt(np.mean((pred - yy) ** 2))), 3)}

    rep, models = {"artists": len(uniq), "folds": folds}, {}
    for dim in ("arousal", "valence"):
        y = np.array([cr[i][dim] for i in ids])
        res = {"artist_grouped": cv(y), "shuffled_grouped": cv(RNG.permutation(y)),
               "embedding_only_grouped": cv(y, "embedding_only"), "measurements_only_grouped": cv(y, "measurements_only")}
        X, mu, sd, med = design(F)
        m = RidgeCV(alphas=alphas).fit(X, y)
        rep[dim] = {**res, "alpha": float(m.alpha_)}
        models[dim] = {"coef": m.coef_.tolist(), "intercept": float(m.intercept_), "mu": mu.tolist(), "sd": sd.tolist(),
                       "median": med.tolist(), "alpha": float(m.alpha_), "cv_pearson": res["artist_grouped"]["pearson"],
                       "cv": f"{folds}-fold, artist-grouped"}
    models["_meta"] = {"n_train": len(F), "artists": len(uniq), "scalars": SCAL + EXK + ["is_minor"], "scale": "DEAM 1-9 crowd mean",
                       "clap_model": core.CLAP_MODEL, "trained_on": "DEAM static song-level means (MediaEval 2013-2015)"}
    return rep, models


def main():
    cr = crowd_means()
    deam = {i: f for i, f in load_deam().items() if i in cr}
    print(f"DEAM clips analyzed with ratings: {len(deam)} (of {len(cr)} rated)")
    if len(deam) < MIN_DEAM:
        print(f"RED: {len(deam)} DEAM clips < floor {MIN_DEAM}; refusing to train. Run deam_fetch.py then deam_run.py first.")
        sys.exit(1)
    rep, models = train([(i, deam[i]) for i in sorted(deam)], cr)
    print(f"{rep['artists']} artists, {rep['folds']} folds, whole artists held out of every test fold")
    for d in ("arousal", "valence"):
        print(f"  {d}: " + "  ".join(f"{k} r={v['pearson']}" for k, v in rep[d].items() if isinstance(v, dict)))
    for d in ("arousal", "valence"):
        if rep[d]["shuffled_grouped"]["pearson"] > 0.15:
            print(f"RED: shuffled-rating control for {d} scored r={rep[d]['shuffled_grouped']['pearson']} (must be < 0.15); not writing the model")
            sys.exit(1)
    OUT.write_text(json.dumps(models), encoding="utf-8")
    (DEAM / "train_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
