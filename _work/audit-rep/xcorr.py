import sys, os, importlib.util
import numpy as np
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
repo = sys.argv[1]
keys = sys.argv[2].split(',')
envs = {}
for k in keys:
    x = fs.decode(os.path.join(repo, k + ".mp3"))
    e, hop = fs.env_of(x)
    envs[k] = e
print('pairwise envelope correlation (zero lag on the shorter overlap):')
for i in range(len(keys)):
    for j in range(i + 1, len(keys)):
        a, b = envs[keys[i]], envs[keys[j]]
        m = min(len(a), len(b))
        c = np.corrcoef(a[:m], b[:m])[0, 1]
        # also best lag within +-10 s
        best = (-1, 0)
        for lag in range(-1000, 1001, 5):
            if lag >= 0:
                aa, bb = a[lag:], b[:len(a) - lag]
            else:
                aa, bb = a[:len(a) + lag], b[-lag:]
            m2 = min(len(aa), len(bb))
            if m2 < 100:
                continue
            cc = np.corrcoef(aa[:m2], bb[:m2])[0, 1]
            if cc > best[0]:
                best = (cc, lag * 0.01)
        print('  %s vs %s  corr0=%.3f  best=%.3f at lag %.2fs' % (keys[i], keys[j], c, best[0], best[1]))
