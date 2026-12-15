import json, os, sys, bisect
import numpy as np
HOP = 220.0 / 22050.0
def run(W, surahs):
    plan = json.load(open(os.path.join(W, "plan.json")))
    poff = {int(k): v for k, v in plan["page_offsets"].items()}
    pages = plan["pages"]; gw = []
    for pg in pages:
        d = json.load(open(os.path.join(W, "asr_%03d.json" % pg)))
        for w in d["words"]: gw.append((w["start"] + poff[pg], w["end"] + poff[pg]))
    gw.sort(); st = [w[0] for w in gw]
    env = {pg: np.load(os.path.join(W, "env_%03d.npy" % pg)) for pg in pages}
    ns = {pg: int(np.load(os.path.join(W, "ns_%03d.npy" % pg))[0]) for pg in pages}
    med = {pg: float(np.median(env[pg])) for pg in pages}
    def loc(t):
        for pg in pages:
            if poff[pg] <= t < poff[pg] + ns[pg] / 22050.0: return pg, int((t - poff[pg]) / HOP)
        return pages[-1], int((t - poff[pages[-1]]) / HOP)
    out = []
    for s in surahs:
        d = json.load(open(os.path.join(W, "units_%s.json" % s)))
        for u in d["units"]:
            i = bisect.bisect_left(st, u["start"]); first = last = None
            while i < len(gw) and gw[i][0] < u["end"]:
                c = (gw[i][0] + gw[i][1]) / 2
                if u["start"] <= c < u["end"]:
                    if first is None: first = gw[i]
                    last = gw[i]
                i += 1
            if not first: continue
            pg, _ = loc(last[1]); thr = med[pg] - 9.0
            a = int((last[1] - poff[pg]) / HOP); b = int((u["end"] - poff[pg]) / HOP)
            seg = env[pg][a:b] if b > a else np.array([-100.0])
            lt = float((seg > thr).mean())
            pg2, _ = loc(u["start"]); thr2 = med[pg2] - 9.0
            a2 = int((u["start"] - poff[pg2]) / HOP); b2 = int((first[0] - poff[pg2]) / HOP)
            seg2 = env[pg2][a2:b2] if b2 > a2 else np.array([-100.0])
            lh = float((seg2 > thr2).mean())
            out.append({"key": u["key"], "tail": round(u["end"] - last[1], 2), "lt": round(lt, 2),
                        "head": round(first[0] - u["start"], 2), "lh": round(lh, 2)})
    return out
rows = run("work/build", "045,046,052,053,055,057,058".split(",")) + run("work/build2", "041,042".split(","))
print("units", len(rows))
sus = [r for r in rows if r["lt"] > 0.5 and r["tail"] > 1.0]
print("SUSPECT tail:", len(sus))
for r in sus: print("   %s tail=%.1fs loud=%.2f" % (r["key"], r["tail"], r["lt"]))
sus2 = [r for r in rows if r["lh"] > 0.5 and r["head"] > 1.0]
print("SUSPECT head:", len(sus2))
for r in sus2: print("   %s head=%.1fs loud=%.2f" % (r["key"], r["head"], r["lh"]))
print("max tail %.1fs max head %.1fs" % (max(r["tail"] for r in rows), max(r["head"] for r in rows)))
