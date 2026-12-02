"""Crowd model: what ~10 everyday listeners would likely rate a track, learned from DEAM.

Trained by deam_study.py on 1,802 DEAM clips (MediaEval 2013-2015, CC BY-NC, Creative Commons
music you did not make), each rated for arousal and valence on a 1-9 scale by about ten
crowd workers. Ridge regression on the mean CLAP embedding plus the measured features.
Its accuracy is the 10-fold cross-validated number stored beside the weights (cv_pearson);
quote that number with any prediction. It reads perceived emotion only, as the crowd did.
"""
from __future__ import annotations

import json

import numpy as np

from . import core
from .emotion import EXTRA_SPEC, KNOW

MODEL = KNOW / "crowd_model.json"
SCAL = ["tempo_bpm", "beat_regularity", "integrated_lufs", "loudness_range_lu", "brightness_hz", "onsets_per_sec",
        "percussive_share", "chord_changes_per_min"]
EXK = [e[0] for e in EXTRA_SPEC]


def scalar_vec(f: dict) -> list:
    L = f["loudness"]
    base = {"tempo_bpm": f["tempo_bpm"], "beat_regularity": f["beat_regularity"], "integrated_lufs": L["integrated_lufs"],
            "loudness_range_lu": L["loudness_range_lu"], "brightness_hz": f["brightness_hz"],
            "onsets_per_sec": f["onsets_per_sec"], "percussive_share": f["percussive_share"],
            "chord_changes_per_min": f["chord_changes_per_min"]}
    ex = f.get("extra") or {}
    return [float(base[k]) for k in SCAL] + [float(ex.get(k, np.nan)) for k in EXK] + \
           [1.0 if f["key"]["key"].endswith("minor") else 0.0]


def design(F: list, emb: list, mu=None, sd=None, med=None):
    """F: features dicts; emb: matching mean CLAP embeddings. Scalars are standardized and scaled to sit
    beside the unit-norm embedding. Missing scalars take the training median."""
    E = np.array([e / (np.linalg.norm(e) + 1e-9) for e in emb])
    S = np.array([scalar_vec(f) for f in F])
    if mu is None:
        med = np.nanmedian(S, axis=0)
    S = np.where(np.isnan(S), med, S)
    if mu is None:
        mu, sd = S.mean(axis=0), S.std(axis=0) + 1e-6
    return np.hstack([E, (S - mu) / sd * 0.1]), mu, sd, med


def predict_many(models: dict, F: list, emb: list) -> dict:
    out = {}
    for dim in ("arousal", "valence"):
        m = models[dim]
        X, *_ = design(F, emb, np.array(m["mu"]), np.array(m["sd"]), np.array(m["median"]))
        out[dim] = X @ np.array(m["coef"]) + m["intercept"]
    return out


def predict(f: dict, emb=None) -> dict | None:
    """Crowd arousal / valence for one analyzed track: raw 1-9 and rescaled to the engine's -1..1."""
    if not MODEL.exists():
        return None
    e = emb if emb is not None else core.mean_emb(f["id"])
    if e is None:
        return None
    models = json.loads(MODEL.read_text(encoding="utf-8"))
    p = predict_many(models, [f], [e])
    out = {}
    for dim in ("arousal", "valence"):
        x = float(p[dim][0])
        out[dim] = round(float(np.clip((x - 5) / 4, -1, 1)), 2)
        out[f"{dim}_1to9"] = round(x, 2)
        out[f"{dim}_cv_r"] = models[dim]["cv_pearson"]
    out["source"] = models["_meta"]["trained_on"]
    return out
