"""Trim the head of one file at a given time (drop a leaked basmalah etc.).

usage: trim_head.py <repo> <key> <out_dir> <start_time>
"""
import os, sys
import numpy as np
import importlib.util
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
SR = 22050
repo, k, out, t = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
x = fs.decode(os.path.join(repo, k + ".mp3"))
env, hop = fs.env_of(x)
thr = float(np.median(env)) - 9.0
i0 = int((t - 0.6) / hop); i1 = int((t + 0.6) / hop)
seg = env[i0:i1]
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
cut = best if best is not None else t
print("%s: %.2fs, cut head at %.2fs -> %.2fs" % (k, len(x) / SR, cut, len(x) / SR - cut))
seg2 = x[int(round(cut * SR)):]
os.makedirs(out, exist_ok=True)
m = fs.normalize_and_encode(seg2, os.path.join(out, k + ".mp3"), "/tmp/fx_" + k)
print("  new %s %s" % (k, m))
