"""Re-cut a run of consecutive files at explicit boundary times.

usage: recut_manual.py <repo> <key1,key2,...> <out_dir> <cut1,cut2,...>
"""
import os, sys
import numpy as np
import importlib.util
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
SR = 22050

def snap(env, hop, t, lo, hi):
    """snap t to the centre of the nearest quiet run inside [lo,hi]"""
    i0, i1 = int(lo / hop), int(hi / hop)
    seg = env[i0:i1]
    thr = float(np.median(env)) - 9.0
    best = None
    i = 0
    while i < len(seg):
        if seg[i] < thr:
            j = i
            while j < len(seg) and seg[j] < thr:
                j += 1
            if (j - i) * hop >= 0.10:
                c = (i0 + (i + j) / 2.0) * hop
                if best is None or abs(c - t) < abs(best - t):
                    best = c
            i = j
        else:
            i += 1
    return best if best is not None else t

def main():
    repo, keys, out, cuts = sys.argv[1], sys.argv[2].split(","), sys.argv[3], [float(x) for x in sys.argv[4].split(",")]
    parts = [fs.decode(os.path.join(repo, k + ".mp3")) for k in keys]
    cat = np.concatenate(parts, axis=0)
    total = len(cat) / SR
    env, hop = fs.env_of(cat)
    snapped = [snap(env, hop, c, max(0.3, c - 0.6), min(total - 0.2, c + 0.6)) for c in cuts]
    print("total %.2fs parts %s cuts %s -> snapped %s" % (
        total, [round(len(p) / SR, 2) for p in parts], cuts, [round(c, 2) for c in snapped]))
    edges = [0.0] + snapped + [total]
    os.makedirs(out, exist_ok=True)
    for i, k in enumerate(keys):
        s, e = int(round(edges[i] * SR)), int(round(edges[i + 1] * SR))
        seg = cat[s:e]
        m = fs.normalize_and_encode(seg, os.path.join(out, k + ".mp3"), "/tmp/fx_" + k)
        print("  new %s %.2fs %s" % (k, len(seg) / SR, m))

if __name__ == "__main__":
    main()
