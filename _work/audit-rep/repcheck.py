"""Detect internal repetition / merged audio in per-ayah mp3 files from the signal alone.

Decode to 8 kHz mono, build a 10 ms RMS envelope, then:
  cg : global best Pearson correlation over lags >= 1.5 s (overlap >= 1.5 s)
  c2 : correlation at lag = dur/2   (file = A + A)
  c3 : correlation at lag = dur/3   (file = A + A + A)
Also reports size-derived duration (all files are CBR 64 kbps).
"""
import json, os, subprocess, sys
import numpy as np

SR = 8000
FR = 160
HOP = 80
HOP_S = HOP / SR
MIN_LAG = 1.5
MIN_OVERLAP = 1.5

def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

def envelope(x):
    n = 1 + max(0, (len(x) - FR) // HOP)
    if n < 20:
        return None
    idx = np.arange(FR)[None, :] + HOP * np.arange(n)[:, None]
    r = np.sqrt((x[idx] ** 2).mean(axis=1))
    return 20 * np.log10(np.maximum(r, 1e-9))

def corr_at(e, L):
    n = len(e)
    if L <= 0 or L >= n - 5:
        return None
    a, b = e[:n - L], e[L:]
    if a.std() < 1e-6 or b.std() < 1e-6:
        return None
    return float(np.corrcoef(a, b)[0, 1])

def check(path, size):
    x = decode(path)
    env = envelope(x)
    if env is None:
        return None
    n = len(env)
    e = env - env.mean()
    sd = e.std()
    out = {"dur": round(len(x) / SR, 2), "size_dur": round(size * 8 / 64000.0, 2)}
    if sd < 1e-6:
        return out
    en = e / sd
    nfft = 1
    while nfft < 2 * n:
        nfft *= 2
    F = np.fft.rfft(en, nfft)
    ac = np.fft.irfft(F * np.conj(F), nfft)[:n]
    cs = np.concatenate([[0.0], np.cumsum(en * en)])
    tot = cs[-1]
    minlag = int(MIN_LAG / HOP_S)
    maxlag = n - int(MIN_OVERLAP / HOP_S)
    if maxlag > minlag:
        lags = np.arange(minlag, maxlag)
        denom = np.sqrt(np.maximum(cs[n - lags] * (tot - cs[lags]), 1e-12))
        seg = ac[lags] / denom
        k = int(np.argmax(seg))
        out["cg"] = round(float(seg[k]), 3)
        out["cg_lag"] = round(float(lags[k]) * HOP_S, 2)
        out["cg_ovl"] = round((n - lags[k]) * HOP_S, 2)
    d = out["dur"]
    for name, k in (("c2", 2), ("c3", 3)):
        L = int(round(d / k / HOP_S))
        c = corr_at(env, L)
        out[name] = round(c, 3) if c is not None else None
    return out

if __name__ == "__main__":
    d, lo, hi, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    keys = sorted(k[:-4] for k in os.listdir(d) if k.endswith(".mp3"))
    keys = [k for k in keys if lo <= int(k[:3]) <= hi]
    rows = []
    for k in keys:
        p = os.path.join(d, k + ".mp3")
        r = check(p, os.path.getsize(p))
        if r:
            r["key"] = k
            rows.append(r)
    json.dump(rows, open(out, "w"))
    print("checked", len(rows), "->", out)
