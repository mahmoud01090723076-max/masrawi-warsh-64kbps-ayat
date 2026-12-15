import json, collections

def load(paths):
    by = {}
    for f in paths:
        for r in json.load(open(f)):
            by[r['key']] = r
    return by

def boundaries(by):
    keys = sorted(by)
    out = []
    for a, b in zip(keys, keys[1:]):
        if a[:3] != b[:3]:
            continue
        ra, rb = by[a], by[b]
        out.append((a, b, ra['tail_in_speech'], rb['head_in_speech'],
                    ra['tail_quiet_run'], rb['head_quiet_run']))
    return out

sets = {
    'warsh': load(['/tmp/edge_w1.json', '/tmp/edge_w2.json']),
    'hafs': load(['/tmp/edge_h1.json', '/tmp/edge_h2.json']),
    'shuba': load(['/tmp/edge_s1.json', '/tmp/edge_s2.json']),
    'warsh-my9 (known good)': load(['/tmp/edge_mine.json']),
}
summary = {}
for name, by in sets.items():
    bs = boundaries(by)
    both = [x for x in bs if x[2] and x[3]]
    hard = [x for x in both if x[4] < 0.10 and x[5] < 0.10]
    summary[name] = (len(by), len(bs), len(both), len(hard))
    print('%-24s files=%d bounds=%d cut-in-speech=%d (%.1f%%)  no-pause-either-side=%d (%.2f%%)'
          % (name, len(by), len(bs), len(both), 100.0 * len(both) / len(bs), len(hard), 100.0 * len(hard) / len(bs)))
print()
for name in ('hafs', 'shuba'):
    by = sets[name]
    bs = boundaries(by)
    hard = [x for x in bs if x[2] and x[3] and x[4] < 0.10 and x[5] < 0.10]
    c = collections.Counter(x[0][:3] for x in hard)
    print(name, 'hard boundaries:', len(hard), 'in', len(c), 'surahs')
    print('  ', dict(sorted(c.items())))
json.dump({k: v for k, v in summary.items()}, open('/tmp/edge_summary.json', 'w'), indent=1)
