"""Evidence-based emotion read.

Runs knowledge/cue_rules.json (acoustic cue -> arousal / valence / tension, weighted by the
literature; see knowledge/features-to-emotion.md) and knowledge/slot_targets.json (measurable
bands per game slot; see knowledge/regulation-and-games.md).

Rules this module keeps:
1. It reports PERCEIVED emotion (what the music sounds like), never felt emotion.
2. Arousal is predictable from audio, valence much less, tension is largely derived. Each
   dimension carries its own confidence.
3. A slot check can DISQUALIFY a track but never ELECT one. Fit is the listener's ear
   (memory: feedback_spectral_fit_is_not_vibe_fit). Output lists objections, never a best slot.
"""
from __future__ import annotations

import json
import re

import numpy as np

from . import core

KNOW = core.ROOT / "knowledge"

# Words for the valence x arousal x tension space, from circumplex and GEMS vocabularies.
WORDS = {
    ("+", "+", "lo"): ["bright", "joyful"],
    ("+", "+", "hi"): ["heroic", "exhilarating"],
    ("+", "-", "lo"): ["peaceful", "tender"],
    ("+", "-", "hi"): ["wistful", "yearning"],
    ("-", "+", "lo"): ["restless", "brooding"],
    ("-", "+", "hi"): ["tense", "ominous"],
    ("-", "-", "lo"): ["melancholy", "reflective"],
    ("-", "-", "hi"): ["sad", "haunting"],
}


def _load(name):
    p = KNOW / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _tag_z(f: dict) -> dict:
    """z-score of every raw tag against the library (tag_stats.json), else centered raw cosines.
    Measured 11/02/2026 on 1,802 DEAM clips after the rule regrade: library norms gave the rule engine
    arousal rho 0.60 / valence 0.20 vs 0.57 / 0.14 with DEAM norms (knowledge/tag_stats_world.json),
    so the engine keeps library norms. The headline crowd model does not use tag norms at all."""
    raw = f["clap"]["tags"].get("raw", {})
    sp = core.LIB / "tag_stats.json"
    stats = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None
    out = {}
    for g, d in raw.items():
        vals = np.array(list(d.values()))
        for w, v in d.items():
            s = stats and stats["stats"].get(f"{g}/{w}")
            out[(g, w)] = (v - s["mean"]) / s["std"] if s else (v - vals.mean()) / (vals.std() + 1e-6)
    return out


# Second-wave cues. Direction, dimension and grade transcribe knowledge/cue_rules.json
# "recommended_new_features" and knowledge/features-to-emotion.md. Weights come from the grade ONLY,
# anchors from the library's own 10th/90th percentiles: nothing here is fit to anyone's ratings.
GRADE_WEIGHT = {"strong": 0.6, "moderate": 0.35, "weak": 0.15}
EXTRA_SPEC = [
    ("mode_strength", "valence", "+", "strong", "Eerola et al 2013 (mode largest valence cue); continuous form per recommended_new_features"),
    ("pitch_register_midi", "valence", "+", "moderate", "Juslin & Laukka 2003; contested for pleasantness (Ilie & Thompson 2006)"),
    ("pitch_register_midi", "tension", "-", "moderate", "Eerola et al 2013: low register largest structural cue for scary"),
    ("roughness", "tension", "+", "moderate", "McDermott et al 2016; Eerola et al 2009 anger model"),
    ("roughness", "valence", "-", "weak", "Lahdelma & Eerola 2016: preference is an inverted U, so only a weak linear pull"),
    ("high_low_energy_ratio_db", "arousal", "+", "moderate", "Eerola, Ferrer & Alluri 2012; Juslin & Laukka 2003 high-frequency energy"),
    ("attack_slope", "arousal", "+", "moderate", "Juslin & Laukka 2003; Eerola, Ferrer & Alluri 2012"),
    ("articulation_ratio", "arousal", "-", "moderate", "Juslin & Laukka 2003 Table 9: legato marks sadness and tenderness"),
    ("pulse_clarity", "arousal", "+", "weak", "Madison et al 2011 beat salience"),
    ("crescendo_events_per_min", "arousal", "+", "weak", "de Fleurian & Pearce 2021; Bernardi et al 2009"),
    ("silence_fraction", "arousal", "-", "weak", "Bernardi, Porta & Sleight 2006"),
    ("syncopation_index", "arousal", "+", "weak", "Witek et al 2014 (inverted U for pleasure; linear for activity is weak)"),
    ("harmonic_surprise_bits", "tension", "+", "weak", "Cheung et al 2019; Huron 2006"),
]


