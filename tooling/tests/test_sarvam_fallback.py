#!/usr/bin/env python3
"""Test: when ElevenLabs says the credits are used up, the teaser is voiced with Sarvam and the run goes on.

    SARVAM_KEY=... python3 tooling/tests/test_sarvam_fallback.py

ElevenLabs is faked (every call answers 401 quota_exceeded), so no ElevenLabs credit is used.
Sarvam is called for real (a few short clips, about ₹1) - without SARVAM_KEY only the offline checks run.
Needs ffmpeg/ffprobe and Pillow, like the renderers.
"""
import io, json, os, subprocess, sys, tempfile, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
tmp = tempfile.mkdtemp(prefix="sarvam_test_")
os.environ["VOICE_STATE"] = os.path.join(tmp, "voice_state.json")   # never touch the real state file
os.environ["XI"] = "sk_fake_for_test"
os.environ.pop("TTS_ENGINE", None)

import tts_engine as TE
import render_reel as rr

# ---- offline checks ----
assert TE.sarvam_text("[excited] नमस्ते दोस्तों!  [serious] Last date है") == "नमस्ते दोस्तों! Last date है"
assert all(len(c) <= TE.SV_MAX for c in TE._chunks("यह एक लंबा वाक्य है। " * 400))
assert TE.CREDIT_WORDS.search('{"detail":{"status":"quota_exceeded"}}')
assert not TE.xi_exhausted()

# ---- fake ElevenLabs: credits used up; count Sarvam calls ----
real_urlopen = urllib.request.urlopen
calls = {"elevenlabs": 0, "sarvam": 0}
def fake_urlopen(req, *a, **k):
    url = req.full_url if hasattr(req, "full_url") else req
    if "elevenlabs" in url:
        calls["elevenlabs"] += 1
        body = b'{"detail":{"status":"quota_exceeded","message":"This request exceeds your quota of 0. You have 0 credits remaining."}}'
        raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, io.BytesIO(body))
    calls["sarvam"] += 1
    return real_urlopen(req, *a, **k)
urllib.request.urlopen = fake_urlopen

if not os.environ.get("SARVAM_KEY"):
    print("offline checks OK; set SARVAM_KEY to run the teaser render"); sys.exit(0)

out = os.path.join(tmp, "01_TEST_JE", "teaser.mp4"); os.makedirs(os.path.dirname(out))
spec = {"out": out, "source": "example.gov.in", "verified": True, "teaser": True, "scenes": [
    {"kind": "hook", "title": ["TEST JE", "120 POSTS"], "sub": "Junior Engineer 2026",
     "voice": "[excited] बड़ी खबर! Test Corporation ने Junior Engineer की एक सौ बीस posts निकाली हैं!"},
    {"kind": "card", "title": "Who can apply", "lines": ["B.E. / B.Tech or Diploma", "Age: 18 – 30 years"],
     "voice": "[calm] B. E., B. Tech या diploma वाले apply कर सकते हैं, age अठारह से तीस साल।"},
    {"kind": "dates", "title": "Important dates", "lines": [["Apply from", "1 Dec 2026"], ["Last date", "20 Dec 2026"]],
     "voice": "[serious] Last date है बीस December, तो देर मत कीजिए।"}]}
sp = os.path.join(tmp, "teaser_spec.json"); json.dump(spec, open(sp, "w", encoding="utf-8"), ensure_ascii=False)

def render():
    sys.argv = ["render_reel.py", sp]
    buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
    try: rr.main()
    finally: sys.stdout = old
    return json.loads(buf.getvalue().strip().splitlines()[-1])

r1 = render()
assert r1["voice"] == "sarvam", r1
assert os.path.getsize(out) > 100_000
assert TE.xi_exhausted(), "switch not remembered"
assert calls["elevenlabs"] == 1, calls          # tried once, then never again
first_sarvam = calls["sarvam"]
assert first_sarvam == len(spec["scenes"]) + 1, calls   # 3 scenes + teaser end card
audio = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                 "stream=codec_name", "-of", "csv=p=0", out]).decode().strip()
assert audio == "aac", audio

os.remove(out)
r2 = render()                                     # re-render: everything from the cache, nothing billed
assert calls["sarvam"] == first_sarvam and calls["elevenlabs"] == 1, calls
print(f"OK: teaser {r1['duration_s']} s voiced by {r1['voice']}; ElevenLabs tried once, "
      f"{first_sarvam} Sarvam clips, re-render billed nothing.  Files in {tmp}")
