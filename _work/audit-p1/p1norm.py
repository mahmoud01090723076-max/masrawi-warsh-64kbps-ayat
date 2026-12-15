import json, os, collections
import numpy as np
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo',
         'qalun': '/tmp/qrepo', 'douri': '/tmp/drepo', 'susi': '/tmp/surepo'}
dur = {}
for name, d in repos.items():
    for f in os.listdir(d):
        if f.endswith('.mp3'):
            dur.setdefault(f[:-4], {})[name] = os.path.getsize(os.path.join(d, f)) * 8 / 64000.0
texts = {}
for n, f in (('hafs', '/tmp/hafs.json'), ('qalun', '/tmp/mt_qalun.json'),
             ('douri', '/tmp/mt_duri.json'), ('susi', '/tmp/mt_susi.json')):
    texts[n] = {s['number']: s['ayah_count'] for s in json.load(open(f))['surahs']}

ratio = {}
for k, v in dur.items():
    for n, x in v.items():
        others = sorted(y for m, y in v.items() if m != n)
        if len(others) < 2:
            continue
        med = others[len(others) // 2]
        if med > 0:
            ratio.setdefault(n, {})[k] = (x / med, x, med)

base = {n: float(np.median([r for r, x, m in d.values()])) for n, d in ratio.items()}
print('per-repo baseline (median ratio to the other repos):',
      {n: round(b, 3) for n, b in base.items()})

res = {}
for n in ('qalun', 'douri', 'susi'):
    per = collections.defaultdict(lambda: {'long': [], 'short': []})
    for k, (r, x, med) in ratio[n].items():
        score = r / base[n]
        exp = med * base[n]
        if score >= 1.45 and x - exp >= 5.0:
            per[int(k[:3])]['long'].append((k, round(x, 1), round(exp, 1), round(score, 2)))
        elif score <= 0.70 and exp - x >= 5.0:
            per[int(k[:3])]['short'].append((k, round(x, 1), round(exp, 1), round(score, 2)))
    per = {s: v for s, v in per.items() if v['long'] or v['short']}
    res[n] = per
    print('==== %s: long %d, short %d, surahs %d' % (
        n, sum(len(v['long']) for v in per.values()), sum(len(v['short']) for v in per.values()), len(per)))
    for s in sorted(per):
        cd = '' if texts[n].get(s) == texts['hafs'].get(s) else '  <COUNT %d vs hafs %d>' % (
            texts[n].get(s), texts['hafs'].get(s))
        v = per[s]
        print('  %03d%s' % (s, cd))
        if v['long']:
            print('     long :', [(k, r) for k, x, e, r in v['long']])
        if v['short']:
            print('     short:', [(k, r) for k, x, e, r in v['short']])
json.dump(res, open('/tmp/p1_norm.json', 'w'), ensure_ascii=False, indent=1)
