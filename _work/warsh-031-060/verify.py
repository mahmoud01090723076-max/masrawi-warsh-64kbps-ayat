"""Verify cut files against the Qalun text.

  python3 verify.py --manifest ./out/manifest.json --dir ./out

Per file: recall (matched / expected words), extra words, and a classification:
  pass           recall >= 0.8 and no leak
  cut_defect     an extra word sits at the file edge (first/last 3 words) and is
                 the neighbouring ayah's edge word -> the cut is misplaced
  transcription  recall < 0.8 or extras that are not a leak (ASR hears the words
                 differently, e.g. disjoint letters read as letter names)

Files longer than 30 s are transcribed in two halves: whisper's window drops
words past ~30 s, which shows up as a false low recall.
"""
import argparse, json, os, subprocess, sys
import numpy as np

sys.path.insert(0, "/downloads/warsh/pipe")
from pipe import asr_words, align, decode, SR
from qdata import norm_ar, Quran

def write_wav(path, x, sr=SR):
    import wave
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    w = wave.open(path, "wb")
    w.setnchannels(x.shape[1])
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(x.astype(np.int16).tobytes())
    w.close()


BASM = "بِسۡمِ ٱللَّهِ ٱلرَّحۡمَٰنِ ٱلرَّحِيمِ"


def toks(s):
    return [norm_ar(t) for t in s.split() if norm_ar(t)]


def words_of(mp3, key, dur, cache_dir):
    cp = os.path.join(cache_dir, key + ".json")
    if os.path.exists(cp):
        d = json.load(open(cp))
        return d["words"], d["duration"]
    HALL = {"اشتركوا", "القناة", "اشترك"}
    if dur <= 30.0:
        a = asr_words(mp3, cache=cp)
        return [w for w in a["words"] if w["norm"] not in HALL], a["duration"]
    # long file: 27 s windows stepping 25 s (2 s overlap). Each window keeps only
    # words whose centre is >= 1 s inside its own edge, so the keep ranges tile
    # the file with no gap and no duplicate.
    x = decode(mp3)
    total = len(x) / SR
    out, s0 = [], 0.0
    while s0 < total - 0.05:
        e0 = min(total, s0 + 27.0)
        seg = x[int(s0 * SR):int(e0 * SR)]
        wp = "/tmp/vh_%s_%d.wav" % (key, int(s0 * 1000))
        write_wav(wp, seg)
        a = asr_words(wp, cache=None)
        os.remove(wp)
        lo = s0 + (0.0 if s0 == 0.0 else 1.0)
        hi = (total + 1.0) if e0 >= total - 0.05 else e0 - 1.0
        for w in a["words"]:
            c = (w["start"] + w["end"]) / 2 + s0
            if lo <= c < hi and w["norm"] not in HALL:
                out.append({"start": w["start"] + s0, "end": w["end"] + s0,
                            "text": w["text"], "norm": w["norm"]})
        s0 += 25.0
    res = {"path": mp3, "duration": total, "words": out, "windows": True}
    json.dump(res, open(cp, "w"), ensure_ascii=False)
    return out, res["duration"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--cache", default="/tmp/ver")
    args = ap.parse_args()
    os.makedirs(args.cache, exist_ok=True)
    man = json.load(open(args.manifest))
    q = Quran()
    key2i = {q.ayah_key(i): i for i in range(q.nayahs)}
    rows = []
    for f in man["files"]:
        key = f["key"]
        mp3 = os.path.join(args.dir, key + ".mp3")
        if not os.path.exists(mp3) or os.path.getsize(mp3) == 0:
            rows.append({"key": key, "kind": "missing"})
            continue
        exp = BASM if f["kind"] == "basmalah" else f["expected"]
        ws, adur = words_of(mp3, key, f.get("mp3_dur") or f["dur"], args.cache)
        got = [w["norm"] for w in ws]
        t = toks(exp)
        pairs = align(t, got)
        used = {g for _, g in pairs}
        extras = [(k, got[k]) for k in range(len(got)) if k not in used]
        i = key2i.get(key)
        prev_t = toks(q.ayah_text(i - 1))[-3:] if i else []
        next_t = toks(q.ayah_text(i + 1))[:3] if i is not None and i + 1 < q.nayahs else []
        leak_prev = [w for k, w in extras if k <= 2 and w in prev_t]
        leak_next = [w for k, w in extras if k >= len(got) - 3 and w in next_t]
        recall = round(len(pairs) / max(1, len(t)), 3)
        kind = "pass" if (recall >= 0.8 and not (leak_prev or leak_next)) else (
            "cut_defect" if (leak_prev or leak_next) else "transcription")
        rows.append({"key": key, "kind": kind, "recall": recall, "exp_words": len(t),
                     "matched": len(pairs), "extras": [w for _, w in extras][:8],
                     "leak_prev": leak_prev, "leak_next": leak_next,
                     "asr_dur": round(adur, 2), "mp3_dur": f.get("mp3_dur"), "asr": " ".join(w["text"] for w in ws)})
        print("%-8s recall=%.2f extras=%d %s" % (key, recall, len(extras), kind), flush=True)
    if args.json_out:
        json.dump(rows, open(args.json_out, "w"), ensure_ascii=False, indent=1)
    npass = sum(1 for r in rows if r["kind"] == "pass")
    print("PASS %d / %d | cut_defect %d | transcription %d | missing %d" % (
        npass, len(rows), sum(1 for r in rows if r["kind"] == "cut_defect"),
        sum(1 for r in rows if r["kind"] == "transcription"),
        sum(1 for r in rows if r["kind"] == "missing")))


if __name__ == "__main__":
    main()
