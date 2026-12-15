"""Verify fixed files: first and last transcribed words vs the ayah's expected first/last word."""
import json, os, sys
sys.path.insert(0, "/downloads/warsh/pipe")
from qdata import Quran, norm_ar
import difflib
from faster_whisper import WhisperModel
q = Quran()
k2i = {q.ayah_key(i): i for i in range(q.nayahs)}
d = sys.argv[1]
keys = sys.argv[2].split(',')
m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=1, download_root="/tmp/models")
bad = 0
for k in keys:
    p = os.path.join(d, k + ".mp3")
    if not os.path.exists(p):
        continue
    segs, info = m.transcribe(p, language="ar", word_timestamps=True, beam_size=5, vad_filter=False,
                              condition_on_previous_text=False)
    ws = [norm_ar(w.word.strip()) for s in segs for w in (s.words or []) if norm_ar(w.word.strip())]
    exp = [norm_ar(w) for w in q.ayah_words(k2i[k])]
    f = difflib.SequenceMatcher(None, ws[0] if ws else "", exp[0]).ratio() if ws else 0
    l = difflib.SequenceMatcher(None, ws[-1] if ws else "", exp[-1]).ratio() if ws else 0
    ok = f >= 0.6 and l >= 0.6
    bad += 0 if ok else 1
    print('%-8s %5.2fs first=%s(%.2f) last=%s(%.2f) %s' % (k, info.duration, ws[0] if ws else '-', f,
                                                           ws[-1] if ws else '-', l, 'OK' if ok else 'CHECK'))
print('flagged:', bad, '/', len(keys))
