"""Even out loudness INSIDE one voice clip (phrase by phrase), as a step after tts.py leveled().

Why (Ritu, 14 Dec 2026): sudden loud/soft changes are tiring in long lectures. leveled() already makes every clip
the same loudness (L27: neighbour clips differ by 0.2 dB median), but inside one clip IndicF5 sometimes says one
phrase much softer or louder than the rest (L27: 35 of 246 clips have phrases >= 4 dB apart).

What it does: cuts the clip at its own pauses (>= 0.12 s of near-silence), measures each phrase (voiced RMS),
and moves only the EXCESS beyond +/-KEEP dB from the clip's level back towards it (natural emphasis up to KEEP dB
stays). Gain changes happen inside the pauses, ramped over 40 ms, so there is no pumping inside words.
Only phrases of 0.25 s or more with a clear pitch (real words, not breaths or clicks) are ever made louder;
loud phrases from 0.1 s are brought down. Max correction MAXC dB.

  phrase_level.py IN.wav OUT.wav          one clip
  phrase_level.py --dir IN_DIR OUT_DIR    every *.wav
"""
import glob, os, sys
import numpy as np, soundfile as sf

KEEP, MAXC, FRAME = 1.5, 6.0, 0.02


def _rms_db(s):
    return 20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9)


def phrases(x, sr, min_gap=0.12):
    """[(start, end)] sample ranges of the spoken phrases"""
    f = int(sr * FRAME); n = len(x) // f
    if n < 3: return [(0, len(x))]
    rms = np.sqrt((x[: n * f].reshape(n, f) ** 2).mean(1) + 1e-12)
    quiet = rms < rms.max() * 10 ** (-32 / 20)
    out, start, i = [], None, 0
    while i < n:
        if not quiet[i]:
            if start is None: start = i
            i += 1; continue
        j = i
        while j < n and quiet[j]: j += 1
        if start is not None and ((j - i) * FRAME >= min_gap or j == n):
            out.append((start * f, i * f)); start = None
        i = j
    if start is not None: out.append((start * f, len(x)))
    return out or [(0, len(x))]


def voiced_db(s, sr):
    f = max(1, int(sr * FRAME)); fr = s[: len(s) // f * f].reshape(-1, f)
    if not len(fr): return None
    r = np.sqrt((fr ** 2).mean(1) + 1e-12)
    v = r[r > r.max() * 10 ** (-30 / 20)]
    return 20 * np.log10(np.sqrt((v ** 2).mean()) + 1e-9) if v.size else None


def voiced_share(s, sr):
    """share of 40 ms frames with a clear pitch (75-400 Hz autocorrelation peak > 0.45): real words have it,
    breaths, clicks and hiss do not - only voiced phrases may be made louder"""
    f = int(sr * 0.04); n = len(s) // f
    if n == 0: return 0.0
    lo, hi = int(sr / 400), int(sr / 75)
    e = np.sqrt((s[: n * f].reshape(n, f) ** 2).mean(1)); top = e.max() + 1e-9
    good = 0; cnt = 0
    for k in range(n):
        fr = s[k * f:(k + 1) * f]
        if e[k] < top * 10 ** (-25 / 20): continue
        cnt += 1
        fr = fr - fr.mean(); ac = np.correlate(fr, fr, "full")[f - 1:]
        if ac[0] <= 0: continue
        if ac[lo:hi].max() / ac[0] > 0.45: good += 1
    return good / cnt if cnt else 0.0


def even(x, sr):
    ps = phrases(x, sr)
    if len(ps) < 2: return x, []
    lv = [voiced_db(x[a:b], sr) if (b - a) >= 0.1 * sr else None for a, b in ps]
    ok = [(b - a, v) for (a, b), v in zip(ps, lv) if v is not None and (b - a) >= 0.25 * sr]
    if len(ok) < 2: return x, []
    w = np.array([d for d, _ in ok], float); v = np.array([q for _, q in ok])
    ref = 20 * np.log10(np.sqrt((w * 10 ** (v / 10)).sum() / w.sum()))      # duration-weighted clip level
    gains_db = []
    for (a, b), q in zip(ps, lv):
        if q is None: gains_db.append(0.0); continue
        d = q - ref
        c = 0.0 if abs(d) <= KEEP else -np.sign(d) * min(abs(d) - KEEP, MAXC)
        if c > 0 and ((b - a) < 0.25 * sr or voiced_share(x[a:b], sr) < 0.5):
            c = 0.0                     # never make a breath, click or very short sound louder (short loud ones may be cut)
        gains_db.append(c)
    if not any(gains_db): return x, gains_db
    g = np.ones(len(x), np.float32)
    ramp = int(0.04 * sr)
    # gain per phrase; between phrases, ramp from one gain to the next in the middle of the pause
    for k, ((a, b), c) in enumerate(zip(ps, gains_db)):
        g[a:b] = 10 ** (c / 20)
    bounds = [0] + [(ps[k][1] + ps[k + 1][0]) // 2 for k in range(len(ps) - 1)] + [len(x)]
    for k, (a, b) in enumerate(ps):
        lo, hi = bounds[k], bounds[k + 1]
        g[lo:a] = 10 ** (gains_db[k] / 20); g[b:hi] = 10 ** (gains_db[k] / 20)
    for k in range(len(ps) - 1):
        m = bounds[k + 1]; lo, hi = max(0, m - ramp // 2), min(len(x), m + ramp // 2)
        g[lo:hi] = np.linspace(10 ** (gains_db[k] / 20), 10 ** (gains_db[k + 1] / 20), hi - lo)
    y = x * g
    pk = np.abs(y).max()
    if pk > 0.89: y *= 0.89 / pk                       # same peak ceiling as leveled()
    return y.astype(np.float32), gains_db


def run(i, o):
    x, sr = sf.read(i, dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    y, gd = even(x, sr)
    sf.write(o, y, sr)
    return gd


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--dir":
        os.makedirs(a[2], exist_ok=True); n = 0
        for p in sorted(glob.glob(os.path.join(a[1], "*.wav"))):
            gd = run(p, os.path.join(a[2], os.path.basename(p)))
            n += any(gd)
        print("evened", n, "clips")
    else:
        print(run(a[0], a[1]))
