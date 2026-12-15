import os, sys
repos = {'warsh': '/tmp/push', 'hafs': '/tmp/hrepo', 'shuba': '/tmp/srepo',
         'qalun': '/tmp/qrepo', 'douri': '/tmp/drepo', 'susi': '/tmp/surepo'}
dur = {}
for name, d in repos.items():
    for f in os.listdir(d):
        if f.endswith('.mp3'):
            dur.setdefault(f[:-4], {})[name] = os.path.getsize(os.path.join(d, f)) * 8 / 64000.0
keys = sys.argv[1].split(',')
print('%-8s %7s %7s %7s %7s %7s %7s' % ('key', 'warsh', 'hafs', 'shuba', 'qalun', 'douri', 'susi'))
for k in keys:
    v = dur.get(k, {})
    print('%-8s %7s %7s %7s %7s %7s %7s' % (k, *['%.1f' % v[n] if n in v else '-' for n in
                                                  ('warsh', 'hafs', 'shuba', 'qalun', 'douri', 'susi')]))
