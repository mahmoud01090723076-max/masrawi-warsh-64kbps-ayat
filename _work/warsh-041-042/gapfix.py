"""For boundaries whose ASR gap contains untranscribed speech, re-place the cut at the
first quiet run after the previous unit's last word."""
import json, os, sys, bisect
import numpy as np
HOP = 220.0 / 22050.0

def load(W, pg):
    plan = json.load(open(os.path.join(W, "plan.json")))
    e = np.load(os.path.join(W, "env_%03d.npy" % pg))
    ns = int(np.load(os.path.join(W, "ns_%03d.npy" % pg))[0])
    return plan, e, ns, float(np.median(e))

def audit(W, surahs, min_gap=3.0):
    plan = json.load(open(os.path.join(W, "plan.json")))
    poff = {int(k): v for k, v in plan["page_offsets"].items()}
    pages = plan["pages"]
    gw = []
    for pg in pages:
        d = json.load(open(os.path.join(W, "asr_%03d.json" % pg)))
        for w in d["words"]:
            gw.append((w["start"] + poff[pg], w["end"] + poff[pg]))
    gw.sort(); st = [w[0] for w in gw]
    cache = {}
    rows = []
    for s in surahs:
        d = json.load(open(os.path.join(W, "units_%s.json" % s)))
        us = d["units"]
        for a, b in zip(us, us[1:]):
            ia = bisect.bisect_left(st, a["start"]); last = None
            while ia < len(gw) and gw[ia][0] < a["end"]:
                if (gw[ia][0] + gw[ia][1]) / 2 < a["end"]: last = gw[ia]
                ia += 1
            ib = bisect.bisect_left(st, b["start"]); first = None
            while ib < len(gw) and gw[ib][0] < b["end"]:
                if (gw[ib][0] + gw[ib][1]) / 2 >= b["start"]: first = gw[ib]; break
                ib += 1
            if not last or not first: continue
            ta, tb = last[1], first[0]
            if tb - ta < min_gap: continue
            pg = None
            for p in pages:
                if poff[p] <= ta < poff[p] + (int(np.load(os.path.join(W, "ns_%03d.npy" % p))[0]) / 22050.0):
                    pg = p; break
            if pg is None: continue
            if pg not in cache:
                _, e, ns, med = load(W, pg)
                cache[pg] = (e, med)
            e, med = cache[pg]
            thr = med - 9.0
            i0 = max(0, int((ta - poff[pg]) / HOP)); i1 = min(len(e), int((tb - poff[pg]) / HOP))
            seg = e[i0:i1]
            loud = float((seg > thr).mean()) if len(seg) else 0.0
            # new cut: first quiet run (>=80ms) after ta, within 3s
            j0 = i0; j1 = min(len(e), int((ta + 3.0 - poff[pg]) / HOP))
            w = e[j0:j1]; newc = None
            k = 0
            while k < len(w):
                if w[k] < thr:
                    m = k
                    while m < len(w) and w[m] < thr: m += 1
                    if (m - k) * HOP >= 0.08:
                        newc = poff[pg] + (j0 + (k + m) / 2.0) * HOP
                        break
                    k = m
                else:
                    k += 1
            if newc is None:
                newc = poff[pg] + (j0 + int(w.argmin())) * HOP
            rows.append({"a": a["key"], "b": b["key"], "ta": round(ta, 2), "tb": round(tb, 2),
                         "gap": round(tb - ta, 2), "loud": round(loud, 2), "page": pg,
                         "old_cut": round(a["end"], 3), "new_cut": round(newc, 3)})
    return rows

if __name__ == "__main__":
    W = sys.argv[1]; surahs = sys.argv[2].split(","); apply = len(sys.argv) > 3 and sys.argv[3] == "apply"
    rows = audit(W, surahs)
    for r in rows:
        flag = "SUSPECT" if r["loud"] > 0.30 else "quiet"
        print("%-8s %s->%s gap=%5.1fs loud=%.2f p%d cut %.2f -> %.2f %s" % (
            flag, r["a"], r["b"], r["gap"], r["loud"], r["page"], r["old_cut"], r["new_cut"],
            "MOVED" if abs(r["new_cut"] - r["old_cut"]) > 0.05 else ""))
    if apply:
        bys = {}
        for r in rows:
            if r["loud"] > 0.30:
                bys.setdefault(r["a"][:3], []).append(r)
        for s, rs in bys.items():
            p = os.path.join(W, "units_%s.json" % s)
            d = json.load(open(p)); idx = {u["key"]: i for i, u in enumerate(d["units"])}
            for r in rs:
                i = idx[r["a"]]
                d["units"][i]["end"] = r["new_cut"]
                d["units"][i + 1]["start"] = r["new_cut"]
                d["units"][i]["gapfix"] = "untranscribed speech in ASR gap; cut at first quiet run after last word"
            json.dump(d, open(p, "w"), ensure_ascii=False, indent=1)
            print("applied %d fixes to %s" % (len(rs), p))
