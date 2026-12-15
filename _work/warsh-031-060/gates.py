"""Acceptance gates for a set of encoded surah files."""
import argparse, json, os, subprocess, sys
import numpy as np

SR = 22050
HOP = 220


def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(sr),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).copy()


def rms_db(x):
    if len(x) == 0:
        return -120.0
    m = x.mean(axis=1).astype(np.float64) / 32768.0
    return 20 * np.log10(max(np.sqrt((m ** 2).mean()), 1e-9))


def corr(a, b):
    a = a.mean(axis=1).astype(np.float64); b = b.mean(axis=1).astype(np.float64)
    n = min(len(a), len(b))
    if n < 100:
        return 0.0
    a = a[:n] - a[:n].mean(); b = b[:n] - b[:n].mean()
    d = np.sqrt((a ** 2).sum() * (b ** 2).sum())
    return float((a * b).sum() / d) if d > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--hafs", default="/tmp/w/hafs.json")
    ap.add_argument("--surahs", required=True)
    ap.add_argument("--page-dir", default="/downloads/wpages")
    ap.add_argument("--skip-audio", action="store_true")
    args = ap.parse_args()
    surahs = [int(x) for x in args.surahs.split(",")]
    h = json.load(open(args.hafs))
    plan = json.load(open(args.plan))
    man = {f["key"]: f for f in json.load(open(args.manifest))["files"]}
    pages = [int(x) for x in plan["pages"]]
    poff = {int(k): float(v) for k, v in plan["page_offsets"].items()}
    units = [u for u in plan["units"] if u.get("key")]
    by_key = {u["key"]: u for u in units}
    cont = {(c["after"], c["before"]) for c in plan["continuous_cuts"]}
    report = {"surahs": {}, "fail": []}
    page_cache = {}

    def page_audio(p):
        if p not in page_cache:
            if len(page_cache) >= 2:
                page_cache.pop(next(iter(page_cache)))
            page_cache[p] = decode(os.path.join(args.page_dir, "Page_%03d.mp3" % p))
        return page_cache[p]

    for s in surahs:
        n = h["surahs"][s - 1]["ayah_count"]
        exp = {"%03d000" % s} | {"%03d%03d" % (s, i) for i in range(1, n + 1)}
        present = {k for k in exp if os.path.exists(os.path.join(args.dir, k + ".mp3"))}
        extra = [k for k in by_key if k.startswith("%03d" % s) and k not in exp]
        r = {"expected": len(exp), "present": len(present), "missing": sorted(exp - present),
             "extra": extra}
        r["zero_byte"] = [k for k in present if os.path.getsize(os.path.join(args.dir, k + ".mp3")) == 0]
        us = [by_key[k] for k in sorted(exp) if k in by_key]
        span = us[-1]["end"] - us[0]["start"]
        mp3sum = sum(man[k]["mp3_dur"] for k in present if k in man)
        tol = 0.026 * len(present) + 0.02
        r["span"] = round(span, 3); r["mp3_sum"] = round(mp3sum, 3)
        r["sum_diff"] = round(mp3sum - span, 3); r["sum_tol"] = round(tol, 3)
        r["sum_ok"] = abs(mp3sum - span) <= tol
        gaps = []
        for a, b in zip(us, us[1:]):
            if abs(b["start"] - a["end"]) > 0.02:
                gaps.append((a["key"], b["key"], round(b["start"] - a["end"], 4)))
        r["tiling_gaps"] = gaps
        nxt = "%03d000" % (s + 1)
        if nxt in by_key:
            r["next_start"] = by_key[nxt]["start"]
            r["last_end"] = us[-1]["end"]
            r["next_gap"] = round(by_key[nxt]["start"] - us[-1]["end"], 4)
        else:
            r["next_start"] = None
            r["next_gap"] = None
        keys = [k for k in sorted(exp) if k in present]
        worst = []
        loud = []
        for a, b in zip(keys, keys[1:]):
            if not args.skip_audio:
                xa = decode(os.path.join(args.dir, a + ".mp3"))[-int(1.5 * SR):]
                xb = decode(os.path.join(args.dir, b + ".mp3"))[:int(1.5 * SR)]
                c = corr(xa, xb)
                if c > 0.5:
                    worst.append((a, b, round(c, 3)))
                t = by_key[b]["start"]
                if (a, b) not in cont:
                    p = max([p for p in pages if poff[p] <= t], default=pages[0])
                    x = page_audio(p)
                    m1 = x.mean(axis=1).astype(np.float64) / 32768.0
                    n = len(m1) // HOP
                    e = 20 * np.log10(np.maximum(np.sqrt((m1[:n * HOP].reshape(n, HOP) ** 2).mean(axis=1)), 1e-9))
                    i0 = int((t - poff[p]) * SR) // HOP
                    med = float(np.median(e))
                    if i0 < len(e) and e[i0] > med - 9:
                        loud.append((a, b, round(float(e[i0]), 1), round(med, 1)))
        r["high_sim"] = worst
        r["loud_cuts"] = loud[:10]
        r["continuous_cuts"] = sum(1 for a, b in zip(keys, keys[1:]) if (a, b) in cont)
        r["clipped"] = [k for k in present if man.get(k, {}).get("clip", 0) > 0]
        r["lufs_out"] = [k for k in present if abs(man.get(k, {}).get("lufs", -19) + 19) > 0.15]
        r["tp_high"] = [k for k in present if man.get(k, {}).get("tp", -99) > -1.1]
        ok = (not r["missing"] and not r["extra"] and not r["zero_byte"] and r["sum_ok"]
              and not r["tiling_gaps"] and not r["high_sim"] and not loud and not r["clipped"]
              and not r["lufs_out"] and not r["tp_high"]
              and (r["next_gap"] is None or abs(r["next_gap"]) <= 0.02))
        r["PASS"] = ok
        report["surahs"][s] = r
        if not ok:
            report["fail"].append(s)
        print(("PASS " if ok else "FAIL ") + "%03d exp=%d present=%d sum_diff=%+.3f/%.3f "
              "gaps=%d sim=%d loud=%d cont=%d clip=%d next_gap=%s" % (
                  s, r["expected"], r["present"], r["sum_diff"], r["sum_tol"], len(r["tiling_gaps"]),
                  len(r["high_sim"]), len(r["loud_cuts"]), r["continuous_cuts"], len(r["clipped"]),
                  r["next_gap"]), flush=True)
        if not ok:
            print(json.dumps(r, ensure_ascii=False)[:1500])
    json.dump(report, open("/tmp/build/gates_%s.json" % args.surahs.replace(",", "_"), "w"),
              ensure_ascii=False, indent=1)
    print("FAILING:", report["fail"])
    sys.exit(1 if report["fail"] else 0)


if __name__ == "__main__":
    main()
