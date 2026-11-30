#!/usr/bin/env python3
"""Test the whole voice chain down to DIG Voice, with no paid voice used at all:
  1. GATE90 reel: ElevenLabs "used up" -> DIG Voice lecture voice (Hinglish script).
  2. Job teaser: ElevenLabs and Sarvam "used up" -> DIG Voice lecture voice.
  3. A line with an English word DIG Voice can't spell stops with exit code 7 and lists the word.
  4. Christ's Blessings Short: ElevenLabs and Sarvam "used up" -> DIG Voice en-us (am_michael), captions in order.
  5. Re-renders use the cache (no new voice work).

    python3 tooling/tests/test_sarvam_fallback_gate90_cb.py
ElevenLabs and Sarvam are faked (every call answers "credits used up"). DIG Voice runs for real on CPU
(bash tooling/digvoice/setup.sh first; HF_TOKEN, or DIGVOICE_INDICF5_DIR / DIGVOICE_VOCOS_DIR pointing at
local model copies). Takes ~5-10 min on CPU.
"""
import io, json, os, subprocess, sys, tempfile, time, types, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tooling", "scripts"))
sys.path.insert(0, os.path.join(REPO, "christs-blessings", "tooling"))
tmp = tempfile.mkdtemp(prefix="voice_chain_test_")
os.environ["VOICE_STATE"] = os.path.join(tmp, "voice_state.json")
os.environ["XI"] = "sk_fake_for_test"
os.environ["SARVAM_KEY"] = "fake_for_test"
os.environ.pop("TTS_ENGINE", None)
os.environ["HOME"] = os.environ["USERPROFILE"] = tmp          # cb_common caches under ~/.cache/cb_tts

try:
    import scipy.signal  # noqa: F401
except ImportError:                                            # stand-in for the music filter, test only
    import numpy as np
    def lfilter(b, a, x, axis=0):
        y = np.zeros_like(x); prev = np.zeros(x.shape[1:], x.dtype)
        for i in range(x.shape[0]):
            prev = b[0] * x[i] - a[1] * prev; y[i] = prev
        return y
    sig = types.ModuleType("scipy.signal"); sig.lfilter = lfilter
    sp_ = types.ModuleType("scipy"); sp_.signal = sig
    sys.modules["scipy"] = sp_; sys.modules["scipy.signal"] = sig

calls = {"elevenlabs": 0, "sarvam": 0}
real_urlopen = urllib.request.urlopen
def fake_urlopen(req, *a, **k):
    url = req.full_url if hasattr(req, "full_url") else req
    for name in calls:
        if ("elevenlabs" if name == "elevenlabs" else "sarvam.ai") in url:
            calls[name] += 1
            body = b'{"detail":{"status":"quota_exceeded","message":"0 credits remaining"}}'
            raise urllib.error.HTTPError(url, 402 if name == "sarvam" else 401, "x", {}, io.BytesIO(body))
    return real_urlopen(req, *a, **k)
urllib.request.urlopen = fake_urlopen

def run_main(mod, spec_path):
    sys.argv = ["x", spec_path]
    buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
    try: mod.main() if mod.main.__code__.co_argcount == 0 else mod.main(spec_path)
    finally: sys.stdout = old
    out = buf.getvalue().strip().splitlines()
    return json.loads(out[-1]) if out and out[-1].startswith("{") else {}

def has_audio(p):
    return subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                    "stream=codec_name", "-of", "csv=p=0", p]).decode().strip() == "aac"

def dv_files(folder):
    return sorted(f for f in os.listdir(folder) if f.startswith("dv_") and f.endswith(".wav")) if os.path.isdir(folder) else []

import tts_engine as TE, render_challenge as rc, render_reel as rr

# ---- 1. GATE90 reel -> DIG Voice (lecture voice), no Sarvam ----
t0 = time.time()
out1 = os.path.join(tmp, "gate90", "reel.mp4"); os.makedirs(os.path.dirname(out1))
spec1 = {"out": out1, "welcome": False, "end_voice": "[warmly] सारे links के लिए comment कीजिए GATE ninety.",
         "scenes": [
    {"kind": "hook", "title": ["DAY 1", "GATE ME"], "sub": "Engineering Mechanics",
     "voice": "[excited] GATE M. E. ninety days challenge का पहला दिन आज से शुरू!"},
    {"kind": "card", "title": "Today's topic", "lines": ["Statics", "Trusses", "Friction"],
     "voice": "आज का subject है Engineering Mechanics, और topic है trusses और friction।"}]}
p1 = os.path.join(tmp, "gate90_spec.json"); json.dump(spec1, open(p1, "w", encoding="utf-8"), ensure_ascii=False)
miss = TE.digvoice_missing([s["voice"] for s in spec1["scenes"]] + [spec1["end_voice"]])
assert not miss, f"add these words first: {miss}"
r1 = run_main(rc, p1)
assert r1.get("voice") == "digvoice", r1
assert os.path.getsize(out1) > 100_000 and has_audio(out1)
assert calls == {"elevenlabs": 1, "sarvam": 0}, calls          # GATE90 never asks Sarvam
print(f"1. GATE90 reel OK: {r1['duration_s']} s, DIG Voice, {time.time()-t0:.0f} s", flush=True)

