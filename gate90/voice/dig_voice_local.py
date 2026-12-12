#!/usr/bin/env python3
"""GATE90 reels: voice a reel spec with the local DIG Voice app (Hinglish lecture voice) on this laptop.

Since 13 Dec 2026 the GATE90 reel runs on the owner's laptop and its voice is DIG Voice (no ElevenLabs).
This script puts one DIG Voice clip per scene into the renderer's clip cache, so
tooling/scripts/render_challenge.py renders with them and never calls ElevenLabs.
Steps and rules: gate90/VOICE_DIG_LOCAL.md.

  py -I gate90\\voice\\dig_voice_local.py <spec.json>            make the clips (waits for the DIG Voice app)
  py -I gate90\\voice\\dig_voice_local.py <spec.json> --check    only check: words, cache; makes nothing
  py -I gate90\\voice\\dig_voice_local.py say "<line>"            show the Devanagari text the voice will get

Run it from the SAME folder you will run the renderer in: spec "out" is relative to the working folder and the
renderer's cache is <folder of out>/.tts_cache.

The spec must have "welcome": false (the renderer's welcome line is English) and an "end_voice" in Hinglish.
Voice lines: Hindi in Devanagari, English technical words in Latin letters (they are spelled into Devanagari
with hinglish_words.json; a word missing there stops the run with exit code 7 and the list).
An optional ElevenLabs-style tag at the start sets the delivery: [excited] [warm] [calm] [serious] [curious].

Exit codes: 0 ok, 2 bad spec, 3 DIG Voice app not working, 4 a clip failed, 7 unknown English words.
"""
import hashlib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import hindi_text  # noqa: E402

CFG = json.load(open(os.path.join(REPO, "tooling", "config.json"), encoding="utf-8"))
LV = os.path.join(os.path.expanduser("~"), "LocalVoice", "dig_voice")          # the DIG Voice PC app
JOBS = os.path.join(LV, "jobs")
PY312 = os.path.join(os.path.expanduser("~"), "ToonStudio", "tools", "py312", "python.exe")
FFDIR = os.path.join(os.path.expanduser("~"), "ToonStudio", "tools", "ffmpeg", "ffmpeg-9.0.2-essentials_build", "bin")
SPEED = 1.07                      # lecture speed
TAG_STYLE = {"excited": "excited", "confident": "explain", "calm": "calm", "serious": "serious", "warmly": "warm",
             "warm": "warm", "curious": "question", "happy": "warm"}
TIMEOUT_S = 45 * 60


def ffmpeg():
    exe = os.path.join(FFDIR, "ffmpeg.exe")
    return exe if os.path.exists(exe) else "ffmpeg"


def cache_name(text):
    """exactly the cache file name tts() in render_challenge.py looks for"""
    voice = os.environ.get("VOICE_ID") or CFG["voice_id"]
    speed = float(os.environ.get("SPEED") or CFG.get("speed", 1.1))
    return hashlib.sha1(f"{voice}|{speed}|{CFG['tts_model']}|{text}".encode()).hexdigest()[:16] + ".wav"


def spoken(line):
    """script line -> (Devanagari text for the voice, style, unknown English words)"""
    tags = [t.strip().lower() for t in re.findall(r"\[([A-Za-z ]+)\]", line)]
    style = next((TAG_STYLE[t] for t in tags if t in TAG_STYLE), None) or ("question" if line.rstrip().endswith("?") else "calm")
    dev, unknown = hindi_text.to_devanagari(line)
    return dev, style, unknown


def worker_alive():
    try:
        st = json.load(open(os.path.join(LV, "status.json"), encoding="utf-8"))
        return time.time() - st.get("heartbeat", 0) < 60, st
    except Exception:
        return False, {}


def start_worker():
    """same start as the DIG Voice app's own ensure_worker() (only when no worker is running)"""
    subprocess.Popen([PY312, "-I", "-W", "ignore", os.path.join(LV, "worker.py")], cwd=LV,
                     creationflags=0x08000000, stdout=subprocess.DEVNULL,
                     stderr=open(os.path.join(LV, "worker_errors.txt"), "a"))
    for _ in range(30):
        time.sleep(2)
        if worker_alive()[0]:
            return True
    return False


