import json, os
rec = json.load(open('/tmp/ratios.json'))
print('%-6s %6s %8s %8s %8s' % ('repo', 'keys', 'long>=1.5&>=5s', 'short<=0.65&>=5s', 'both-pattern'))
tot = {}
for n, rows in rec.items():
    long_ = [(k, x, m, r) for k, x, m, r in rows if r >= 1.5 and (x - m) >= 5.0]
    short_ = [(k, x, m, r) for k, x, m, r in rows if r <= 0.65 and (m - x) >= 5.0]
    d = {k: (x, m, r) for k, x, m, r in rows}
    pair = []
    for k, x, m, r in long_:
        s = int(k[:3])
        nb = ['%03d%03d' % (s, int(k[3:]) - 1), '%03d%03d' % (s, int(k[3:]) + 1)]
        for j in nb:
            if j in d and d[j][2] <= 0.75 and (d[j][1] - d[j][0]) >= 3.0:
                pair.append((k, round(r, 2), j, round(d[j][2], 2)))
                break
    print('%-6s %6d %8d %8d %8d' % (n, len(rows), len(long_), len(short_), len(pair)))
    tot[n] = {'long': [(k, round(x, 2), round(m, 2), round(r, 2)) for k, x, m, r in long_],
              'short': [(k, round(x, 2), round(m, 2), round(r, 2)) for k, x, m, r in short_],
              'pairs': pair}
    print('   long:', [t[0] for t in tot[n]['long']][:20])
    print('   short:', [t[0] for t in tot[n]['short']][:20])
    print('   shift-pairs (long+short neighbour):', pair[:12])
json.dump(tot, open('/tmp/rep_candidates.json', 'w'), indent=1)
