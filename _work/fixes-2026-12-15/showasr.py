import json, sys
sys.path.insert(0, '/downloads/warsh/pipe')
from qdata import Quran
q = Quran()
k2i = {q.ayah_key(i): i for i in range(q.nayahs)}
for k in sys.argv[1].split(','):
    p = '/tmp/asr_hrepo_%s.json' % k
    try:
        w = json.load(open(p))
        print('==', k, len(w), 'words')
        print('  first:', ' '.join(x['text'] for x in w[:10]))
        print('  last :', ' '.join(x['text'] for x in w[-10:]))
    except Exception as e:
        print('==', k, 'no asr', e)
    print('  text :', ' '.join(q.ayah_words(k2i[k]))[:160])
