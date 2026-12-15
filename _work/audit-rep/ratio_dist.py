import os, json
import numpy as np
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo', 'qalun': '/tmp/qrepo'}
dur = {}
for name, d in repos.items():
    for f in os.listdir(d):
        if f.endswith('.mp3'):
            dur.setdefault(f[:-4], {})[name] = os.path.getsize(os.path.join(d, f)) * 8 / 64000.0
# per-repo ratio to the median of the OTHER three
ratios = {n: [] for n in repos}
rec = {}
for k, v in dur.items():
    if len(v) < 3:
        continue
    for n, x in v.items():
        others = sorted(y for m, y in v.items() if m != n)
        med = others[len(others) // 2]
        if med <= 0:
            continue
        r = x / med
        ratios[n].append(r)
        rec.setdefault(n, []).append((k, round(x, 2), round(med, 2), round(r, 3)))
for n in repos:
    a = np.array(ratios[n])
    print('%-6s n=%d  median ratio %.3f  p95 %.3f  p99 %.3f  max %.2f' % (
        n, len(a), np.median(a), np.percentile(a, 95), np.percentile(a, 99), a.max()))
    hi = sorted(rec[n], key=lambda t: -t[3])[:6]
    print('        longest:', [(k, r) for k, x, m, r in hi])
    lo = sorted(rec[n], key=lambda t: t[3])[:6]
    print('        shortest:', [(k, r) for k, x, m, r in lo])
json.dump(rec, open('/tmp/ratios.json', 'w'), indent=1)