def main(spec_path, check_only):
    spec = json.load(open(spec_path, encoding="utf-8"))
    if spec.get("welcome", True):
        sys.exit("SPEC: set \"welcome\": false (the renderer's welcome line is English; open with the hook)")
    if not spec.get("end_voice"):
        sys.exit("SPEC: add a Hinglish \"end_voice\" (the renderer's default end line is English)")
    lines = [s["voice"] for s in spec["scenes"]] + [spec["end_voice"]]
    cache = os.path.join(os.path.dirname(os.path.abspath(spec["out"])), ".tts_cache")
    os.makedirs(cache, exist_ok=True)

    items, unknown, todo = [], {}, []
    for i, line in enumerate(lines, 1):
        dev, style, unk = spoken(line)
        for w in unk:
            unknown.setdefault(w.lower(), w)
        target = os.path.join(cache, cache_name(line))
        items.append(dict(n=i, line=line, text=dev, style=style, target=target, ready=os.path.exists(target)))
    if unknown:
        print("DIGVOICE UNKNOWN WORDS: " + json.dumps(sorted(unknown.values(), key=str.lower), ensure_ascii=False))
        print("Add a Devanagari spelling for each to gate90/voice/hinglish_words.json and run again.")
        sys.exit(7)
    todo = [it for it in items if not it["ready"]]
    if check_only:
        for it in items:
            print(f"{it['n']:02d} [{it['style']}] {'ready' if it['ready'] else 'MISSING'}: {it['text']}")
        sys.exit(4 if todo else 0)

    if todo:
        alive, _ = worker_alive()
        if not alive and not start_worker():
            sys.exit("STOP: the DIG Voice app's worker is not running and could not be started (open DIG Voice)")
        if os.path.exists(os.path.join(LV, "PAUSE")):
            print("NOTE: the DIG Voice queue is paused (dig_voice\\PAUSE); waiting for it to resume", flush=True)
        name = "gate90_" + os.path.splitext(os.path.basename(spec["out"]))[0] + "_" + time.strftime("%H%M%S")
        job = {"name": name, "items": [{"text": it["text"], "style": it["style"], "speed": SPEED,
                                        "out": it["target"] + ".24k.wav"} for it in todo]}
        tmp = os.path.join(JOBS, name + ".json.tmp")
        json.dump(job, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(JOBS, name + ".json"))
        print(f"queued {len(todo)} clip(s) as DIG Voice job {name}", flush=True)
        t0 = time.time()
        while True:
            if all(os.path.exists(it["target"] + ".24k.wav") for it in todo):
                break
            if os.path.exists(os.path.join(JOBS, "failed", name + ".json")):
                sys.exit(f"STOP: DIG Voice could not make some clips (see {JOBS}\\failed\\{name}.json)")
            if time.time() - t0 > TIMEOUT_S:
                sys.exit("STOP: DIG Voice did not finish within 45 minutes (lecture jobs ahead in the queue?)")
            if not worker_alive()[0] and not start_worker():
                sys.exit("STOP: the DIG Voice worker stopped")
            time.sleep(5)
        # 24 kHz -> 44.1 kHz mono, loudness levelled (like the lectures), into the renderer's cache
        for it in todo:
            src = it["target"] + ".24k.wav"
            subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", src, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                            "-ar", "44100", "-ac", "1", it["target"]], check=True)
            os.remove(src)
    with open(os.path.splitext(os.path.abspath(spec["out"]))[0] + "_voice.json", "w", encoding="utf-8") as f:
        json.dump([{k: it[k] for k in ("n", "line", "text", "style")} | {"file": os.path.basename(it["target"])}
                   for it in items], f, ensure_ascii=False, indent=1)
    print(f"OK: {len(items)} DIG Voice clips ready in {cache} ({len(todo)} new)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["say"] and len(a) > 1:
        d, s, u = spoken(" ".join(a[1:]))
        print(f"[{s}] {d}"); print("unknown:", u) if u else None
    elif a:
        main(a[0], "--check" in a)
    else:
        print(__doc__)
