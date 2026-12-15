import json, os
d = json.load(open('/downloads/warsh/work/build3/units_043.json'))
repos = {'warsh_old': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo'}
new = {u['key']: round(u['end'] - u['start'], 2) for u in d['units']}
print('%-8s %8s %8s %8s %8s' % ('key', 'new', 'warsh_old', 'hafs', 'shuba'))
bad = 0
for k in sorted(new):
    row = [k, new[k]]
    for n in ('warsh_old', 'hafs', 'shuba'):
        p = os.path.join(repos[n], k + '.mp3')
        row.append(round(os.path.getsize(p) * 8 / 64000.0, 2) if os.path.exists(p) else '-')
    ratio = new[k] / row[2] if isinstance(row[2], float) else 0
    flag = '' if 0.9 <= ratio <= 1.5 else '  <-- CHECK'
    if flag:
        bad += 1
    print('%-8s %8.2f %8.2f %8.2f %8.2f  x%.2f%s' % (row[0], row[1], row[2], row[3], row[4], ratio, flag))
print('flagged', bad, 'of', len(new), '| total new %.1fs' % sum(new.values()))
