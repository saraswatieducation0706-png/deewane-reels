#!/usr/bin/env python3
"""Test: when ElevenLabs says the credits are used up, a GATE90 reel and a Christ's Blessings Short are voiced
with Sarvam AI (aditya, English) and nothing stops.

    SARVAM_KEY=... python3 tooling/tests/test_sarvam_fallback_gate90_cb.py

ElevenLabs is faked (every call answers 401 quota_exceeded), so no ElevenLabs credit is used.
Sarvam is called for real (about 10 short clips, ~₹2). Needs ffmpeg/ffprobe, Pillow and numpy
(scipy too; if it is missing, a tiny stand-in for scipy.signal.lfilter is used for the music).
"""
import io, json, os, subprocess, sys, tempfile, types, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tooling", "scripts"))
sys.path.insert(0, os.path.join(REPO, "christs-blessings", "tooling"))
tmp = tempfile.mkdtemp(prefix="sarvam_test2_")
os.environ["VOICE_STATE"] = os.path.join(tmp, "voice_state.json")
os.environ["XI"] = "sk_fake_for_test"
os.environ.pop("TTS_ENGINE", None)
os.environ["HOME"] = os.environ["USERPROFILE"] = tmp          # cb_common caches under ~/.cache/cb_tts

try:
    import scipy.signal  # noqa: F401
except ImportError:                                            # local stand-in, only for this test
    import numpy as np
    def lfilter(b, a, x, axis=0):
        y = np.zeros_like(x); prev = np.zeros(x.shape[1:], x.dtype)
        for i in range(x.shape[0]):
            prev = b[0] * x[i] - a[1] * prev; y[i] = prev
        return y
    sig = types.ModuleType("scipy.signal"); sig.lfilter = lfilter
    sp_ = types.ModuleType("scipy"); sp_.signal = sig
    sys.modules["scipy"] = sp_; sys.modules["scipy.signal"] = sig

if not os.environ.get("SARVAM_KEY"):
    sys.exit("set SARVAM_KEY to run this test")

real_urlopen = urllib.request.urlopen
calls = {"elevenlabs": 0, "sarvam": 0}
def fake_urlopen(req, *a, **k):
    url = req.full_url if hasattr(req, "full_url") else req
    if "elevenlabs" in url:
        calls["elevenlabs"] += 1
        body = b'{"detail":{"status":"quota_exceeded","message":"You have 0 credits remaining."}}'
        raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, io.BytesIO(body))
    calls["sarvam"] += 1
    return real_urlopen(req, *a, **k)
urllib.request.urlopen = fake_urlopen

def run_main(mod, spec_path, argv0):
    sys.argv = [argv0, spec_path]
    buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
    try: mod.main() if mod.main.__code__.co_argcount == 0 else mod.main(spec_path)
    finally: sys.stdout = old
    return buf.getvalue()

def has_audio(p):
    return subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                    "stream=codec_name", "-of", "csv=p=0", p]).decode().strip() == "aac"

# ---- GATE90 reel (render_challenge.py) ----
import tts_engine as TE, render_challenge as rc
out1 = os.path.join(tmp, "gate90", "reel.mp4"); os.makedirs(os.path.dirname(out1))
spec1 = {"out": out1, "welcome": False, "scenes": [
    {"kind": "hook", "title": ["DAY 1", "GATE ME"], "sub": "Engineering Mechanics",
     "voice": "Day one of the GATE M. E. ninety days challenge starts today! Let's start strong."},
    {"kind": "card", "title": "Today's topic", "lines": ["Statics", "Trusses", "Friction"],
     "voice": "Today's subject is Engineering Mechanics: statics, trusses, and friction."}]}
p1 = os.path.join(tmp, "gate90_spec.json"); json.dump(spec1, open(p1, "w", encoding="utf-8"))
r1 = json.loads(run_main(rc, p1, "render_challenge.py").strip().splitlines()[-1])
assert r1["voice"] == "sarvam", r1
assert os.path.getsize(out1) > 100_000 and has_audio(out1)
assert TE.xi_exhausted() and calls["elevenlabs"] == 1, calls
g90_sv = calls["sarvam"]
assert g90_sv == 3, calls                                   # 2 scenes + end card
print(f"GATE90 reel OK: {r1['duration_s']} s, voice {r1['voice']}, {g90_sv} Sarvam clips")

# ---- Christ's Blessings Short (render_short.py) ----
import cb_common as cb, render_short as rs
assert cb.TE is TE
out2 = os.path.join(tmp, "cb", "s1.mp4"); os.makedirs(os.path.dirname(out2))
spec2 = {"id": "s1", "template": "A", "scene": "dawn_lake", "seed": 15, "music_key": "G",
         "cover": ["This is", "the day"], "out": out2, "segments": [
    {"role": "hook", "text": "If you woke up already dreading this week, give me one minute."},
    {"role": "ref", "text": "Psalm 118, verse 24.", "label": "Psalm 118:24"},
    {"role": "verse", "text": "This is the day which the LORD hath made; we will rejoice and be glad in it.",
     "label": "Psalm 118:24"},
    {"role": "prayer", "text": "Lord, this is Your day before it is mine. Walk into it ahead of me. Amen."}]}
p2 = os.path.join(tmp, "cb_spec.json"); json.dump(spec2, open(p2, "w", encoding="utf-8"))
run_main(rs, p2, "render_short.py")
assert os.path.getsize(out2) > 100_000 and has_audio(out2)
assert calls["elevenlabs"] == 1, calls                      # already switched: ElevenLabs never asked again
cb_sv = calls["sarvam"] - g90_sv
assert cb_sv == len(spec2["segments"]), calls
caps = json.load(open(out2.replace(".mp4", "_caps.json")))
assert caps and all(c["t1"] > c["t0"] for c in caps), caps
assert all(a["t0"] <= b["t0"] for a, b in zip(caps, caps[1:])), "captions out of order"
print(f"Christ's Blessings Short OK: {len(caps)} captions, {cb_sv} Sarvam clips")

# ---- re-render: nothing billed again ----
before = dict(calls)
os.remove(out1); run_main(rc, p1, "render_challenge.py")
os.remove(out2); run_main(rs, p2, "render_short.py")
assert calls == before, (before, calls)
print(f"Re-renders billed nothing.  Files in {tmp}")
