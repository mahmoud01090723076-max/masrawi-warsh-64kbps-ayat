"""Drop a repeated rendition inside one file: find the second occurrence of the ayah's
opening words, cut the file there and keep the first rendition.

usage: repeat_fix.py <repo> <key> <out_dir>
"""
import json, os, sys
import numpy as np
import difflib
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
import importlib.util
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
SR = 22050
q = Quran()
k2i = {q.ayah_key(i): i for i in range(q.nayahs)}

def asr(path, cache):
    if os.path.exists(cache):
        return json.load(open(cache))
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=1, download_root="/tmp/models")
    segs, info = m.transcribe(path, language="ar", word_timestamps=True, beam_size=5, vad_filter=False,
                              condition_on_previous_text=False)
    out = []
    for s in segs:
        for w in (s.words or []):
            n = norm_ar(w.word.strip())
            if n:
                out.append({"start": round(w.start, 2), "end": round(w.end, 2), "norm": n, "text": w.word.strip()})
    json.dump(out, open(cache, "w"), ensure_ascii=False)
    return out

def sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()

def main():
    repo, k, out = sys.argv[1], sys.argv[2], sys.argv[3]
    p = os.path.join(repo, k + ".mp3")
    words = asr(p, "/tmp/asr_rep_%s.json" % k)
    exp = [norm_ar(w) for w in q.ayah_words(k2i[k])][:4]
    hits = []
    for i in range(len(words)):
        if i + len(exp) > len(words):
            break
        s = sum(sim(words[i + j]["norm"], exp[j]) for j in range(len(exp))) / len(exp)
        if s >= 0.6:
            hits.append((round(words[i]["start"], 2), round(s, 2)))
    print("%s: %.2fs, ayah opening at %s" % (k, os.path.getsize(p) * 8 / 64000.0, hits))
    if len(hits) >= 2:
        t2 = hits[1][0]
    else:
        # fall back to the autocorrelation lag: file = A + A, so the first rendition ends at lag
        x = fs.decode(p)
        env, hop = fs.env_of(x)
        e = env - env.mean()
        if e.std() < 1e-6:
            print("  flat file - skip")
            return
        en = e / e.std()
        n = len(en)
        nfft = 1
        while nfft < 2 * n:
            nfft *= 2
        F = np.fft.rfft(en, nfft)
        ac = np.fft.irfft(F * np.conj(F), nfft)[:n]
        cs = np.concatenate([[0.0], np.cumsum(en * en)])
        tot = cs[-1]
        best = (-1.0, None)
        for L in range(int(2.0 / hop), max(int(2.0 / hop) + 1, n // 2)):
            den = np.sqrt(max(cs[n - L] * (tot - cs[L]), 1e-12))
            c = ac[L] / den
            if c > best[0]:
                best = (float(c), L)
        if best[1] is None or best[0] < 0.5:
            print("  no strong internal repeat (%.2f) - skip" % best[0])
            return
        t2 = best[1] * hop
        print("  no second opening in ASR; autocorrelation lag %.2fs (corr %.2f)" % (t2, best[0]))
    x = fs.decode(p)
    env, hop = fs.env_of(x)
    cut = fs.find_cut(env, hop, max(0.3, t2 - 0.9), t2 + 0.05, t2 - 0.25)
    seg = x[:int(round(cut * SR))]
    os.makedirs(out, exist_ok=True)
    m = fs.normalize_and_encode(seg, os.path.join(out, k + ".mp3"), "/tmp/fx_" + k)
    print("  second rendition at %.2fs -> cut %.2fs -> new dur %.2fs %s" % (t2, cut, len(seg) / SR, m))

if __name__ == "__main__":
    main()
