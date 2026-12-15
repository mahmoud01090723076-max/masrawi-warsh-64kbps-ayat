"""Encode per-ayah mp3 files for Warsh surahs from the page master.

Plan (hafs-keyed units, built from 141 page ASRs) -> slice from downloaded
pages -> 2-pass loudnorm -19 LUFS / TP -1.5 -> 64 kbps mp3 -> measure mp3 ->
nudge -> manifest.
"""
import argparse, json, os, subprocess, sys
import numpy as np

SR = 22050
TARGET_I = -19.0
TARGET_TP = -1.5
BITRATE = "64k"
HOP = 220


def _json_block(txt):
    i = txt.rindex("{")
    depth = 0
    for k in range(i, len(txt)):
        if txt[k] == "{":
            depth += 1
        elif txt[k] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(txt[i:k + 1])
    raise ValueError("no json")


def write_wav(path, x, sr=SR):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.astype(np.int16).tobytes())


def measure(mp3):
    p = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", mp3, "-af",
                        "loudnorm=I=-19:TP=-1.5:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = _json_block(p.stderr)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", mp3], capture_output=True, text=True).stdout.strip())
    return {"lufs": float(m["input_i"]), "tp": float(m["input_tp"]), "lra": float(m["input_lra"]),
            "duration": round(dur, 3), "thresh": float(m["input_thresh"])}


def clipped_samples(mp3):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "s16le", "-ac", "2",
                          "-ar", str(SR), "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.int16)
    return int((np.abs(x.astype(np.int32)) >= 32767).sum())


def normalize_wav(wav_in, wav_out):
    p1 = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", wav_in, "-af",
                         "loudnorm=I=%g:TP=%g:LRA=11:print_format=json" % (TARGET_I, TARGET_TP),
                         "-f", "null", "-"], capture_output=True, text=True)
    m = _json_block(p1.stderr)
    flt = ("loudnorm=I=%g:TP=%g:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:"
           "measured_thresh=%s:offset=%s:linear=true" % (
               TARGET_I, TARGET_TP, m["input_i"], m["input_tp"], m["input_lra"],
               m["input_thresh"], m["target_offset"]))
    p2 = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-y", "-i", wav_in, "-af", flt,
                         "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", wav_out],
                        capture_output=True, text=True)
    if p2.returncode:
        raise RuntimeError(p2.stderr[-800:])
    try:
        return _json_block(p2.stderr).get("normalization_type")
    except Exception:
        return None


def scale_wav(wav_in, wav_out, gain_db):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav_in, "-af",
                        "volume=%.3fdB" % gain_db, "-c:a", "pcm_s16le", wav_out],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])


def encode_mp3(wav_in, mp3_out, bitrate=BITRATE):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav_in, "-ar", str(SR), "-ac", "2",
                        "-c:a", "libmp3lame", "-b:a", bitrate, mp3_out],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])


def encode_target(wav_norm, mp3_out, bitrate=BITRATE, tol=0.08, iters=4):
    cur = wav_norm
    m = None
    for it in range(iters):
        encode_mp3(cur, mp3_out, bitrate)
        m = measure(mp3_out)
        d = TARGET_I - m["lufs"]
        if abs(d) <= tol or it == iters - 1:
            break
        tmp = wav_norm.replace(".wav", "_g%d.wav" % it)
        scale_wav(cur, tmp, d)
        if cur != wav_norm:
            os.remove(cur)
        cur = tmp
    if cur != wav_norm and os.path.exists(cur):
        os.remove(cur)
    return m


def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2",
                          "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--surahs", required=True)
    ap.add_argument("--page-dir", default="/downloads/wpages")
    ap.add_argument("--prefix", default="Page")
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--budget", type=float, default=0)
    args = ap.parse_args()
    import time
    t0 = time.time()
    surahs = [int(x) for x in args.surahs.split(",")]
    os.makedirs(args.out, exist_ok=True)
    plan = json.load(open(args.plan))
    pages = [int(x) for x in plan["pages"]]
    poff_s = {int(k): float(v) for k, v in plan["page_offsets"].items()}
    ns = {}
    for i, p in enumerate(pages):
        if i + 1 < len(pages):
            ns[p] = int(round((poff_s[pages[i + 1]] - poff_s[p]) * SR))
    poff = {p: int(round(v * SR)) for p, v in poff_s.items()}

    man = json.load(open(args.manifest)) if os.path.exists(args.manifest) else {"files": []}
    done = {f["key"] for f in man["files"] if os.path.exists(os.path.join(args.out, f["key"] + ".mp3"))}
    cache = {}

    def page_audio(p):
        if p not in cache:
            if len(cache) >= 2:
                cache.pop(next(iter(cache)))
            f = "%s/%s_%03d.mp3" % (args.page_dir, args.prefix, p)
            x = decode(f)
            if p in ns and abs(len(x) - ns[p]) > SR * 0.02:
                raise RuntimeError("page %d length mismatch: %d vs plan %d" % (p, len(x), ns[p]))
            ns.setdefault(p, len(x))
            cache[p] = x
        return cache[p]

    def slice_audio(s0, s1):
        out = []
        for p in pages:
            if p not in ns:
                continue
            ps = poff[p]
            a, b = max(s0, ps), min(s1, ps + ns[p])
            if b > a:
                out.append(page_audio(p)[a - ps:b - ps])
        return np.concatenate(out, axis=0) if out else np.zeros((0, 2), np.int16)

    units = [u for u in plan["units"] if u.get("key") and int(u["key"][:3]) in surahs]
    for rec in units:
        key = rec["key"]
        if key in done:
            continue
        s0 = int(round(rec["start"] * SR)); s1 = int(round(rec["end"] * SR))
        seg = slice_audio(s0, s1)
        if len(seg) < SR // 5:
            raise RuntimeError("short segment %s" % key)
        wav = os.path.join(args.out, key + ".wav"); wav_n = os.path.join(args.out, key + "_n.wav")
        write_wav(wav, seg)
        del seg
        ntype = normalize_wav(wav, wav_n)
        mp3 = os.path.join(args.out, key + ".mp3")
        m = encode_target(wav_n, mp3)
        rec2 = {"key": key, "kind": rec["kind"], "start": rec["start"], "end": rec["end"],
                "dur": round(rec["end"] - rec["start"], 3), "lufs": m["lufs"], "tp": m["tp"],
                "lra": m["lra"], "mp3_dur": m["duration"], "clip": clipped_samples(mp3),
                "size": os.path.getsize(mp3), "norm_type": ntype, "cov": rec.get("cov"),
                "expected": rec.get("expected")}
        os.remove(wav); os.remove(wav_n)
        man["files"].append(rec2)
        json.dump(man, open(args.manifest, "w"), ensure_ascii=False, indent=1)
        print("%-8s %8.2f-%-8.2f %6.2fs I=%6.2f TP=%5.1f clip=%d" % (
            key, rec["start"], rec["end"], rec2["dur"], m["lufs"], m["tp"], rec2["clip"]), flush=True)
        if args.budget and time.time() - t0 > args.budget:
            print("budget reached")
            return
    print("done: %d units processed" % len(units))


if __name__ == "__main__":
    main()
