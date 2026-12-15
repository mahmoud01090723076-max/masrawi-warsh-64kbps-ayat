import json, os, sys, bisect
import numpy as np
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
HOP = 220.0 / 22050.0
q = Quran(); k2i = {q.ayah_key(i): i for i in range(q.nayahs)}
BASM = [norm_ar(x) for x in "بسم الله الرحمن الرحيم".split()]
def exp_words(u):
    if u["kind"] == "basmalah": return BASM
    return [norm_ar(w) for w in q.ayah_words(k2i[u["key"]])]
def run(W, surahs, min_gap=2.0):
    plan = json.load(open(os.path.join(W, "plan.json")))
    poff = {int(k): v for k, v in plan["page_offsets"].items()}
    pages = plan["pages"]; gw = []
    for pg in pages:
        d = json.load(open(os.path.join(W, "asr_%03d.json" % pg)))
        for w in d["words"]: gw.append((w["start"] + poff[pg], w["end"] + poff[pg], w["norm"]))
    gw.sort(); st = [w[0] for w in gw]; susp = []
    for s in surahs:
        d = json.load(open(os.path.join(W, "units_%s.json" % s))); us = d["units"]
        for i in range(len(us) - 1):
            a, b = us[i], us[i + 1]
            ia = bisect.bisect_left(st, a["start"]); last = None
            while ia < len(gw) and gw[ia][0] < a["end"]:
                if (gw[ia][0] + gw[ia][1]) / 2 < a["end"]: last = gw[ia]
                ia += 1
            ib = bisect.bisect_left(st, b["start"]); first = None
            while ib < len(gw) and gw[ib][0] < b["end"]:
                if (gw[ib][0] + gw[ib][1]) / 2 >= b["start"]: first = gw[ib]; break
                ib += 1
            if not last or not first: continue
            gap = first[0] - last[1]
            if gap < min_gap: continue
            ea, eb = exp_words(a), exp_words(b)
            tail_ok = bool(ea) and last[2] == ea[-1]
            head_ok = bool(eb) and first[2] == eb[0]
            if tail_ok and head_ok: continue
            susp.append((a["key"], b["key"], round(gap, 2), last[2], ea[-1] if ea else "", first[2], eb[0] if eb else ""))
    print("suspect boundaries: %d" % len(susp))
    for r in susp:
        print("  %s->%s gap=%5.1fs lastASR=%s expLast=%s | firstASR=%s expFirst=%s" % r)
    return susp
if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2].split(","))
