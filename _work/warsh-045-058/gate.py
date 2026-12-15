import json, sys, os
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran
q = Quran()
m = json.load(open('/downloads/warsh/out/manifest.json'))
S = {int(x['key'][:3]) for x in m['files']}
ok_all = True
for s in [int(x) for x in sys.argv[1].split(',')]:
    f = [x for x in m['files'] if x['key'].startswith('%03d' % s)]
    exp = {q.ayah_key(i) for i in q.ayahs_of_surah(s)}
    exp.add('%03d000' % s)
    keys = {x['key'] for x in f}
    clip = sum(x['clip'] for x in f)
    lu = [x['lufs'] for x in f]; tp = max(x['tp'] for x in f)
    zero = [x['key'] for x in f if x['size'] < 1000]
    durs = {x['key']: x['dur'] for x in f}
    ok = (keys == exp and clip == 0 and max(lu) <= -18.5 and min(lu) >= -19.5 and tp <= -1.1 and not zero)
    ok_all &= ok
    print('%03d n=%d exp=%d miss=%s extra=%s clip=%d lufs=%.2f..%.2f tp=%.1f zero=%s %s' % (
        s, len(f), len(exp), sorted(exp - keys)[:4], sorted(keys - exp)[:4], clip,
        min(lu), max(lu), tp, zero, 'OK' if ok else 'FAIL'))
print('ALL', 'OK' if ok_all else 'FAIL')
