#!/usr/bin/env python3
"""Voice engines for every renderer in this repo: job videos/teasers (render_reel.py, render_job_landscape.py),
GATE90 reels (render_challenge.py, render_landscape.py) and Christ's Blessings (christs-blessings/tooling/cb_common.py).

Rules (Ritu): no more ElevenLabs top-ups (29 Nov 2026); everything moves to our own DIG Voice once the paid
credits are used up (30 Nov 2026). Each renderer has a chain and moves down it when an engine is used up:
  job videos         ElevenLabs -> Sarvam AI (aditya, hi-IN) -> DIG Voice "hinglish" (lecture voice)
  GATE90             ElevenLabs -> DIG Voice "hinglish" (lecture voice; scripts are then written in Hinglish)
  Christ's Blessings ElevenLabs -> Sarvam AI (aditya, en-IN) -> DIG Voice "en-us" (Kokoro am_michael)
The run never stops for used-up credits.

- "Used up" is remembered in a small state file (env VOICE_STATE, default ~/.deewane_voice_state.json), so the
  separate render processes of one run stay on the later engine.
- TTS_ENGINE=sarvam / digvoice starts the chain at that engine (tests, or when a run already knows).
- Keys come from env only: XI (ElevenLabs), SARVAM_KEY (Sarvam), HF_TOKEN (DIG Voice Hinglish model download).
  Keys are never printed.
- Every clip is cached in <video folder>/.tts_cache by engine + text, so re-renders don't re-bill.
- DIG Voice needs `bash tooling/digvoice/setup.sh` first (only when it is going to be used).

  python3 tts_engine.py status            what is used up, which keys are set
  python3 tts_engine.py status --probe    also asks ElevenLabs how many characters are left (spends nothing)
"""
import base64, datetime, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request

STATE = os.environ.get("VOICE_STATE") or os.path.join(os.path.expanduser("~"), ".deewane_voice_state.json")
SV_SPEAKER = os.environ.get("SARVAM_SPEAKER") or "aditya"
SV_MODEL = "bulbul:v3"
SV_PACE = float(os.environ.get("SARVAM_PACE") or 1.0)
SV_MAX = 2500                                     # Sarvam's limit per request (characters)
TAG = re.compile(r"\[[A-Za-z][A-Za-z ,'\-]{0,40}\]")   # ElevenLabs v3 audio tags: [excited], [warmly] ...
CREDIT_WORDS = re.compile(r"quota|credit|exceed|insufficient|limit_reached|payment|subscription|upgrade|balance", re.I)
DIGVOICE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "digvoice")
UNKNOWN_WORDS_EXIT = 7


class Exhausted(Exception):
    """ElevenLabs says the credits are used up."""


class SarvamOut(Exception):
    """Sarvam can't be used (credits used up, or no / refused key)."""


def _state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}


def _save_state(**kw):
    st = _state(); st.update(kw)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)


def _forced():
    return os.environ.get("TTS_ENGINE", "").strip().lower()


def xi_exhausted():
    return _forced() in ("sarvam", "digvoice") or bool(_state().get("elevenlabs_exhausted"))


def sarvam_out():
    return _forced() == "digvoice" or bool(_state().get("sarvam_exhausted")) or bool(_state().get("sarvam_unusable"))


def mark_exhausted(msg, next_engine="Sarvam AI (aditya)"):
    if not _state().get("elevenlabs_exhausted"):
        _save_state(elevenlabs_exhausted=datetime.datetime.now().isoformat(timespec="minutes"),
                    elevenlabs_message=msg[:200])
    print(f"VOICE: ElevenLabs credits are used up - switched to {next_engine} for this and all later clips",
          file=sys.stderr, flush=True)


def _mark_sarvam(msg, used_up):
    if used_up:
        _save_state(sarvam_exhausted=datetime.datetime.now().isoformat(timespec="minutes"), sarvam_message=msg[:200])
        print("VOICE: Sarvam credits are used up - switched to DIG Voice for this and all later clips",
              file=sys.stderr, flush=True)
    else:
        _save_state(sarvam_unusable=msg[:200])
        print(f"VOICE WARNING: Sarvam can't be used ({msg[:120]}) - using DIG Voice for this run",
              file=sys.stderr, flush=True)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def is_credit_error(code, msg):
    """True when an HTTP error means the credits are used up."""
    return code == 402 or (code in (401, 403, 429) and bool(CREDIT_WORDS.search(msg or "")))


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


