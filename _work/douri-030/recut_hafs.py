"""Cut a riwaya's surah on HAFS ayah boundaries: map the hafs ayah starts onto the riwaya's
own word indices by aligning the two word sequences, then align the riwaya words to the
cached page ASR and place the cuts at pause centres.

usage: recut_hafs.py <text.json> <surah> <page_dir> <work> <plan_out>
"""
import json, os, subprocess, sys, bisect
import numpy as np
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import norm_ar
from pipe import align, gap_cut, HOP
import importlib.util
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
SR = 22050
BASM = [norm_ar(x) for x in "بسم الله الرحمن الرحيم".split()]

def surah_words(d, s):
    S, A, W = d['surah_starts'], d['ayah_starts'], d['words']
    w0, w1 = S[s - 1], S[s]
    ay = [i for i in range(len(A)) if A[i] >= w0 and A[i] < w1]
    return w0, w1, ay, W

def main():
    textf, surah, pagedir, work, planout = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
    d = json.load(open(textf))
    h = json.load(open('/tmp/hafs.json'))
    w0, w1, ay, W = surah_words(d, surah)
    h0, h1, hay, HW = surah_words(h, surah)
    dw = [norm_ar(x) for x in W[w0:w1]]
    hw = [norm_ar(x) for x in HW[h0:h1]]
    # map hafs word index -> douri word index
    prs = align(hw, dw, gap=-0.9, thresh=0.55)
    h2d = {e: a for e, a in prs}
    print("hafs words %d douri words %d matched %d" % (len(hw), len(dw), len(prs)))
    # hafs ayah starts (index within the surah's word list)
    hstarts = [h['ayah_starts'][i] - h0 for i in hay]
    d_bounds = []
    for k, hs in enumerate(hstarts):
        dmap = h2d.get(hs)
        if dmap is None:
            dmap = next((h2d.get(hs + d) for d in (1, -1, 2, -2, 3, -3) if h2d.get(hs + d) is not None), None)
        if dmap is None:
            raise RuntimeError("cannot map hafs ayah start %d" % hs)
        d_bounds.append(dmap)
    d_bounds.append(len(dw))
    print("mapped %d hafs ayah starts onto douri words" % (len(d_bounds) - 1))
    # page offsets
    P = d['page_starts']
    p0 = bisect.bisect_right(P, w0)
    p1 = bisect.bisect_right(P, w1 - 1)
    pages = list(range(p0, p1 + 1))
    off, tot = {}, 0
    for p in pages:
        f = os.path.join(pagedir, "Page_%03d.mp3" % p)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                    "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip())
        off[p] = tot
        tot += dur
    gw = []
    for p in pages:
        ws = json.load(open(os.path.join(work, "asr_%03d.json" % p)))
        for w in ws:
            gw.append({"start": w["start"] + off[p], "end": w["end"] + off[p], "norm": w["norm"]})
    gw.sort(key=lambda x: x["start"])
    # expected = basmalah + douri words of the surah, owner = hafs ayah index
    exp, owner = [], []
    exp += BASM; owner += [("basmalah", -1)] * 4
    for k in range(len(d_bounds) - 1):
        for j in range(d_bounds[k], d_bounds[k + 1]):
            exp.append(dw[j]); owner.append(("ayah", k))
    pairs = align(exp, [w["norm"] for w in gw])
    matched = {}
    for e, a in pairs:
        matched.setdefault(owner[e], []).append(a)
    seq = [("basmalah", -1)] + [("ayah", k) for k in range(len(d_bounds) - 1)]
    units = []
    for o in seq:
        m = sorted(matched.get(o, []))
        units.append({"kind": o[0], "k": o[1], "i0": m[0] if m else None, "i1": m[-1] if m else None, "cov": len(m)})
    miss = [u for u in units if u["i0"] is None]
    print("units %d, without words %d" % (len(units), len(miss)))
    for k, u in enumerate(units):
        if u["i0"] is not None:
            continue
        prev = next((units[j] for j in range(k - 1, -1, -1) if units[j]["i1"] is not None), None)
        nxt = next((units[j] for j in range(k + 1, len(units)) if units[j]["i0"] is not None), None)
        if prev and nxt and nxt["i0"] > prev["i1"] + 1:
            u["i0"], u["i1"] = prev["i1"] + 1, nxt["i0"] - 1
        elif nxt:
            u["i0"] = u["i1"] = max(0, nxt["i0"] - 1)
        elif prev:
            u["i0"] = u["i1"] = prev["i1"] + 1
    # envelope
    envs, nstart, total = {}, {}, 0
    for p in pages:
        x = fs.decode(os.path.join(pagedir, "Page_%03d.mp3" % p))
        e, hop = fs.env_of(x)
        envs[p] = e; nstart[p] = total; total += len(x)
        del x
    env = np.full(int(total / HOP) + 3, -100.0, dtype=np.float32)
    med = {}
    for p in pages:
        env[(nstart[p] + np.arange(len(envs[p])) * HOP) // HOP] = envs[p]
        med[p] = float(np.median(envs[p]))
    hop = HOP / SR
    def med_at(t):
        s = int(t * SR); best = pages[0]
        for p in pages:
            if nstart[p] <= s: best = p
            else: break
        return med[best]
    first_t = gw[units[0]["i0"]]["start"]
    cut0, _ = gap_cut(env, hop, max(0.0, first_t - 3.0), first_t + 0.05, first_t - 0.3)
    cuts = [max(0.0, cut0)]
    cont = []
    for k in range(1, len(units)):
        b0 = gw[units[k]["i0"]]["start"]
        ta = gw[units[k - 1]["i1"]]["end"]
        c, is_c = gap_cut(env, hop, ta, b0, med_at(b0))
        cuts.append(c)
        if is_c:
            cont.append({"before": "%03d%03d" % (surah, k), "t": round(c, 2)})
    cuts.append(total / SR)
    for k in range(1, len(cuts)):
        if cuts[k] <= cuts[k - 1]:
            cuts[k] = cuts[k - 1] + 0.05
    plan = []
    for k, u in enumerate(units):
        key = "%03d000" % surah if u["kind"] == "basmalah" else "%03d%03d" % (surah, u["k"] + 1)
        plan.append({"key": key, "kind": u["kind"], "start": round(cuts[k], 3), "end": round(cuts[k + 1], 3), "cov": u["cov"]})
    json.dump({"surah": surah, "pages": pages, "total": round(total / SR, 2), "continuous": cont, "units": plan},
              open(planout, "w"), ensure_ascii=False, indent=1)
    print("plan: %d units, %d continuous, %.2fs" % (len(plan), len(cont), total / SR))
    for u in plan[:4] + plan[-2:]:
        print("  ", u)

if __name__ == "__main__":
    main()