# ---- 2. Job teaser -> Sarvam used up -> DIG Voice ----
t0 = time.time()
out2 = os.path.join(tmp, "job", "teaser.mp4"); os.makedirs(os.path.dirname(out2))
spec2 = {"out": out2, "source": "example.gov.in", "teaser": True, "scenes": [
    {"kind": "hook", "title": ["TEST JE", "120 POSTS"], "sub": "Junior Engineer 2026",
     "voice": "[excited] बड़ी खबर! Junior Engineer की एक सौ बीस posts निकली हैं!"}]}
p2 = os.path.join(tmp, "job_spec.json"); json.dump(spec2, open(p2, "w", encoding="utf-8"), ensure_ascii=False)
need = TE.digvoice_missing([spec2["scenes"][0]["voice"], rr.TEASER_END["voice"]])
assert not need, f"add these words first: {need}"
r2 = run_main(rr, p2)
assert r2.get("voice") == "digvoice", r2
assert calls["sarvam"] == 1 and TE.sarvam_out(), calls         # Sarvam tried once, then remembered as used up
assert os.path.getsize(out2) > 100_000 and has_audio(out2)
print(f"2. Job teaser OK: {r2['duration_s']} s, Sarvam used up -> DIG Voice, {time.time()-t0:.0f} s", flush=True)

# ---- 3. unknown English word -> exit 7 with the list ----
spec3 = dict(spec2, out=os.path.join(tmp, "job3", "t.mp4"), scenes=[dict(spec2["scenes"][0],
             voice="[calm] यह zyxwordx test है।")])
os.makedirs(os.path.dirname(spec3["out"]))
p3 = os.path.join(tmp, "job3_spec.json"); json.dump(spec3, open(p3, "w", encoding="utf-8"), ensure_ascii=False)
err = io.StringIO(); olderr = sys.stderr; sys.stderr = err
try:
    run_main(rr, p3); code = 0
except SystemExit as e:
    code = e.code
finally:
    sys.stderr = olderr
assert code == TE.UNKNOWN_WORDS_EXIT and "zyxwordx" in err.getvalue(), (code, err.getvalue())
print("3. Unknown word stops with exit 7 and names it: OK", flush=True)

# ---- 4. Christ's Blessings Short -> DIG Voice en-us ----
t0 = time.time()
import cb_common as cb, render_short as rs
out4 = os.path.join(tmp, "cb", "s1.mp4"); os.makedirs(os.path.dirname(out4))
spec4 = {"id": "s1", "template": "A", "scene": "dawn_lake", "seed": 15, "music_key": "G",
         "cover": ["This is", "the day"], "out": out4, "segments": [
    {"role": "hook", "text": "If you woke up already dreading this week, give me one minute."},
    {"role": "ref", "text": "Psalm 118, verse 24.", "label": "Psalm 118:24"},
    {"role": "verse", "text": "This is the day which the LORD hath made; we will rejoice and be glad in it.",
     "label": "Psalm 118:24"},
    {"role": "prayer", "text": "Lord, this is Your day before it is mine. Walk into it ahead of me. Amen."}]}
p4 = os.path.join(tmp, "cb_spec.json"); json.dump(spec4, open(p4, "w", encoding="utf-8"))
before = dict(calls)
run_main(rs, p4)
assert os.path.getsize(out4) > 100_000 and has_audio(out4)
assert calls == before, (before, calls)                       # both paid engines already known to be used up
assert len(dv_files(cb.CACHE)) == len(spec4["segments"]), dv_files(cb.CACHE)
caps = json.load(open(out4.replace(".mp4", "_caps.json")))
assert caps and all(c["t1"] > c["t0"] for c in caps) and all(a["t0"] <= b["t0"] for a, b in zip(caps, caps[1:])), caps
print(f"4. Christ's Blessings Short OK: DIG Voice am_michael, {len(caps)} captions, {time.time()-t0:.0f} s", flush=True)

# ---- 5. re-renders come from the cache ----
t0 = time.time()
n1, n2, n4 = (len(dv_files(os.path.join(os.path.dirname(o), ".tts_cache"))) for o in (out1, out2, out4))
for o in (out1, out2, out4):
    os.remove(o)
run_main(rc, p1); run_main(rr, p2); run_main(rs, p4)
assert (n1, n2) == tuple(len(dv_files(os.path.join(os.path.dirname(o), ".tts_cache"))) for o in (out1, out2))
assert calls == before, calls
print(f"5. Re-renders from cache OK ({time.time()-t0:.0f} s).  Files in {tmp}")
