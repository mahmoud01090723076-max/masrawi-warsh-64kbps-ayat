import sys, json
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=1, download_root="/tmp/models")
path = sys.argv[1]
segs, info = m.transcribe(path, language="ar", word_timestamps=True, beam_size=5, vad_filter=False,
                          condition_on_previous_text=False)
print("dur %.2f" % info.duration)
out = []
for s in segs:
    for w in (s.words or []):
        out.append((round(w.start, 2), round(w.end, 2), w.word.strip()))
for t in out:
    print("%7.2f-%7.2f %s" % t)
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
