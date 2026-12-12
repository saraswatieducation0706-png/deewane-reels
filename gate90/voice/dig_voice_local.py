#!/usr/bin/env python3
"""GATE90 reels: voice a reel spec on this laptop with the DIG Voice English reel voice (Indian male, free model).

Owner's decision (13 Dec 2026): GATE90 reels use an ENGLISH script and an Indian male English voice from a free
model, and the reel gets preference over the lecture voice. Voice settings: gate90/voice/voice_en.json
(Kokoro-82M, Apache-2.0). Steps and rules: gate90/VOICE_DIG_LOCAL.md.

  py -I gate90\\voice\\dig_voice_local.py <spec.json>            make the clips
  py -I gate90\\voice\\dig_voice_local.py <spec.json> --check    list lines and which clips are ready
  py -I gate90\\voice\\dig_voice_local.py <spec.json> --redo N   make line N again (1 = first line)

Run it from the SAME folder you will run the renderer in: spec "out" is relative to the working folder and the
renderer's cache is <folder of out>/.tts_cache. The renderer's fixed English WELCOME and END lines are voiced
too (unless the spec has "welcome": false / its own "end_voice").

Preference over lectures: the reel voice does not wait in the lecture queue (LocalVoice\\dig_voice\\jobs). While
it speaks, the lecture worker is paused (dig_voice\\PAUSE, made and removed by this script only if it was not
already there), so the reel gets the graphics card first; lectures continue from the same clip afterwards.

Exit codes: 0 ok, 2 bad spec, 4 a clip failed.
"""
import ast, hashlib, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CFG = json.load(open(os.path.join(REPO, "tooling", "config.json"), encoding="utf-8"))
VOICE = json.load(open(os.path.join(HERE, "voice_en.json"), encoding="utf-8"))
RENDERER = os.path.join(REPO, "tooling", "scripts", "render_challenge.py")
PAUSE = os.path.join(os.path.expanduser("~"), "LocalVoice", "dig_voice", "PAUSE")
FFDIR = os.path.join(os.path.expanduser("~"), "ToonStudio", "tools", "ffmpeg", "ffmpeg-9.0.2-essentials_build", "bin")


def ffmpeg():
    exe = os.path.join(FFDIR, "ffmpeg.exe")
    return exe if os.path.exists(exe) else "ffmpeg"


def cache_name(text):
    """exactly the cache file name tts() in render_challenge.py looks for"""
    voice = os.environ.get("VOICE_ID") or CFG["voice_id"]
    speed = float(os.environ.get("SPEED") or CFG.get("speed", 1.1))
    return hashlib.sha1(f"{voice}|{speed}|{CFG['tts_model']}|{text}".encode()).hexdigest()[:16] + ".wav"


def renderer_lines():
    """the voice text of WELCOME and END in render_challenge.py (read, not imported)"""
    out = {}
    for node in ast.parse(open(RENDERER, encoding="utf-8").read()).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("WELCOME", "END"):
            for kw in node.value.keywords:
                if kw.arg == "voice":
                    out[node.targets[0].id] = ast.literal_eval(kw.value)
    return out


def spec_lines(spec):
    fixed = renderer_lines()
    lines = ([fixed["WELCOME"]] if spec.get("welcome", True) else [])
    lines += [s["voice"] for s in spec["scenes"]]
    lines.append(spec.get("end_voice") or fixed["END"])
    return lines


def ready(target):
    tag = target + ".voice"
    return os.path.exists(target) and os.path.exists(tag) and open(tag).read().strip() == VOICE["voice_tag"]


def speak(items):
    """make 24 kHz clips with the reel voice, lecture worker paused meanwhile"""
    made_pause = False
    if os.path.isdir(os.path.dirname(PAUSE)) and not os.path.exists(PAUSE):
        open(PAUSE, "w").write("GATE90 reel voice has preference (made by gate90/voice/dig_voice_local.py)\n")
        made_pause = True
    try:
        eng = VOICE.get(VOICE["engine"], VOICE)            # settings block of the chosen engine
        clips = [dict(text=it["line"], out=it["target"] + ".24k.wav") for it in items]
        if VOICE["engine"] == "parler":
            job = dict(speaker=eng["speaker"], description=eng.get("description"), device=eng.get("device", "cpu"),
                       seed=eng.get("seed", 7), items=clips)
            script = "parler_say.py"
        else:
            job = dict(voice=eng["voice"], lang=eng["lang"], speed=eng["speed"], items=clips)
            script = "kokoro_say.py"
        jf = os.path.join(tempfile.gettempdir(), "gate90_voice_job.json")
        json.dump(job, open(jf, "w", encoding="utf-8"), ensure_ascii=False)
        py = os.path.expandvars(eng["python"])
        r = subprocess.run([py, "-I", "-W", "ignore", os.path.join(HERE, script), jf])
        if r.returncode:
            sys.exit(4)
    finally:
        if made_pause and os.path.exists(PAUSE):
            os.remove(PAUSE)
    for it in items:
        src = it["target"] + ".24k.wav"
        subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", src, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ar", "44100", "-ac", "1", it["target"]], check=True)
        os.remove(src)
        open(it["target"] + ".voice", "w").write(VOICE["voice_tag"])


def main(spec_path, args):
    spec = json.load(open(spec_path, encoding="utf-8"))
    if "scenes" not in spec or "out" not in spec:
        print("SPEC: needs \"out\" and \"scenes\""); sys.exit(2)
    cache = os.path.join(os.path.dirname(os.path.abspath(spec["out"])), ".tts_cache")
    os.makedirs(cache, exist_ok=True)
    items = [dict(n=i, line=l, target=os.path.join(cache, cache_name(l))) for i, l in enumerate(spec_lines(spec), 1)]
    redo = {int(args[args.index("--redo") + 1])} if "--redo" in args else set()
    for it in items:
        it["ready"] = ready(it["target"]) and it["n"] not in redo
    if "--check" in args:
        for it in items:
            print(f"{it['n']:02d} {'ready' if it['ready'] else 'TO MAKE'}: {it['line']}")
        sys.exit(0)
    todo = [it for it in items if not it["ready"]]
    if todo:
        speak(todo)
    with open(os.path.splitext(os.path.abspath(spec["out"]))[0] + "_voice.json", "w", encoding="utf-8") as f:
        json.dump([dict(n=it["n"], line=it["line"], file=os.path.basename(it["target"]), voice=VOICE["voice_tag"])
                   for it in items], f, ensure_ascii=False, indent=1)
    print(f"OK: {len(items)} clips ready in {cache} ({len(todo)} new, voice {VOICE['voice_tag']})")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1:
        main(sys.argv[1], sys.argv[2:])
    else:
        print(__doc__)
