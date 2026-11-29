#!/usr/bin/env python3
"""Voice engines for every renderer in this repo: job videos/teasers (render_reel.py, render_job_landscape.py),
GATE90 reels (render_challenge.py, render_landscape.py) and Christ's Blessings (christs-blessings/tooling/cb_common.py).

Rule (Ritu, 29 Nov 2026): no more ElevenLabs top-ups. Use the ElevenLabs credits that are left; as soon as
ElevenLabs reports them used up (quota_exceeded / 401 / 402 about credits), switch to Sarvam AI
(speaker "aditya", model bulbul:v3) for that clip and every later clip, and keep the run going.

- The switch is remembered in a small state file (env VOICE_STATE, default ~/.deewane_voice_state.json), so the
  separate render processes of one run all stay on Sarvam once it has happened.
- TTS_ENGINE=sarvam forces Sarvam from the start (e.g. for a test).
- Keys come from env only: XI (ElevenLabs) and SARVAM_KEY (Sarvam). Keys are never printed.
- Sarvam clips are cached next to the ElevenLabs ones (<video folder>/.tts_cache), so re-renders don't re-bill.

Check the state:  python3 tts_engine.py status
"""
import base64, datetime, hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.request

STATE = os.environ.get("VOICE_STATE") or os.path.join(os.path.expanduser("~"), ".deewane_voice_state.json")
SV_SPEAKER = os.environ.get("SARVAM_SPEAKER") or "aditya"
SV_MODEL = "bulbul:v3"
SV_PACE = float(os.environ.get("SARVAM_PACE") or 1.0)
SV_MAX = 2500                                     # Sarvam's limit per request (characters)
TAG = re.compile(r"\[[A-Za-z][A-Za-z ,'\-]{0,40}\]")   # ElevenLabs v3 audio tags: [excited], [warmly] ...
CREDIT_WORDS = re.compile(r"quota|credit|exceed|insufficient|limit_reached|payment|subscription|upgrade", re.I)


class Exhausted(Exception):
    """ElevenLabs says the credits are used up."""


def _state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}


def xi_exhausted():
    return (os.environ.get("TTS_ENGINE", "").lower() == "sarvam") or bool(_state().get("elevenlabs_exhausted"))


def mark_exhausted(msg):
    st = _state()
    if not st.get("elevenlabs_exhausted"):
        st["elevenlabs_exhausted"] = datetime.datetime.now().isoformat(timespec="minutes")
        st["elevenlabs_message"] = msg[:200]
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(st, f, indent=1)
    print("VOICE: ElevenLabs credits are used up - switched to Sarvam AI (aditya) for this and all later clips",
          file=sys.stderr, flush=True)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


# ---------------- ElevenLabs ----------------
def elevenlabs(text, wav, key, voice, model, speed):
    """Write `wav` (44.1 kHz) for `text`. Raises Exhausted when the credits are used up."""
    if model == "eleven_v3":   # expressive model: audio tags like [excited] / [serious] steer the tone
        body = {"text": text, "model_id": model, "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}
    else:
        body = {"text": text, "model_id": model,
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": speed}}
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
        data=json.dumps(body).encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
    try:
        data = urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        msg = e.read()[:500].decode("utf-8", "replace")
        if is_credit_error(e.code, msg):
            raise Exhausted(f"{e.code} {msg}")
        sys.exit(f"ElevenLabs error {e.code}: {msg[:300]}")
    open(wav + ".mp3", "wb").write(data)
    ffmpeg("-i", wav + ".mp3", wav)
    os.remove(wav + ".mp3")


# ---------------- Sarvam AI ----------------
def sarvam_text(text):
    """Text as Sarvam gets it: no ElevenLabs audio tags, single spaces."""
    return re.sub(r"\s+", " ", TAG.sub(" ", text)).strip()


def sarvam_cache_path(text, cache, lang="hi-IN", pace=None):
    pace = SV_PACE if pace is None else pace
    tag = "" if lang == "hi-IN" else f"{lang}|"          # keeps the job-video cache names unchanged
    h = hashlib.sha1(f"sarvam|{tag}{SV_SPEAKER}|{SV_MODEL}|{pace}|{sarvam_text(text)}".encode()).hexdigest()[:16]
    return os.path.join(cache, "sv_" + h + ".wav")


def _chunks(text):
    out = []
    while len(text) > SV_MAX:
        part = text[:SV_MAX]
        cut = max(part.rfind("।"), part.rfind(". "), part.rfind("? "), part.rfind("! "))
        if cut < SV_MAX // 3:
            cut = part.rfind(" ")
        if cut <= 0:
            cut = SV_MAX - 1
        out.append(text[:cut + 1].strip()); text = text[cut + 1:].strip()
    if text:
        out.append(text)
    return out


def _sarvam_request(chunk, key, lang, pace):
    body = {"text": chunk, "target_language_code": lang, "speaker": SV_SPEAKER, "model": SV_MODEL,
            "pace": pace, "speech_sample_rate": 24000, "enable_preprocessing": True}
    for attempt in range(5):
        req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=json.dumps(body).encode(),
                                     headers={"api-subscription-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())["audios"]
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code in (401, 402, 403) or (e.code == 429 and CREDIT_WORDS.search(msg) and attempt >= 2):
                sys.exit(f"STOP: Sarvam refused the request ({e.code}) - key wrong or Sarvam credits used up: {msg}")
            if e.code < 500 and e.code != 429:
                sys.exit(f"Sarvam error {e.code}: {msg}")
            err = f"{e.code} {msg}"
        except (urllib.error.URLError, TimeoutError) as e:
            err = str(e)
        time.sleep(3 * (attempt + 1))
    sys.exit(f"Sarvam error after 5 tries: {err}")


def is_credit_error(code, msg):
    """True when an ElevenLabs HTTP error means the credits are used up."""
    return code == 402 or (code in (401, 403, 429) and bool(CREDIT_WORDS.search(msg or "")))


def sarvam(text, wav, lang="hi-IN", pace=None):
    """Write `wav` (44.1 kHz mono, like the ElevenLabs clips) for `text` with Sarvam aditya.
    lang: "hi-IN" for Hinglish (job videos), "en-IN" for English (GATE90, Christ's Blessings)."""
    pace = SV_PACE if pace is None else pace
    key = os.environ.get("SARVAM_KEY")
    if not key:
        sys.exit("STOP: ElevenLabs credits are used up and SARVAM_KEY is not set - "
                 "add the Sarvam key to the cloud routine's environment")
    parts = []
    for j, chunk in enumerate(_chunks(sarvam_text(text))):
        for k, b64 in enumerate(_sarvam_request(chunk, key, lang, pace)):
            p = f"{wav}.{j}_{k}.part.wav"
            open(p, "wb").write(base64.b64decode(b64)); parts.append(p)
    if not parts:
        sys.exit("Sarvam returned no audio")
    ins = sum((["-i", p] for p in parts), [])
    flt = "".join(f"[{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,aresample=44100,aformat=channel_layouts=mono[o]"
    ffmpeg(*ins, "-filter_complex", flt, "-map", "[o]", wav)
    for p in parts:
        os.remove(p)


if __name__ == "__main__":
    if sys.argv[1:2] == ["status"]:
        st = _state()
        print("ElevenLabs:", ("USED UP since " + st["elevenlabs_exhausted"]) if st.get("elevenlabs_exhausted")
              else "in use (until its credits run out)")
        print(f"Then: Sarvam AI {SV_SPEAKER} / {SV_MODEL}; SARVAM_KEY", "set" if os.environ.get("SARVAM_KEY") else "NOT set")
    else:
        print(__doc__)
