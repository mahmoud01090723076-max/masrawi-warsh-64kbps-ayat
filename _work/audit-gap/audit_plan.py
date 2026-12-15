import json, os, sys, bisect, difflib
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
q = Quran(); k2i = {q.ayah_key(i): i for i in range(q.nayahs)}
BASM = [norm_ar(x) for x in "بسم الله الرحمن الرحيم".split()]
def expw(u):
    return BASM if u["kind"] == "basmalah" else [norm_ar(w) for w in q.ayah_words(k2i[u["key"]])]
def sim(a, b): return difflib.SequenceMatcher(None, a, b).ratio()
plan = json.load(open(sys.argv[1])); asrd = sys.argv[2]
skip = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else set()
poff = {int(k): v for k, v in plan["page_offsets"].items()}
gw = []
for pg in plan["pages"]:
    p = os.path.join(asrd, "asr_%03d.json" % pg)
    if not os.path.exists(p): continue
    d = json.load(open(p))
    for w in d["words"]: gw.append((w["start"] + poff[pg], w["end"] + poff[pg], w["norm"]))
gw.sort(); st = [w[0] for w in gw]
print("asr words", len(gw))
rows = []
for a, b in zip(plan["units"], plan["units"][1:]):
    if a["key"][:3] in skip: continue
    i = bisect.bisect_left(st, a["start"]); last = None
    while i < len(gw) and gw[i][0] < a["end"]:
        if (gw[i][0] + gw[i][1]) / 2 < a["end"]: last = gw[i]
        i += 1
    i = bisect.bisect_left(st, b["start"]); first = None
    while i < len(gw) and gw[i][0] < b["end"]:
        if (gw[i][0] + gw[i][1]) / 2 >= b["start"]: first = gw[i]; break
        i += 1
    if not last or not first: continue
    gap = first[0] - last[1]
    if gap < 2.0: continue
    ea, eb = expw(a), expw(b)
    tok = bool(ea) and sim(last[2], ea[-1]) > 0.75
    hok = bool(eb) and sim(first[2], eb[0]) > 0.75
    rows.append({"a": a["key"], "b": b["key"], "gap": round(gap, 2), "cut": round(a["end"], 2),
                 "last": last[2], "expLast": ea[-1] if ea else "", "first": first[2],
                 "expFirst": eb[0] if eb else "", "tail_ok": tok, "head_ok": hok,
                 "suspect": not (tok and hok)})
json.dump(rows, open("/tmp/plan_audit.json", "w"), ensure_ascii=False, indent=1)
print("boundaries gap>=2s:", len(rows), " suspect:", sum(1 for r in rows if r["suspect"]))
for r in rows:
    if r["suspect"]:
        print("  %s->%s gap=%5.1f cut=%.1f lastASR=%s exp=%s | firstASR=%s exp=%s tail_ok=%s head_ok=%s" % (
            r["a"], r["b"], r["gap"], r["cut"], r["last"], r["expLast"], r["first"], r["expFirst"], r["tail_ok"], r["head_ok"]))
