import json
rows = json.load(open('/tmp/plan_audit.json'))
edge = {}
for f in ('/tmp/edge_w1.json', '/tmp/edge_w2.json'):
    for r in json.load(open(f)):
        edge[r['key']] = r
inter = []
for r in rows:
    if not r['suspect']:
        continue
    a, b = r['a'], r['b']
    if a in edge and b in edge and edge[a]['tail_in_speech'] and edge[b]['head_in_speech']:
        inter.append(r)
print('boundaries gap>=2s:', len(rows), '| asr-suspect:', sum(1 for r in rows if r['suspect']))
print('suspect AND cut-in-speech (both sides loud):', len(inter))
for r in inter:
    print('   %s->%s gap=%.1f cut=%.1f last=%s/%s first=%s/%s' % (
        r['a'], r['b'], r['gap'], r['cut'], r['last'], r['expLast'], r['first'], r['expFirst']))
print()
print('all gaps >=5s:')
for r in rows:
    if r['gap'] >= 5.0:
        print('   %s->%s gap=%.1f suspect=%s last=%s/%s first=%s/%s' % (
            r['a'], r['b'], r['gap'], r['suspect'], r['last'], r['expLast'], r['first'], r['expFirst']))