def probe_elevenlabs():
    """Characters left on the ElevenLabs plan (None if it can't be read). Spends nothing."""
    key = os.environ.get("XI")
    if not key:
        return None
    try:
        req = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key})
        d = json.loads(urllib.request.urlopen(req, timeout=30).read())
        return max(0, int(d["character_limit"]) - int(d["character_count"]))
    except Exception:
        return None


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
    err = ""
    for attempt in range(5):
        req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=json.dumps(body).encode(),
                                     headers={"api-subscription-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())["audios"]
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if is_credit_error(e.code, msg) and (e.code != 429 or attempt >= 2):
                _mark_sarvam(f"{e.code} {msg}", used_up=True); raise SarvamOut(msg)
            if e.code in (401, 403):
                _mark_sarvam(f"key refused ({e.code})", used_up=False); raise SarvamOut(msg)
            if e.code < 500 and e.code != 429:
                sys.exit(f"Sarvam error {e.code}: {msg}")
            err = f"{e.code} {msg}"
        except (urllib.error.URLError, TimeoutError) as e:
            err = str(e)
        time.sleep(3 * (attempt + 1))
    sys.exit(f"Sarvam error after 5 tries: {err}")


def sarvam(text, wav, lang="hi-IN", pace=None):
    """Write `wav` (44.1 kHz mono, like the ElevenLabs clips) for `text` with Sarvam aditya.
    lang: "hi-IN" for Hinglish (job videos), "en-IN" for English (Christ's Blessings).
    Raises SarvamOut when Sarvam can't be used (the caller moves on to DIG Voice)."""
    pace = SV_PACE if pace is None else pace
    key = os.environ.get("SARVAM_KEY")
    if not key:
        _mark_sarvam("SARVAM_KEY is not set", used_up=False); raise SarvamOut("no key")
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


# ---------------- DIG Voice (free, our own) ----------------
def _dv():
    if DIGVOICE_DIR not in sys.path:
        sys.path.insert(0, DIGVOICE_DIR)
    import digvoice
    return digvoice


def digvoice_cache_path(text, cache, kind, speed):
    h = hashlib.sha1(f"digvoice|{_dv().VOICE_TAG}|{kind}|{speed}|{text}".encode()).hexdigest()[:16]
    return os.path.join(cache, "dv_" + h + ".wav")


def digvoice_missing(texts):
    """English words the Hinglish DIG Voice can't spell yet (add them to tooling/digvoice/hinglish_words.json)."""
    return _dv().missing_words(texts)


def stop_unknown_words(texts):
    words = digvoice_missing(texts)
    print("DIGVOICE UNKNOWN WORDS: " + json.dumps(words, ensure_ascii=False), file=sys.stderr)
    print("Add a Devanagari spelling for each to tooling/digvoice/hinglish_words.json, commit, and render again.",
          file=sys.stderr, flush=True)
    sys.exit(UNKNOWN_WORDS_EXIT)


def digvoice(text, wav, kind="hinglish", speed=None):
    """Write `wav` (44.1 kHz mono). kind "hinglish" (lecture voice) or "en-us" (am_michael).
    "en-us" returns word timings [(word, start_s, end_s)]; "hinglish" raises digvoice.UnknownWords."""
    dv = _dv()
    if kind == "en-us":
        return dv.say_us(text, wav, speed=speed)
    dv.say_hinglish(text, wav, speed=speed)
    return None


# ---------------- one clip through a chain ----------------
def clip(text, cache, chain, xi=None, xi_path=None, cached_xi_ok=False,
         sv_lang="hi-IN", sv_pace=None, dv_kind="hinglish", dv_speed=None):
    """Make (or reuse) the clip for `text`, going down `chain` (e.g. ("elevenlabs", "sarvam", "digvoice")).
    xi = (key, voice, model, speed) for ElevenLabs; xi_path = its cache file. Returns (path, engine)."""
    if "elevenlabs" in chain and xi_path and os.path.exists(xi_path) and (cached_xi_ok or not xi_exhausted()):
        return xi_path, "elevenlabs"
    nxt = "Sarvam AI (aditya)" if "sarvam" in chain else "DIG Voice"
    if "elevenlabs" in chain and xi and xi[0] and not xi_exhausted():
        try:
            elevenlabs(text, xi_path + ".tmp.wav", *xi)
            os.replace(xi_path + ".tmp.wav", xi_path)
            return xi_path, "elevenlabs"
        except Exhausted as e:
            mark_exhausted(str(e), nxt)
    elif "elevenlabs" in chain and not (xi and xi[0]) and not xi_exhausted():
        mark_exhausted("no ElevenLabs key (XI not set)", nxt)
    if "sarvam" in chain and not sarvam_out():
        sp = sarvam_cache_path(text, cache, sv_lang, sv_pace)
        if os.path.exists(sp):
            return sp, "sarvam"
        try:
            sarvam(text, sp + ".tmp.wav", sv_lang, sv_pace)
            os.replace(sp + ".tmp.wav", sp)
            return sp, "sarvam"
        except SarvamOut:
            pass
    dp = digvoice_cache_path(text, cache, dv_kind, dv_speed)
    if not os.path.exists(dp):
        digvoice(text, dp + ".tmp.wav", dv_kind, dv_speed)
        os.replace(dp + ".tmp.wav", dp)
    return dp, "digvoice"


def voice_scenes(scenes, work, cache, use_api, gap, min_dur_fn, tts_fn, xi_path_fn, dur_fn, spoken_fn=None):
    """Voice every scene into work/s<i>.wav, set s["dur"], and return the engine used.
    One voice per video: if an engine runs out half-way, the whole video is re-voiced with the next one, and a
    video whose clips are all still in the ElevenLabs cache keeps that voice (no billing).
    DIG Voice (Hinglish) needs a Hindi spelling for every English word: a missing one stops the render with exit
    code 7 and the full list of missing words (add them to tooling/digvoice/hinglish_words.json, render again)."""
    def run(cached_xi_ok):
        used = set()
        for i, s in enumerate(scenes):
            p = f"{work}/s{i}.wav"; used.add(tts_fn(s["voice"], p, cache, use_api, cached_xi_ok))
            s["dur"] = max(dur_fn(p) + gap, min_dur_fn(s), s.get("min_dur", 0))
        return used
    try:
        all_xi_cached = xi_exhausted() and all(os.path.exists(xi_path_fn(s["voice"], cache)) for s in scenes)
        used = run(all_xi_cached)
        for _ in range(2):                 # an engine ran out half-way: voice it all again with the next one
            if len(used - {"silent"}) <= 1:
                break
            used = run(False)
    except Exception as e:
        if type(e).__name__ != "UnknownWords":
            raise
        stop_unknown_words([(spoken_fn or (lambda t: t))(s["voice"]) for s in scenes])
    return "+".join(sorted(used))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["status"]:
        st = _state()
        print("ElevenLabs:", ("USED UP since " + st["elevenlabs_exhausted"]) if st.get("elevenlabs_exhausted")
              else "in use (until its credits run out)")
        if "--probe" in sys.argv:
            left = probe_elevenlabs()
            print("ElevenLabs characters left:", "unknown (no key or no answer)" if left is None else left)
        print("Sarvam AI:", ("USED UP since " + st["sarvam_exhausted"]) if st.get("sarvam_exhausted")
              else f"in use after ElevenLabs (job videos, Christ's Blessings); SARVAM_KEY "
                   + ("set" if os.environ.get("SARVAM_KEY") else "NOT set"))
        print("DIG Voice: last in every chain; HF_TOKEN", "set" if os.environ.get("HF_TOKEN") else "NOT set",
              "(needed for the Hinglish voice);",
              "installed" if shutil.which("ffmpeg") and os.path.exists(DIGVOICE_DIR) else "files missing",
              "- run tooling/digvoice/setup.sh before first use")
    else:
        print(__doc__)
