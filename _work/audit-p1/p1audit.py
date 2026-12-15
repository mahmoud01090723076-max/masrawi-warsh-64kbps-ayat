import json, os
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo',
         'qalun': '/tmp/qrepo', 'douri': '/tmp/drepo', 'susi': '/tmp/surepo'}
dur = {}
for name, d in repos.items():
    for f in os.listdir(d):
        if f.endswith('.mp3'):
            dur.setdefault(f[:-4], {})[name] = os.path.getsize(os.path.join(d, f)) * 8 / 64000.0
print('keys:', len(dur), {n: sum(1 for v in dur.values() if n in v) for n in repos})

# per-key ratio to the median of the OTHER repos
ratio = {}
for k, v in dur.items():
    for n, x in v.items():
        others = sorted(y for m, y in v.items() if m != n)
        if len(others) < 2:
            continue
        med = others[len(others) // 2]
        if med > 0:
            ratio.setdefault(k, {})[n] = x / med

# ayah counts per riwaya
texts = {}
for n, f in (('hafs', '/tmp/hafs.json'), ('warsh', '/tmp/warsh.json'), ('qalun', '/tmp/mt_qalun.json'),
             ('douri', '/tmp/mt_duri.json'), ('susi', '/tmp/mt_susi.json'), ('shuba', '/tmp/mt_shubah.json')):
    try:
        d = json.load(open(f))
        texts[n] = {s['number']: s['ayah_count'] for s in d['surahs']}
    except Exception as e:
        print('text fail', n, e)

def differs(s, n):
    if 'hafs' not in texts or n not in texts:
        return False
    return texts[n].get(s) != texts['hafs'].get(s)

rows = []
for k, v in ratio.items():
    s = int(k[:3]); num = int(k[3:])
    for n, r in v.items():
        if r >= 1.5 and dur[k][n] - min(y for m, y in dur[k].items() if m != n) >= 5.0:
            for nb in (num - 1, num + 1):
                k2 = '%03d%03d' % (s, nb)
                if k2 in ratio and n in ratio[k2] and ratio[k2][n] <= 0.75:
                    if min(y for m, y in dur[k2].items() if m != n) - dur[k2][n] >= 3.0:
                        rows.append({'repo': n, 'surah': s, 'a': k, 'b': k2, 'dur_a': round(dur[k][n], 2),
                                     'dur_b': round(dur[k2][n], 2), 'r_a': round(r, 2), 'r_b': round(ratio[k2][n], 2),
                                     'count_diff': differs(s, n)})
                        break
rows.sort(key=lambda x: (not x['count_diff'], -x['r_a']))
print('shift pairs:', len(rows), '| in count-differing surahs:', sum(1 for r in rows if r['count_diff']))
for r in rows:
    print('%-6s %03d %s/%s  %6.2f/%-6.2f  x%.2f/x%.2f  %s' % (
        r['repo'], r['surah'], r['a'], r['b'], r['dur_a'], r['dur_b'], r['r_a'], r['r_b'],
        'COUNT-DIFF' if r['count_diff'] else ''))
json.dump(rows, open('/tmp/p1_shift_pairs.json', 'w'), ensure_ascii=False, indent=1)
