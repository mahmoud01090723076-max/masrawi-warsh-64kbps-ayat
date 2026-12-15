import json, os
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo', 'qalun': '/tmp/qrepo'}
dur = {}
for name, d in repos.items():
    for f in os.listdir(d):
        if f.endswith('.mp3'):
            dur.setdefault(f[:-4], {})[name] = os.path.getsize(os.path.join(d, f)) * 8 / 64000.0
print('keys with >=2 repos:', sum(1 for v in dur.values() if len(v) >= 2), 'of', len(dur))
out = []
for k, v in dur.items():
    if len(v) < 3:
        continue
    vals = sorted(v.values())
    med = vals[len(vals) // 2]
    if med <= 0:
        continue
    for name, x in v.items():
        r = x / med
        if r > 1.55 or r < 0.65:
            out.append((k, name, round(x, 2), round(med, 2), round(r, 2), {n: round(y, 2) for n, y in v.items()}))
out.sort(key=lambda t: -abs(t[4] - 1))
print('duration outliers vs cross-riwaya median:', len(out))
for o in out[:40]:
    print('  %s %-6s %.1fs  median %.1fs  ratio %.2f  %s' % (o[0], o[1], o[2], o[3], o[4], o[5]))
json.dump(out, open('/tmp/dur_outliers.json', 'w'), ensure_ascii=False, indent=1)
