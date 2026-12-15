import json, os, subprocess
import numpy as np
import importlib.util
spec = importlib.util.spec_from_file_location("repcheck", "/downloads/warsh/pipe/repcheck.py")
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo', 'qalun': '/tmp/qrepo'}
outs = json.load(open('/tmp/dur_outliers.json'))
seen = {}
for k, name, x, med, ratio, allv in outs:
    seen[(k, name)] = (round(x, 2), round(med, 2), ratio, allv)
print('outlier files:', len(seen))
res = []
for (k, name), (x, med, ratio, allv) in sorted(seen.items()):
    p = os.path.join(repos[name], k + '.mp3')
    if not os.path.exists(p):
        continue
    r = rc.check(p, os.path.getsize(p))
    r['key'] = k; r['repo'] = name; r['ratio'] = ratio
    res.append(r)
json.dump(res, open('/tmp/outlier_rep.json', 'w'), ensure_ascii=False, indent=1)
res.sort(key=lambda r: -(r.get('c2') or -1))
print('%-8s %-6s %6s %6s %6s %6s %6s' % ('key', 'repo', 'dur', 'ratio', 'c2', 'c3', 'cg'))
for r in res[:25]:
    print('%-8s %-6s %6.2f %6.2f %6s %6s %6s' % (r['key'], r['repo'], r['dur'], r['ratio'], r.get('c2'), r.get('c3'), r.get('cg')))
n_dup = sum(1 for r in res if (r.get('c2') or 0) >= 0.55 or (r.get('c3') or 0) >= 0.55)
print('files with c2 or c3 >= 0.55 (repeat of halves/thirds):', n_dup)
for r in res:
    if (r.get('c2') or 0) >= 0.55 or (r.get('c3') or 0) >= 0.55:
        print('   %s %-6s dur=%.2f ratio=%.2f c2=%s c3=%s cg=%s' % (r['key'], r['repo'], r['dur'], r['ratio'], r.get('c2'), r.get('c3'), r.get('cg')))
