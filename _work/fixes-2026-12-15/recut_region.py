"""Re-cut a run of consecutive per-ayah files: concatenate, transcribe once, and place each
ayah boundary at the quiet run before the ayah's first word.

usage: recut_region.py <repo> <key1,key2,...> <out_dir> [--dry]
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

def main():
    repo, keys, out = sys.argv[1], sys.argv[2].split(","), sys.argv[3]
    dry = "--dry" in sys.argv
    tag = os.path.basename(repo)
    parts = [fs.decode(os.path.join(repo, k + ".mp3")) for k in keys]
    bounds = np.cumsum([0] + [len(p) for p in parts])
    cat = np.concatenate(parts, axis=0)
    total = len(cat) / SR
    print("region %s total %.2fs parts %s" % (",".join(keys), total, [round(len(p) / SR, 2) for p in parts]))
    if dry:
        return
    tmp = "/tmp/region_%s_%s.wav" % (tag, keys[0])
    fs.write_wav(tmp, cat)
    words = asr_words(tmp, "/tmp/asr_region_%s_%s.json" % (tag, keys[0]))
    env, hop = fs.env_of(cat)
    cuts = []
    prev_t = 0.0
    for i in range(1, len(keys)):
        exp = [norm_ar(w) for w in q.ayah_words(k2i[keys[i]])][:4]
        best = (0.0, None)
        for j in range(len(words)):
            if j + len(exp) > len(words) or words[j]["start"] < prev_t + 0.5:
                continue
            s = sum(sim(words[j + k]["norm"], exp[k]) for k in range(len(exp))) / len(exp)
            if s > best[0]:
                best = (s, j)
        if best[1] is None or best[0] < 0.6:
            print("  boundary %s: LOW CONFIDENCE %.2f - abort" % (keys[i], best[0]))
            return
        target = words[best[1]]["start"]
        cut = fs.find_cut(env, hop, max(prev_t + 0.2, target - 0.8), target + 0.05, target - 0.2)
        print("  %s starts at %.2fs (score %.2f) -> cut %.2fs" % (keys[i], target, best[0], cut))
        cuts.append(cut)
        prev_t = cut
    edges = [0.0] + cuts + [total]
    os.makedirs(out, exist_ok=True)
    for i, k in enumerate(keys):
        s = int(round(edges[i] * SR)); e = int(round(edges[i + 1] * SR))
        seg = cat[s:e]
        m = fs.normalize_and_encode(seg, os.path.join(out, k + ".mp3"), "/tmp/fx_" + k)
        print("  new %s %.2fs %s" % (k, len(seg) / SR, m))

if __name__ == "__main__":
    main()
