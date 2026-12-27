#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy", "scipy", "imageio-ffmpeg", "audio-separator[cpu]"]
# ///
"""Takes the room out of a voice recording, then puts the body back in the voice. Runs on your own computer. Nothing is uploaded.

  uv run clean_voice.py talk.mov                    writes "talk (clean).mov", the picture is copied untouched
  uv run clean_voice.py talk.m4a out.wav            any audio in, wav, m4a or mp3 out
  uv run clean_voice.py talk.mov --deeper 1         a little deeper (1) or deeper (2)
  uv run clean_voice.py talk.mov --compare ab.wav   the first seconds before, then after, at the same loudness
  uv run clean_voice.py --check a.wav b.mov         only measures

The first run downloads the model, about 900 MB."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np, imageio_ffmpeg
from scipy.signal import butter, sosfilt, stft

SR = 48000
FF = imageio_ffmpeg.get_ffmpeg_exe()
MODELS = os.environ.get("VOICE_MODELS") or os.path.join(os.path.expanduser("~"), ".cache", "clean-my-voice")
ROOM = "dereverb_mel_band_roformer_mono_anvuew.ckpt"        # the mono one: a microphone is one channel, and the stereo version does almost nothing to it

# ---------- in and out
def run(*a, data=None):
    p = subprocess.run([FF, "-hide_banner", *a], input=data, capture_output=True)
    if p.returncode: sys.exit("ffmpeg: " + p.stderr.decode(errors="replace")[-600:])
    return p
def load(path): 
    x = np.frombuffer(run("-v", "error", "-i", path, "-vn", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-").stdout, np.float32).copy()
    if len(x) < SR // 2: sys.exit(f"{path}: no sound, or less than half a second of it")
    return x
def filt(x, af): return np.frombuffer(run("-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", af, "-f", "f32le", "-ar", str(SR), "-ac", "1", "-", data=x.astype(np.float32).tobytes()).stdout, np.float32).copy()
def lufs(x):
    e = run("-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "ebur128", "-f", "null", "-", data=x.astype(np.float32).tobytes()).stderr.decode(errors="replace")
    return float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", e)[-1])
def level(x, to): return x * 10 ** ((to - lufs(x)) / 20)
def write(x, path, codec=()): run("-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", *codec, path, data=np.clip(x, -1, 1).astype(np.float32).tobytes())
def fitlen(x, n): return np.pad(x, (0, max(0, n - len(x))))[:n]

# ---------- step 1: what is the voice, and what is everything else?
def separate(x, model, want, tmp):
    from audio_separator.separator import Separator
    import logging
    b = os.path.join(tmp, "bin"); os.makedirs(b, exist_ok=True); f = os.path.join(b, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if not os.path.exists(f): shutil.copy(FF, f); os.chmod(f, 0o755)
    os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", ""); os.makedirs(MODELS, exist_ok=True)
    src = os.path.join(tmp, "take.wav"); run("-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-ac", "2", "-ar", "44100", src, data=x.astype(np.float32).tobytes())
    out = tempfile.mkdtemp(dir=tmp); s = Separator(log_level=logging.ERROR, model_file_dir=MODELS, output_dir=out, output_format="WAV"); s.load_model(model_filename=model); s.separate(src)
    hit = [q for q in os.listdir(out) if f"({want})" in q.lower()]
    if not hit: sys.exit(f"the model gave back {os.listdir(out)}, and none of them is '{want}'")
    return fitlen(load(os.path.join(out, hit[0])), len(x))

# ---------- step 2: a full voice
BANDS = [(80, 130), (130, 200), (200, 300), (300, 450), (450, 700), (700, 1000), (1000, 1500), (1500, 2200), (2200, 3200), (3200, 4700), (4700, 7000), (7000, 10000)]
FULL = {"low": [-3.5, 0, .5, -1, -3.5, -7.5, -10.5, -13.5, -15.5, -17.5, -20.5, -25], "high": [-14, -3, 0, -1, -3, -6.5, -9.5, -12.5, -14.5, -16.5, -19.5, -23.5]}   # how loud each band of a full, close voice is
def tone(x):
    f, _, Z = stft(x, SR, nperseg=4096); P = np.abs(Z) ** 2; E = P[(f > 100) & (f < 6000)].sum(0); P = P[:, E > np.percentile(E, 92) * 10 ** -2.2].mean(1)
    q = np.array([10 * np.log10(P[(f >= a) & (f < b)].mean() + 1e-14) for a, b in BANDS]); return q
def pitch(x):
    y = sosfilt(butter(2, [70, 500], "band", fs=SR, output="sos"), x)[::8]; r = SR // 8; n = r // 20; got = []
    top = np.percentile([np.abs(y[i:i + n]).mean() for i in range(0, len(y) - n, n)], 80)
    for i in range(0, len(y) - 2 * n, n):
        w = y[i:i + 2 * n]
        if np.abs(w).mean() < top * .6: continue
        c = np.correlate(w, w, "full")[len(w) - 1:]; a, b = r // 320, r // 70; k = a + int(np.argmax(c[a:b]))
        if c[k] > .5 * c[0]: got.append(r / k)
    return float(np.median(got)) if got else 120.
def shape(x, want, most):
    d = np.array(want) - tone(x); d -= np.average(d, weights=[0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0]); d = np.clip(np.convolve(np.pad(d, 1, "edge"), [.2, .6, .2], "valid"), -most, most); c = [np.sqrt(a * b) for a, b in BANDS]
    pts = [(30, d[0])] + list(zip(c, d)) + [(14000, d[-1])]
    return filt(x, "highpass=f=65,firequalizer=gain_entry='" + ";".join(f"entry({a:.0f},{g:.2f})" for a, g in pts) + "':delay=0.03:zero_phase=on")
def full(x, deeper=0):
    n = len(x); want = FULL["high" if pitch(x) > 160 else "low"]; x = shape(x, want, 7); x = x / (np.sqrt((x[np.abs(x) > .01] ** 2).mean() if (np.abs(x) > .01).any() else 1) + 1e-9) * .10
    if deeper: r = 2 ** ([0, -1, -1.8][deeper] / 12); x = fitlen(filt(x, f"asetrate={SR * r:.0f},aresample={SR},atempo={1 / r:.6f}"), n)
    x = filt(x, "acompressor=threshold=-24dB:ratio=2:attack=12:release=140:knee=6:makeup=1.5,acompressor=threshold=-15dB:ratio=2.5:attack=4:release=70:knee=4")
    deep = sosfilt(butter(2, [90, 280], "band", fs=SR, output="sos"), x); x = x + 1.6 * sosfilt(butter(2, [240, 1100], "band", fs=SR, output="sos"), np.tanh(deep * 5) / 5)   # small speakers cannot play the deep notes, so add their overtones: your brain fills in the rest
    x = shape(x, want, 3); return fitlen(filt(x, "deesser=i=0.25:m=0.4:f=0.55:s=o,aexciter=amount=0.8:drive=5:blend=0:freq=6500:ceil=14000"), n)
def master(x, to):
    for _ in range(2): x = filt(level(x, to), "alimiter=limit=0.80:level=0:attack=3:release=60")
    return x

# ---------- measuring
def ring(x):   # how long words hang in the air, in milliseconds. Lower is drier
    f, _, Z = stft(x, SR, nperseg=960, noverlap=720); P = np.abs(Z) ** 2; all_ = []
    for lo, hi in ((150, 400), (400, 1000), (1000, 3000), (3000, 8000)):
        e = np.convolve(10 * np.log10(P[(f >= lo) & (f < hi)].sum(0) + 1e-12), np.ones(3) / 3, "same"); top = np.percentile(e, 90); r = []
        for i in range(10, len(e) - 90):
            if e[i] > top - 8 and e[i] >= e[i - 3:i + 4].max():
                w = e[i:i + 80]; j = int(np.argmax(w < e[i] - 22))
                if j and (np.diff(w[:j]) < 1).all(): r.append((j - int(np.argmax(w < e[i] - 4))) * 5 / 18 * 60)
        if len(r) > 4: all_.append(np.percentile(r, 25))
    return round(float(np.mean(all_))) if all_ else None
def check(x):
    q = tone(x); w = np.array(FULL["high" if pitch(x) > 160 else "low"]); d = q - w; d -= d[1:11].mean(); small = sosfilt(butter(4, 180, "high", fs=SR, output="sos"), x)
    return {"ring_ms": ring(x[:SR * 90]), "tone_off_db": round(float(np.abs(d[1:11]).mean()), 1), "lost_on_small_speakers_db": round(lufs(x) - lufs(small), 1), "loudness_lufs": lufs(x)}
say = lambda n, m: print(f"{n:<8} ring {m['ring_ms'] if m['ring_ms'] is not None else '?'} ms   tone off by {m['tone_off_db']} dB   {m['loudness_lufs']} LUFS")

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("files", nargs="+"); a.add_argument("--deeper", type=int, choices=[0, 1, 2], default=0); a.add_argument("--loudness", type=float, default=-16.); a.add_argument("--compare"); a.add_argument("--check", action="store_true"); a.add_argument("--json", action="store_true"); o = a.parse_args()
    if o.check:
        for f in o.files: m = check(load(f)); print(json.dumps({f: m}) if o.json else ""); say(os.path.basename(f)[:30], m) if not o.json else None
        return
    if len(o.files) > 2: a.error("one file in, and at most one file out")
    src = os.path.abspath(o.files[0]); st, ext = os.path.splitext(src); video = ext.lower() in (".mov", ".mp4", ".m4v", ".mkv", ".webm")
    dst = os.path.abspath(o.files[1]) if len(o.files) > 1 else f"{st} (clean){ext if video or ext.lower() in ('.wav', '.m4a', '.mp3') else '.wav'}"
    if dst == src or (o.compare and os.path.abspath(o.compare) == src): sys.exit("the new file would replace your recording. Pick another name")
    raw = load(src)
    with tempfile.TemporaryDirectory() as tmp:
        x = raw
        print("taking out the room and the noise ...", flush=True); x = separate(x, ROOM, "noreverb", tmp)
    print("bringing the body back ...", flush=True); x = master(full(x, o.deeper), o.loudness)
    out = os.path.splitext(dst)[1].lower()
    if out in (".mov", ".mp4", ".m4v", ".mkv"):
        if not video: sys.exit("there is no picture in that file, so the result has to be sound: .wav, .m4a or .mp3")
        with tempfile.TemporaryDirectory() as tmp: w = os.path.join(tmp, "v.wav"); write(x, w); run("-v", "error", "-y", "-i", src, "-i", w, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", dst)
    else: write(x, dst, {".m4a": ("-c:a", "aac", "-b:a", "256k"), ".mp3": ("-c:a", "libmp3lame", "-b:a", "256k")}.get(out, ("-c:a", "pcm_s16le")))
    if o.compare: n = SR * 8; g = np.zeros(int(SR * .7), np.float32); write(np.concatenate([level(raw[:n], -18), g, level(x[:n], -18)]), o.compare)
    b, c = check(raw), check(x); say("before", b); say("after", c); print(dst)
if __name__ == "__main__": main()
