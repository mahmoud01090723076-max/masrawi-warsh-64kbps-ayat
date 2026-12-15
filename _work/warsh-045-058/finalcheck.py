import json, os, sys, bisect, glob
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
from pipe import align
W = "/downloads/warsh/work/build"
plan = json.load(open(os.path.join(W, "plan.json")))
q = Quran()
poff = {int(k): v for k, v in plan["page_offsets"].items()}
gw = []
for pg in plan["pages"]:
    d = json.load(open(os.path.join(W, "asr_%03d.json" % pg)))
    for w in d["words"]:
        gw.append((w["start"] + poff[pg], w["end"] + poff[pg], w["norm"], w["text"]))
gw.sort(); starts = [w[0] for w in gw]
def words_in(a, b):
    i = bisect.bisect_left(starts, a); out = []
    while i < len(gw) and gw[i][0] < b:
        c = (gw[i][0] + gw[i][1]) / 2
        if a <= c < b: out.append(gw[i])
        i += 1
    return out
k2i = {q.ayah_key(i): i for i in range(q.nayahs)}
BASM = [norm_ar(x) for x in "بسم الله الرحمن الرحيم".split()]
rows = []
for f in sorted(glob.glob(os.path.join(W, "units_*.json"))):
    d = json.load(open(f))
    for u in d["units"]:
        got = [w[2] for w in words_in(u["start"], u["end"])]
        exp = BASM if u["kind"] == "basmalah" else [norm_ar(w) for w in q.ayah_words(k2i[u["key"]])]
        prs = align(exp, got); used = {g for _, g in prs}
        extras = [(k, got[k]) for k in range(len(got)) if k not in used]
        i = k2i.get(u["key"])
        prev_t = [norm_ar(w) for w in q.ayah_words(i - 1)][-3:] if i else []
        next_t = [norm_ar(w) for w in q.ayah_words(i + 1)][:3] if i is not None and i + 1 < q.nayahs else []
        lp = [w for k, w in extras if k <= 1 and w in prev_t]
        ln = [w for k, w in extras if k >= len(got) - 2 and w in next_t]
        rows.append({"key": u["key"], "kind": u["kind"], "rec": round(len(prs) / max(1, len(exp)), 3),
                     "ne": len(exp), "ng": len(got), "dur": round(u["end"] - u["start"], 2),
                     "leak_prev": lp, "leak_next": ln, "extras": [w for _, w in extras][:6]})
json.dump(rows, open(os.path.join(W, "finalcheck.json"), "w"), ensure_ascii=False, indent=1)
by = {}
for r in rows:
    s = r["key"][:3]; b = by.setdefault(s, {"n": 0, "sum": 0.0, "leak": 0, "low": 0, "min": 1.0, "dur": 0.0})
    b["n"] += 1; b["sum"] += r["rec"]; b["dur"] += r["dur"]; b["min"] = min(b["min"], r["rec"])
    if r["leak_prev"] or r["leak_next"]: b["leak"] += 1
    if r["rec"] < 0.6: b["low"] += 1
for s in sorted(by):
    b = by[s]
    print("%s files=%3d meanrec=%.3f minrec=%.2f lowrec=%d leaks=%d dur=%.1fs" % (
        s, b["n"], b["sum"] / b["n"], b["min"], b["low"], b["leak"], b["dur"]))
print("\nleaks:")
for r in rows:
    if r["leak_prev"] or r["leak_next"]:
        print("  ", r["key"], "prev", r["leak_prev"], "next", r["leak_next"], "dur", r["dur"])
print("\nworst recall:")
for r in sorted(rows, key=lambda x: x["rec"])[:12]:
    print("  %-8s rec=%.2f exp=%d got=%d dur=%.2f extras=%s" % (r["key"], r["rec"], r["ne"], r["ng"], r["dur"], r["extras"]))
