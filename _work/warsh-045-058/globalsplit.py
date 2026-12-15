"""Re-derive per-ayah units for a set of surahs by a single DP of the surah's whole
expected text against the concatenated page ASR, then cut at pause centres.

Writes /downloads/warsh/work/build/units_<surah>.json for each surah.
"""
import json, os, sys, bisect
import numpy as np
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
from pipe import align, gap_cut, HOP, SR

W = "/downloads/warsh/work/build"
plan = json.load(open(os.path.join(W, "plan.json")))
q = Quran()
poff = {int(k): v for k, v in plan["page_offsets"].items()}
pages = plan["pages"]

# global asr words and global envelope
gw = []
for pg in pages:
    d = json.load(open(os.path.join(W, "asr_%03d.json" % pg)))
    for w in d["words"]:
        gw.append({"start": w["start"] + poff[pg], "end": w["end"] + poff[pg],
                   "text": w["text"], "norm": w["norm"]})
gw.sort(key=lambda w: w["start"])
nstart, total = {}, 0
envs = {}
for pg in pages:
    e = np.load(os.path.join(W, "env_%03d.npy" % pg))
    ns = int(np.load(os.path.join(W, "ns_%03d.npy" % pg))[0])
    nstart[pg] = total
    total += ns
    envs[pg] = e
env = np.full(total // HOP + 3, -100.0, dtype=np.float32)
med = {}
for pg in pages:
    e = envs[pg]
    env[(nstart[pg] + np.arange(len(e)) * HOP) // HOP] = e
    med[pg] = float(np.median(e))
hop = HOP / SR

def page_of(t):
    s = int(t * SR)
    best = pages[0]
    for pg in pages:
        if nstart[pg] <= s:
            best = pg
        else:
            break
    return best

def med_around(t):
    pg = page_of(t)
    return med[pg]

k2i = {q.ayah_key(i): i for i in range(q.nayahs)}
BASM = [norm_ar(x) for x in "بسم الله الرحمن الرحيم".split()]

def do_surah(s):
    us = [u for u in plan["units"] if (u["key"] or "")[:3] == "%03d" % s]
    t0, t1 = us[0]["start"], us[-1]["end"]
    # ASR words inside the span
    sub = [w for w in gw if t0 - 0.05 <= w["start"] < t1]
    exp, owner = [], []
    if s not in (1, 9):
        exp += BASM
        owner += [("basmalah", None)] * 4
    for ai in q.ayahs_of_surah(s):
        for w in q.ayah_words(ai):
            exp.append(norm_ar(w))
            owner.append(("ayah", q.ayah_key(ai)))
    got = [w["norm"] for w in sub]
    pairs = align(exp, got)
    matched = {}
    for e, a in pairs:
        matched.setdefault(owner[e], []).append(a)
    seq = [("basmalah", None)] if s not in (1, 9) else []
    seq += [("ayah", q.ayah_key(ai)) for ai in q.ayahs_of_surah(s)]
    units, missing = [], []
    for o in seq:
        m = sorted(matched.get(o, []))
        if m:
            units.append({"kind": o[0], "key": "%03d000" % s if o[0] == "basmalah" else o[1],
                          "i0": m[0], "i1": m[-1], "cov": [len(m), exp.count(o) if o[0]=="basmalah" else len(q.ayah_words(k2i[o[1]]))]})
        else:
            missing.append(o)
            units.append({"kind": o[0], "key": "%03d000" % s if o[0] == "basmalah" else o[1],
                          "i0": None, "i1": None, "cov": [0, 0]})
    # fill missing units' word range from the neighbour gap
    for k, u in enumerate(units):
        if u["i0"] is not None:
            continue
        prev = next((units[j] for j in range(k - 1, -1, -1) if units[j]["i1"] is not None), None)
        nxt = next((units[j] for j in range(k + 1, len(units)) if units[j]["i0"] is not None), None)
        if prev and nxt and nxt["i0"] > prev["i1"] + 1:
            a, b = prev["i1"] + 1, nxt["i0"] - 1
            mid = (a + b) // 2
            u["i0"], u["i1"] = a, b
            u["interp"] = True
        elif nxt is not None:
            u["i0"] = u["i1"] = nxt["i0"] - 1
            u["interp"] = True
        elif prev is not None:
            u["i0"] = u["i1"] = prev["i1"] + 1
            u["interp"] = True
        else:
            raise RuntimeError("no anchor for %s" % u["key"])
    cuts = [t0]
    cont = []
    for k in range(1, len(units)):
        b0 = sub[units[k]["i0"]]["start"]
        ta = sub[units[k - 1]["i1"]]["end"]
        c, is_c = gap_cut(env, hop, ta, b0, med_around(b0))
        cuts.append(c)
        if is_c:
            cont.append({"after": units[k - 1]["key"], "before": units[k]["key"], "t": round(c, 3)})
    cuts.append(t1)
    for k in range(1, len(cuts)):
        if cuts[k] <= cuts[k - 1]:
            cuts[k] = cuts[k - 1] + 0.05
    out = []
    for k, u in enumerate(units):
        rec = {"key": u["key"], "kind": u["kind"], "start": round(cuts[k], 4), "end": round(cuts[k + 1], 4),
               "cov": u["cov"]}
        if u.get("interp"):
            rec["interp"] = True
        if u["kind"] == "ayah":
            ai = k2i[u["key"]]
            rec["ayah"] = u["key"]
            rec["expected"] = q.ayah_text(ai)
        out.append(rec)
    json.dump({"surah": s, "span": [t0, t1], "continuous": cont, "units": out},
              open(os.path.join(W, "units_%03d.json" % s), "w"), ensure_ascii=False, indent=1)
    # compare with plan
    pu = {u["key"]: u for u in us}
    dmax, dwhere = 0.0, None
    for r in out[:-1]:
        if r["key"] in pu:
            d = abs(pu[r["key"]]["end"] - r["end"])
            if d > dmax:
                dmax, dwhere = d, r["key"]
    print("surah %03d units=%d missing=%d cont=%d maxdelta=%.2fs at %s" % (
        s, len(out), len(missing), len(cont), dmax, dwhere))
    for m in missing:
        print("   MISSING WORDS:", m)
    return out

if __name__ == "__main__":
    for s in [int(x) for x in sys.argv[1].split(",")]:
        do_surah(s)
