"""Move the boundary between two per-ayah files so that file A ends exactly where ayah B starts.

Transcribes file A first (the usual case: A is too long and swallowed ayah B's opening),
falling back to file B (A too short). Cuts at the quiet run just before the first word of
ayah B, rebuilds both files, re-encodes at -19 LUFS / 64 kbps.

usage: autofix2.py <repo> <key_a> <key_b> <out_dir> [--dry]
"""
import json, os, sys
import numpy as np
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
import importlib.util
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)

SR = 22050
q = Quran()
k2i = {q.ayah_key(i): i for i in range(q.nayahs)}

def asr_words(path, cache):
    if os.path.exists(cache):
        return json.load(open(cache))
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=1, download_root="/tmp/models")
    segs, info = m.transcribe(path, language="ar", word_timestamps=True, beam_size=5,
                              vad_filter=False, condition_on_previous_text=False)
    out = []
    for s in segs:
        for w in (s.words or []):
            n = norm_ar(w.word.strip())
            if n:
                out.append({"start": round(w.start, 2), "end": round(w.end, 2), "norm": n, "text": w.word.strip()})
    json.dump(out, open(cache, "w"), ensure_ascii=False)
    return out

def sim(a, b):
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio()

def find_start(words, expected, min_frac=0.55, min_t=0.0):
    """best (score, index) for the expected ayah opening, ignoring the first min_t seconds"""
    best = (0.0, None)
    n = min(4, len(expected))
    for i in range(len(words)):
        if i + n > len(words):
            break
        if words[i]["start"] < min_t:
            continue
        score = sum(sim(words[i + k]["norm"], expected[k]) for k in range(n)) / n
        if score > best[0]:
            best = (score, i)
    return best

def main():
    repo, a, b, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    dry = "--dry" in sys.argv
    tag = os.path.basename(repo)
    pa, pb = os.path.join(repo, a + ".mp3"), os.path.join(repo, b + ".mp3")
    exp = [norm_ar(w) for w in q.ayah_words(k2i[b])]
    xa = fs.decode(pa)
    xb = fs.decode(pb)
    da, db = len(xa) / SR, len(xb) / SR
    wa = asr_words(pa, "/tmp/asr_%s_%s.json" % (tag, a))
    # look for ayah B's opening inside A, past the midpoint of A
    score, i = find_start(wa, exp, min_t=da * 0.35)
    where = "A"
    if score < 0.60:
        # fallback: anchor on the LAST word of ayah A (its opening may be untranscribed)
        expa = [norm_ar(w) for w in q.ayah_words(k2i[a])]
        best = (0.0, None)
        for k in range(len(wa)):
            s = sim(wa[k]["norm"], expa[-1])
            if s > best[0]:
                best = (s, k)
        print("%s/%s: ayah-B opening not in A (%.2f); ayah-A last word match %.2f at %s" % (
            a, b, score, best[0], ("%.2fs" % wa[best[1]]["start"]) if best[1] is not None else "-"))
        if best[1] is not None and best[0] >= (0.95 if "--prefer-b" in sys.argv else 0.6):
            # cut at the first quiet run after that word
            t_end = wa[best[1]]["end"]
            env, hop = fs.env_of(xa)
            cut = fs.find_cut(env, hop, max(0.2, t_end - 0.1), min(da - 0.2, t_end + 3.0), t_end + 0.4)
            print("  tail-anchored cut at %.2fs (A %.2fs B %.2fs)" % (cut, da, db))
            if dry:
                return
            s = int(round(cut * SR))
            na, nb = xa[:s], np.concatenate([xa[s:], xb], axis=0)
            os.makedirs(out, exist_ok=True)
            ma = fs.normalize_and_encode(na, os.path.join(out, a + ".mp3"), "/tmp/fx_" + a)
            mb = fs.normalize_and_encode(nb, os.path.join(out, b + ".mp3"), "/tmp/fx_" + b)
            print("  new %s %.2fs %s" % (a, len(na) / SR, ma))
            print("  new %s %.2fs %s" % (b, len(nb) / SR, mb))
            return
        wb = asr_words(pb, "/tmp/asr_%s_%s.json" % (tag, b))
        s2, j = find_start(wb, exp, min_t=0.0)
        print("  also in B: %.2f" % s2)
        if s2 < 0.60:
            print("  LOW CONFIDENCE - skip")
            return
        where, score, i, words, x = "B", s2, j, wb, xb
    else:
        words, x = wa, xa
    target = words[i]["start"]
    env, hop = fs.env_of(x)
    cut = fs.find_cut(env, hop, max(0.2, target - 0.8), target + 0.05, target - 0.2)
    print("%s/%s: ayah %s opening in file %s at %.2fs (score %.2f) '%s' -> cut %.2fs (A %.2fs B %.2fs)" % (
        a, b, b, where, target, score, " ".join(w["text"] for w in words[i:i + 4]), cut, da, db))
    if dry:
        return
    if where == "A":
        s = int(round(cut * SR))
        na, nb = xa[:s], np.concatenate([xa[s:], xb], axis=0)
    else:
        s = int(round(cut * SR))
        na, nb = np.concatenate([xa, xb[:s]], axis=0), xb[s:]
    os.makedirs(out, exist_ok=True)
    ma = fs.normalize_and_encode(na, os.path.join(out, a + ".mp3"), "/tmp/fx_" + a)
    mb = fs.normalize_and_encode(nb, os.path.join(out, b + ".mp3"), "/tmp/fx_" + b)
    print("  new %s %.2fs %s" % (a, len(na) / SR, ma))
    print("  new %s %.2fs %s" % (b, len(nb) / SR, mb))

if __name__ == "__main__":
    main()
