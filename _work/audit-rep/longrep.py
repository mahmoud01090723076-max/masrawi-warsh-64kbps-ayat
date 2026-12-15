import json, os, importlib.util, collections
spec = importlib.util.spec_from_file_location("repcheck", "/downloads/warsh/pipe/repcheck.py")
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)
cand = json.load(open('/tmp/rep_candidates.json'))
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo', 'qalun': '/tmp/qrepo'}
res = {}
for name in ('warsh', 'hafs', 'shuba'):
    rows = []
    for k, x, m, r in cand[name]['long']:
        p = os.path.join(repos[name], k + '.mp3')
        if not os.path.exists(p):
            continue
        d = rc.check(p, os.path.getsize(p))
        d['key'] = k; d['ratio'] = r
        rows.append(d)
    res[name] = rows
    c2s = sorted((d.get('c2') or -1) for d in rows)
    print('%-6s long files=%d  c2 median %.2f  c2>=0.5: %d  c2>=0.65: %d' % (
        name, len(rows), c2s[len(c2s) // 2], sum(1 for c in c2s if c >= 0.5), sum(1 for c in c2s if c >= 0.65)))
    per = collections.Counter(k[:3] for k, x, m, r in cand[name]['long'])
    print('   per surah:', dict(sorted(per.items())))
    top = sorted(rows, key=lambda d: -(d.get('c2') or -1))[:6]
    for d in top:
        print('     %s dur=%.1f ratio=%.2f c2=%s cg=%s lag=%s ovl=%s' % (
            d['key'], d['dur'], d['ratio'], d.get('c2'), d.get('cg'), d.get('cg_lag'), d.get('cg_ovl')))
json.dump(res, open('/tmp/longrep.json', 'w'), indent=1)
