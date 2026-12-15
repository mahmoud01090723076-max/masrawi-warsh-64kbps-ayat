import sys, os, importlib.util
import numpy as np
spec = importlib.util.spec_from_file_location("fs", "/downloads/warsh/pipe/fixshift.py")
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
repo, key = sys.argv[1], sys.argv[2]
x = fs.decode(os.path.join(repo, key + ".mp3"))
env, hop = fs.env_of(x)
med = float(np.median(env)); thr = med - 9.0
print("%s dur %.2fs median %.1f thr %.1f" % (key, len(x) / fs.SR, med, thr))
runs = []; i = 0
while i < len(env):
    if env[i] < thr:
        j = i
        while j < len(env) and env[j] < thr:
            j += 1
        runs.append((round(i * hop, 2), round(j * hop, 2), round((j - i) * hop, 2)))
        i = j
    else:
        i += 1
print("pauses >=0.12s:", [r for r in runs if r[2] >= 0.12])
