import json, os, collections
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
    d = json.load(open(f))
    texts[n] = {s['number']: s['ayah_count'] for s in d['surahs']}

out = {}
for n in ('qalun', 'douri', 'susi'):
    per = collections.defaultdict(lambda: {'long': [], 'short': []})
    for k, v in dur.items():
        if n not in v:
            continue
        others = sorted(y for m, y in v.items() if m != n)
        if len(others) < 2:
            continue
        med = others[len(others) // 2]
        x = v[n]
        if med <= 0:
            continue
        r = x / med
        s = int(k[:3])
        if r >= 1.5 and x - med >= 5.0:
            per[s]['long'].append((k, round(x, 1), round(med, 1), round(r, 2)))
        elif r <= 0.65 and med - x >= 5.0:
            per[s]['short'].append((k, round(x, 1), round(med, 1), round(r, 2)))
    out[n] = {s: v for s, v in per.items() if v['long'] or v['short']}
    tot_l = sum(len(v['long']) for v in per.values())
    tot_s = sum(len(v['short']) for v in per.values())
    print('==== %s: long %d, short %d, surahs affected %d' % (n, tot_l, tot_s, len(out[n])))
    for s in sorted(out[n]):
        cd = '' if texts[n].get(s) == texts['hafs'].get(s) else '  <COUNT %d vs hafs %d>' % (
            texts[n].get(s), texts['hafs'].get(s))
        v = out[n][s]
        print('  %03d%s' % (s, cd))
        if v['long']:
            print('     long :', [(k, r) for k, x, m, r in v['long']])
        if v['short']:
            print('     short:', [(k, r) for k, x, m, r in v['short']])
json.dump(out, open('/tmp/p1_anomalies.json', 'w'), ensure_ascii=False, indent=1)