def calibrate_extra(min_tracks: int = 12) -> dict:
    """Write knowledge/cue_rules_extra.json with anchors at the library's 10th/90th percentiles."""
    idx = json.loads(core.INDEX.read_text(encoding="utf-8")) if core.INDEX.exists() else {}
    cols: dict = {}
    for tid in idx:
        fj = core.TRACKS / tid / "features.json"
        if not fj.exists():
            continue
        ex = json.loads(fj.read_text(encoding="utf-8")).get("extra") or {}
        for k, v in ex.items():
            if isinstance(v, (int, float)):
                cols.setdefault(k, []).append(float(v))
    rules, skipped = [], []
    for feat, dim, sign, grade, src in EXTRA_SPEC:
        v = cols.get(feat, [])
        if len(v) < min_tracks:
            skipped.append(f"{feat}: {len(v)} tracks")
            continue
        lo, hi = float(np.percentile(v, 10)), float(np.percentile(v, 90))
        if hi <= lo:
            skipped.append(f"{feat}: no spread")
            continue
        rules.append({"feature": feat, "dimension": dim, "direction": sign, "weight": GRADE_WEIGHT[grade],
                      "anchors": {"low": round(lo, 4), "high": round(hi, 4)}, "evidence": grade,
                      "sources": [src], "note": f"anchors = library p10/p90 over {len(v)} tracks; weight from grade"})
    out = {"generated_by": "ears.emotion.calibrate_extra", "rules": rules, "skipped": skipped}
    (KNOW / "cue_rules_extra.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return {"rules": len(rules), "skipped": skipped}


def feature_values(f: dict) -> dict:
    L = f["loudness"]
    v = {"tempo_bpm": f["tempo_bpm"], "beat_regularity": f["beat_regularity"],
         "integrated_lufs": L["integrated_lufs"], "loudness_range_lu": L["loudness_range_lu"],
         "sample_peak_dbfs": L["sample_peak_dbfs"], "brightness_hz": f["brightness_hz"],
         "onsets_per_sec": f["onsets_per_sec"], "percussive_share": f["percussive_share"],
         "chord_changes_per_min": f["chord_changes_per_min"],
         "mode": f["key"]["key"].split()[-1], "key_confidence": f["key"]["confidence"],
         "duration_s": f["duration_s"]}
    if f["tempo_bpm"] <= 0 or f["beat_count"] < 8:          # no pulse (a drone or pad layer): tempo says nothing
        for k in ("tempo_bpm", "beat_regularity"):
            v.pop(k, None)
    st = f.get("stems", {})
    if st.get("status") == "ok":
        for n, d in st["stems"].items():
            v[f"{n}_pct"] = d["energy_share_pct"]
            v[f"{n}_share_pct"] = d["energy_share_pct"]
    v.update(f.get("extra", {}))
    v["_tag_z"] = _tag_z(f)
    return v


def _scaled(x, lo, hi):
    if hi == lo:
        return 0.0
    return float(np.clip(2 * (x - lo) / (hi - lo) - 1, -1, 1))


def _tag_map_score(levels: dict, group: str, tz: dict):
    """Weighted mean of tag levels, weighting each tag by how far ABOVE the library norm it sits."""
    zs = [(tz.get((group, tag)), lvl) for tag, lvl in levels.items()]
    zs = [(z, lvl) for z, lvl in zs if z is not None]
    if not zs:
        return None
    z = np.array([q for q, _ in zs])
    w = np.exp(z - z.max())                 # softmax over library z-scores: always defined, favours standouts
    return float(np.sum(w * np.array([l for _, l in zs])) / np.sum(w))


def all_rules(rules: dict) -> list:
    """Base research rules plus the generated second-wave rules (knowledge/cue_rules_extra.json)."""
    ext = _load("cue_rules_extra.json")
    return rules["rules"] + (ext["rules"] if ext else [])


def dimension_scores(vals: dict, rules: dict) -> dict:
    acc = {d: [0.0, 0.0, []] for d in rules["dimensions"]}
    rule_list = rules["rules"] if rules.get("_no_extra") else all_rules(rules)
    for r in rule_list:
        feat, dim = r["feature"], r["dimension"]
        if dim not in acc:
            continue
        if feat == "mode" and dim == "valence" and "mode_strength" in vals and not rules.get("_no_extra"):
            continue                                  # the continuous majorness score replaces the binary call
        w = float(r.get("weight", 0.5))
        if r.get("type") == "tag_map":
            group = "energy" if "energy" in feat else "mood"
            s = _tag_map_score(r["levels"], group, vals["_tag_z"])
            if s is None:
                continue
            x = f"clap {group}"
        elif feat not in vals:
            continue
        else:
            x = vals[feat]
            if isinstance(x, str):
                if x not in r.get("levels", {}):
                    continue
                s = float(r["levels"][x])
                cm = r.get("confidence_multiplier")
                if cm:
                    w *= float(cm.get(vals.get("key_confidence"), 1.0))
            else:
                a = r.get("anchors", {})
                if "low" not in a or "high" not in a:
                    continue
                s = _scaled(float(x), float(a["low"]), float(a["high"]))
        if r.get("direction") == "-":
            s = -s
        acc[dim][0] += w * s
        acc[dim][1] += w
        acc[dim][2].append({"feature": feat, "value": x, "push": round(w * s, 2), "evidence": r.get("evidence")})
    out = {}
    for d, (num, den, contrib) in acc.items():
        contrib.sort(key=lambda c: -abs(c["push"]))
        out[d] = {"score": round(num / den, 2) if den else None, "drivers": contrib[:4], "rules_applied": len(contrib)}
    return out


_COND = re.compile(r"^\s*(>=|<=|>|<|==)?\s*(-?\d+(?:\.\d+)?)\s*$")


def cond_ok(spec, x) -> bool | None:
    """Parse the rule file's condition strings: '>=115', '<=-20', 'medium|high', 'minor'."""
    if isinstance(spec, dict):
        if not spec:
            return None
        if "eq" in spec and x != spec["eq"]:
            return False
        if "in" in spec and x not in spec["in"]:
            return False
        if isinstance(x, str):
            return ("min" not in spec and "max" not in spec) or None
        return all(cond_ok(f"{op}{v}", x) for op, v in ((">=", spec.get("min")), ("<=", spec.get("max"))) if v is not None)
    if isinstance(spec, (int, float)):
        return x == spec
    m = _COND.match(str(spec))
    if m:
        if isinstance(x, str):
            return None
        op, val = m.group(1) or "==", float(m.group(2))
        return {">=": x >= val, "<=": x <= val, ">": x > val, "<": x < val, "==": x == val}[op]
    if isinstance(x, str):
        return x in str(spec).split("|")
    return None                                   # a prose condition this engine cannot evaluate


def apply_interactions(dims: dict, vals: dict, rules: dict) -> list:
    fired = []
    for it in rules.get("interactions", []):
        when = it.get("when", {})
        ok = True
        for k, spec in when.items():
            if k == "acoustic_arousal_vs_clap_energy":
                ok = None
                break
            if k not in vals:
                ok = False
                break
            r = cond_ok(spec, vals[k])
            if r is None or r is False:
                ok = r
                break
        if not ok:
            continue
        for d, shift in (it.get("effect") or {}).items():
            if d in dims and dims[d]["score"] is not None:
                dims[d]["score"] = round(float(np.clip(dims[d]["score"] + float(shift), -1, 1)), 2)
        fired.append({"id": it["id"], "label": it.get("label"), "evidence": it.get("evidence")})
    return fired


def cue_conflict(dims: dict, vals: dict, rules: dict) -> dict | None:
    """Acoustic arousal (no CLAP) against CLAP's energy tag map: a large disagreement is worth saying."""
    acoustic = [r for r in rules["rules"] if r["dimension"] == "arousal" and r.get("type") != "tag_map"]
    sub = dimension_scores(vals, {**rules, "rules": acoustic})["arousal"]["score"]
    clap_rule = next((r for r in rules["rules"] if r["feature"] == "clap_energy"), None)
    clap = _tag_map_score(clap_rule["levels"], "energy", vals["_tag_z"]) if clap_rule else None
    if sub is None or clap is None:
        return None
    if np.sign(sub) != np.sign(clap) and abs(sub - clap) >= 0.6:
        return {"acoustic_arousal": round(sub, 2), "clap_energy": round(clap, 2),
                "note": "measured cues and the learned tag disagree on energy; trust the listener's ear here"}
    return None


def loop_risk(f: dict, vals: dict) -> dict:
    """Signals from the loop_risk block: what would pull a player into focused listening."""
    st = f["loudness"]["short_term"]
    t, L = np.array(st["t"]), np.array(st["lufs"])
    jumps = 0
    for i in range(len(L)):
        j = np.searchsorted(t, t[i] + 3.0, side="right")
        if j > i + 1 and np.max(L[i + 1:j]) - L[i] >= 6:
            jumps += 1
    jumps_pm = round(60 * jumps / max(f["duration_s"], 1), 1)
    secs = len(set(s["label"] for s in f["sections"]))
    lead = None
    stems = f.get("stems", {})
    if stems.get("status") == "ok":
        s = stems["stems"]
        lead = max(s["vocals"]["energy_share_pct"], s["other"]["energy_share_pct"])
    flags = []
    if f["duration_s"] < 60:
        flags.append(f"short loop ({f['duration_s']:.0f}s) repeats often")
    if secs <= 1:
        flags.append("one section only, little variety inside the loop")
    if jumps_pm >= 2:
        flags.append(f"{jumps_pm} sudden loudness jumps per minute grab attention")
    if lead is not None and lead >= 60:
        flags.append(f"dominant lead line ({lead:.0f}% of energy) becomes the hook players learn to dread")
    return {"loop_length_s": f["duration_s"], "distinct_sections": secs, "salient_jumps_per_min": jumps_pm,
            "lead_prominence_pct": lead, "flags": flags,
            "level": "higher" if len(flags) >= 2 else "some" if flags else "low",
            "evidence": "moderate for the exposure curve, weak for game-specific fatigue"}


def breathing_swell(f: dict) -> dict:
    """Loudness swell period from the 3 s LUFS curve (1 s hop). Leslie 2019: swells every ~10 s
    pulled breathing toward 6 per minute. Reports the period and how strong the swell is."""
    L = np.array(f["loudness"]["short_term"]["lufs"], dtype=float)
    if L.size < 40:
        return {"status": "SKIP", "reason": "track under 40 s"}
    L = L - np.convolve(L, np.ones(15) / 15, mode="same")     # remove slow drift and section changes
    L = L[7:-7]
    L = (L - L.mean()) / (L.std() + 1e-9)
    ac = np.correlate(L, L, mode="full")[L.size - 1:] / L.size
    lags = np.arange(ac.size)
    band = (lags >= 6) & (lags <= 16)
    lag = int(lags[band][np.argmax(ac[band])])
    strength = float(ac[lag])
    reg = (_load("slot_targets.json") or {}).get("regulation", {}).get("breathing_swell", {})
    lo, hi = reg.get("min_period_sec", 8), reg.get("max_period_sec", 12)
    return {"period_s": lag, "strength": round(strength, 2), "in_breathing_band": bool(lo <= lag <= hi and strength >= 0.3),
            "band_s": [lo, hi], "evidence": reg.get("evidence", "weak"),
            "note": "strength >= 0.3 counts as a real swell; below that the loudness is steady"}


def transition(tid_a: str, tid_b: str) -> dict:
    """Is moving from track A to track B a gentle step? Uses the regulation block (ISO steps)."""
    fa = json.loads((core.TRACKS / tid_a / "features.json").read_text(encoding="utf-8"))
    fb = json.loads((core.TRACKS / tid_b / "features.json").read_text(encoding="utf-8"))
    reg = (_load("slot_targets.json") or {}).get("regulation", {})
    d_bpm = round(fb["tempo_bpm"] - fa["tempo_bpm"], 1)
    d_lu = round(fb["loudness"]["integrated_lufs"] - fa["loudness"]["integrated_lufs"], 1)
    objections = []
    mb = reg.get("iso_step", {}).get("max_bpm_change_between_tracks")
    if mb is not None and abs(d_bpm) > mb:
        objections.append(f"tempo jumps {d_bpm:+} BPM (gentle step is within {mb})")
    ml = reg.get("loudness_step", {}).get("max_lu_change_between_tracks")
    if ml is not None and abs(d_lu) > ml:
        objections.append(f"loudness jumps {d_lu:+} LU (gentle step is within {ml})")
    gap = reg.get("silence_gap", {}).get("min_sec_before_calming_track")
    ea, eb = fa.get("emotion", {}), fb.get("emotion", {})
    calming = ea.get("arousal") is not None and eb.get("arousal") is not None and eb["arousal"] < ea["arousal"] - 0.2
    return {"from": fa["name"], "to": fb["name"], "tempo_change_bpm": d_bpm, "loudness_change_lu": d_lu,
            "objections": objections, "advice": (f"put {gap}+ s of silence before the calmer track" if calming and gap else None),
            "evidence": "weak (no study measures a safe step size)"}


# File loudness is a mastering fact, not a musical one: the game sets playback gain. These targets
# become mix notes (adjust the gain) instead of objections to the music.
MIX_ONLY = {"integrated_lufs", "sample_peak_dbfs"}


def slot_check(vals: dict, targets: dict) -> dict:
    out = {}
    for slot, spec in targets.get("slots", {}).items():
        misses, checked, skipped, mix = [], 0, [], []
        for feat, t in spec.get("targets", {}).items():
            if feat not in vals:
                skipped.append(feat)
                continue
            if feat in MIX_ONLY:
                x = vals[feat]
                if (t.get("min") is not None and x < t["min"]) or (t.get("max") is not None and x > t["max"]):
                    mix.append(f"{feat} {x} outside {t.get('min')}..{t.get('max')}: set the in-game gain, the music itself is fine")
                continue
            x = vals[feat]
            checked += 1
            if "allowed" in t and x not in t["allowed"]:
                misses.append({"feature": feat, "value": x, "allowed": t["allowed"], "why": t.get("why"), "evidence": t.get("evidence")})
            elif not isinstance(x, str):
                if t.get("min") is not None and x < t["min"]:
                    misses.append({"feature": feat, "value": x, "min": t["min"], "why": t.get("why"), "evidence": t.get("evidence")})
                if t.get("max") is not None and x > t["max"]:
                    misses.append({"feature": feat, "value": x, "max": t["max"], "why": t.get("why"), "evidence": t.get("evidence")})
        notes = []
        for rule in spec.get("rules") or []:
            cond = rule.get("if")
            if not cond:
                if rule.get("note"):
                    notes.append(rule["note"])
                continue
            if any(k not in vals for k in cond):
                continue                                   # e.g. slot_context: needs the caller to say
            if all(cond_ok(c, vals[k]) for k, c in cond.items()):
                misses.append({"rule": rule["objection"], "evidence": rule.get("evidence"), "source": rule.get("source")})
        out[slot] = {"checked": checked, "not_measured": skipped, "outside_band": misses, "mix_notes": mix, "notes": notes,
                     "verdict": "no measured objection" if not misses else f"{len(misses)} measured objection(s)"}
    return out


def read(tid: str) -> dict:
    f = json.loads((core.TRACKS / tid / "features.json").read_text(encoding="utf-8"))
    rules, targets = _load("cue_rules.json"), _load("slot_targets.json")
    if not rules:
        return {"status": "SKIP", "reason": "knowledge/cue_rules.json not written yet"}
    vals = feature_values(f)
    dims = dimension_scores(vals, rules)
    fired = apply_interactions(dims, vals, rules)
    conflict = cue_conflict(dims, vals, rules)
    v, a, t = (dims.get(k, {}).get("score") for k in ("valence", "arousal", "tension"))
    research = {"valence": v, "arousal": a, "tension": t}
    try:                                   # what ~10 everyday listeners would say (DEAM-trained, artist-held-out CV)
        from . import crowd as _crowd
        crowd_read = _crowd.predict(f)
    except Exception as e:                 # the research read stands without it
        crowd_read = {"error": repr(e)}
    # Headline arousal / valence = the crowd model when present. On 1,802 outside clips it tracked the crowd
    # at r 0.81 / 0.77 with whole artists held out; the rule engine reached 0.53 / 0.14. Tension has no crowd
    # rating, so it stays the research read. The rules remain the explanation (drivers) beside it.
    if crowd_read and "arousal" in crowd_read:
        v, a = crowd_read["valence"], crowd_read["arousal"]
    words = []
    if v is not None and a is not None:
        if abs(v) < 0.12:
            words = ["calm", "neutral"] if a < 0 else ["driving", "neutral"]
        else:
            words = WORDS[("+" if v >= 0 else "-", "+" if a >= 0 else "-", "hi" if (t or 0) > 0.15 else "lo")]
    if any(x["id"] == "fast_minor" for x in fired):
        words = ["bittersweet drive", "mixed"]
    conf = dict(rules.get("confidence_model", {}))
    if vals["key_confidence"] == "low":
        conf["valence"] = "low: the key estimate is unsure, so major vs minor is close to a coin flip"
    # Two energy readings, reported side by side (11/02/2026): acoustic ACTIVITY from the measured cues,
    # and LEARNED energy from the CLAP tag map. On 25 tracks one listener's energy ratings tracked the
    # learned tag (rho 0.63) far better than activity (0.35): listener "energy" holds more than note
    # activity (swelling drumless strings read intense). Neither is ground truth; show both.
    acoustic = [r for r in rules["rules"] if r["dimension"] == "arousal" and r.get("type") != "tag_map"]
    activity = dimension_scores(vals, {**rules, "rules": acoustic})["arousal"]["score"]
    clap_rule = next((r for r in rules["rules"] if r["feature"] == "clap_energy"), None)
    learned = _tag_map_score(clap_rule["levels"], "energy", vals["_tag_z"]) if clap_rule else None
    res = {"perceived": {"valence": v, "arousal": a, "tension": t, "words": words,
                         "headline": "crowd model" if crowd_read and "arousal" in crowd_read else "research rules",
                         "research": research, "activity": activity,
                         "learned_energy": None if learned is None else round(learned, 2), "crowd": crowd_read},
           "dimensions": {k: {kk: vv for kk, vv in d.items()} for k, d in dims.items()},
           "interactions": fired, "cue_conflict": conflict, "confidence": conf,
           "loop_risk": loop_risk(f, vals),
           "breathing_swell": breathing_swell(f),
           "slots": slot_check(vals, targets) if targets else {"status": "SKIP", "reason": "slot_targets.json not written yet"},
           "rules": "perceived emotion only; measurement can disqualify a slot, never elect one"}
    f["emotion"] = {"valence": v, "arousal": a, "tension": t, "words": words, "research": research,
                    "headline": res["perceived"]["headline"]}
    (core.TRACKS / tid / "features.json").write_text(json.dumps(f, indent=1), encoding="utf-8")
    return res
