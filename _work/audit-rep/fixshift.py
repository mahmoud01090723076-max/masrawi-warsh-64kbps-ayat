"""Move one boundary between two adjacent per-ayah files, cutting at a real pause.

fix_shift(repo, key_a, key_b, target_a, out_dir) reads the two mp3s, finds the pause in
file B nearest to (target_a - dur(A)), rebuilds both files from their own audio, re-applies
the -19 LUFS / 64 kbps pipeline and reports the measured durations.
"""
import json, os, subprocess, sys
import numpy as np

SR = 22050
HOP = 220
TARGET_I = -19.0
TARGET_TP = -1.5

def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(sr),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).copy()

def env_of(x):
    mono = x.mean(axis=1)
    n = len(mono) // HOP
    r = np.sqrt((mono[:n * HOP].reshape(n, HOP) ** 2).mean(axis=1)) / 32768.0
    return 20 * np.log10(np.maximum(r, 1e-9)), HOP / SR

def write_wav(path, x):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(x.astype(np.int16).tobytes())

def jb(txt):
    i = txt.rindex("{"); d = 0
    for k in range(i, len(txt)):
        if txt[k] == "{": d += 1
        elif txt[k] == "}":
            d -= 1
            if d == 0: return json.loads(txt[i:k + 1])

def measure(mp3):
    p = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", mp3, "-af",
                        "loudnorm=I=-19:TP=-1.5:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = jb(p.stderr)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", mp3], capture_output=True, text=True).stdout.strip())
    return {"lufs": round(float(m["input_i"]), 2), "tp": round(float(m["input_tp"]), 1), "dur": round(dur, 3)}

def normalize_and_encode(seg, mp3_out, tmp):
    wav = tmp + ".wav"; wav_n = tmp + "_n.wav"
    write_wav(wav, seg)
    p1 = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", wav, "-af",
                         "loudnorm=I=%g:TP=%g:LRA=11:print_format=json" % (TARGET_I, TARGET_TP),
                         "-f", "null", "-"], capture_output=True, text=True)
    m = jb(p1.stderr)
    flt = ("loudnorm=I=%g:TP=%g:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:"
           "measured_thresh=%s:offset=%s:linear=true" % (TARGET_I, TARGET_TP, m["input_i"],
           m["input_tp"], m["input_lra"], m["input_thresh"], m["target_offset"]))
    subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-y", "-i", wav, "-af", flt, "-ar", str(SR),
                    "-ac", "2", "-c:a", "pcm_s16le", wav_n], capture_output=True, text=True, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav_n, "-ar", str(SR), "-ac", "2",
                    "-c:a", "libmp3lame", "-b:a", "64k", mp3_out], capture_output=True, text=True, check=True)
    m = measure(mp3_out)
    it = 0
    cur = wav_n
    while abs(TARGET_I - m["lufs"]) > 0.08 and it < 4:
        g = TARGET_I - m["lufs"]
        nxt = tmp + "_g%d.wav" % it
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", cur, "-af", "volume=%.3fdB" % g,
                        "-c:a", "pcm_s16le", nxt], capture_output=True, text=True, check=True)
        if cur != wav_n:
            os.remove(cur)
        cur = nxt
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", cur, "-ar", str(SR), "-ac", "2",
                        "-c:a", "libmp3lame", "-b:a", "64k", mp3_out], capture_output=True, text=True, check=True)
        m = measure(mp3_out)
        it += 1
    if cur != wav_n:
        os.remove(cur)
    os.remove(wav); os.remove(wav_n)
    return m

def find_cut(env, hop, lo, hi, anchor):
    i0, i1 = int(lo / hop), int(hi / hop)
    seg = env[i0:i1]
    if len(seg) < 3:
        return anchor
    thr = float(np.median(env)) - 9.0
    runs, i = [], 0
    while i < len(seg):
        if seg[i] < thr:
            j = i
            while j < len(seg) and seg[j] < thr:
                j += 1
            if (j - i) * hop >= 0.12:
                runs.append((i0 + (i + j) / 2.0) * hop)
            i = j
        else:
            i += 1
    if not runs:
        k = int(seg.argmin())
        return (i0 + k) * hop
    return min(runs, key=lambda t: abs(t - anchor))

if __name__ == "__main__":
    repo, a, b, target_a, out = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5]
    xa = decode(os.path.join(repo, a + ".mp3"))
    xb = decode(os.path.join(repo, b + ".mp3"))
    da, db = len(xa) / SR, len(xb) / SR
    env, hop = env_of(xb)
    need = target_a - da
    cut = find_cut(env, hop, max(0.3, need - 6), min(db - 0.5, need + 6), need)
    print("%s %.2fs + %s %.2fs | need %.2fs | cut at %.2fs in B" % (a, da, b, db, need, cut))
    s = int(round(cut * SR))
    na = np.concatenate([xa, xb[:s]], axis=0)
    nb = xb[s:]
    os.makedirs(out, exist_ok=True)
    ma = normalize_and_encode(na, os.path.join(out, a + ".mp3"), "/tmp/fx_" + a)
    mb = normalize_and_encode(nb, os.path.join(out, b + ".mp3"), "/tmp/fx_" + b)
    print("new %s %s" % (a, ma))
    print("new %s %s" % (b, mb))
