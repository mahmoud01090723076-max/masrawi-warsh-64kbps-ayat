import json, os, subprocess, sys
import numpy as np
SR = 16000
FR = 320
def pcm(path, tail=False, dur=1.2):
    if tail:
        cmd = ["ffmpeg", "-v", "error", "-sseof", "-%g" % dur, "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"]
    else:
        cmd = ["ffmpeg", "-v", "error", "-i", path, "-t", "%g" % dur, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.int16).astype(np.float32) / 32768.0
def prof(x):
    n = len(x) // FR
    if n < 3: return None
    r = np.sqrt((x[:n * FR].reshape(n, FR) ** 2).mean(axis=1))
    db = 20 * np.log10(np.maximum(r, 1e-9))
    lvl = float(np.percentile(db, 90)); quiet = db < lvl - 12.0
    best = (0, 0); i = 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]: j += 1
            if j - i > best[1] - best[0]: best = (i, j)
            i = j
        else: i += 1
    return {"lvl": lvl, "first": float(db[:3].mean()), "last": float(db[-3:].mean()),
            "quiet_run": round((best[1] - best[0]) * 0.02, 2)}
def audit(dirpath, keys, out):
    rows = []
    for k in keys:
        p = os.path.join(dirpath, k + ".mp3")
        if not os.path.exists(p): continue
        h = prof(pcm(p)); t = prof(pcm(p, tail=True))
        if not h or not t: continue
        rows.append({"key": k,
                     "head_in_speech": bool(h["first"] > h["lvl"] - 8.0),
                     "tail_in_speech": bool(t["last"] > t["lvl"] - 8.0),
                     "head_quiet_run": h["quiet_run"], "tail_quiet_run": t["quiet_run"]})
    json.dump(rows, open(out, "w"))
    return rows
if __name__ == "__main__":
    d = sys.argv[1]; lo = int(sys.argv[2]); hi = int(sys.argv[3]); out = sys.argv[4]
    keys = [os.path.basename(x)[:-4] for x in sorted(os.listdir(d)) if x.endswith(".mp3")]
    keys = [k for k in keys if lo <= int(k[:3]) <= hi]
    rows = audit(d, keys, out)
    print("audited", len(rows), "files ->", out)
