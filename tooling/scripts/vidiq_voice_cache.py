#!/usr/bin/env python3
"""Third voice fallback (Naveen, 12 Dec 2026): vidIQ voice "Raju - Clear, Natural and Warm" (voiceId zT03pEAEi0VHKciJODfn).

Used when ElevenLabs AND Sarvam both don't work. vidIQ is an MCP tool, so the clips are made outside the
renderers and dropped into their clip cache; the renderers then use them without calling any TTS API
(render logs will say "voice": "elevenlabs" because that is the cache slot - the audio is Raju).

  1. python3 vidiq_voice_cache.py lines <spec.json> [<spec.json> ...] > lines.json
       -> every unique voice line the renderers will need (scenes + end card / teaser end card)
  2. vidiq_voiceover_generate(voiceId=zT03pEAEi0VHKciJODfn, scriptLines=<lines.json, same order>)
       -> poll vidiq_job_poll; take result.lines[i].audioUrl
  3. Download the mp3s in the same order (curl if assets.vidiq.com is allowed, else
       gh_fetch.py <label> "file: <url>" ...  -> fetch/results/<label>_*/001.mp3 ...)
  4. python3 vidiq_voice_cache.py fill lines.json <dir with 001.mp3 ...> <spec.json> [<spec.json> ...]
  5. Render as usual with XI set (any value) so the renderers don't fall back to the silent placeholder.
"""
import glob, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_reel as R
import render_job_landscape as L


def needed(spec_path):
    s = json.load(open(spec_path, encoding="utf-8"))
    out = [sc["voice"] for sc in s["scenes"]]
    out.append(R.TEASER_END["voice"] if s.get("teaser") else L.END["voice"])
    return out


if __name__ == "__main__":
    cmd = sys.argv[1:2]
    if cmd == ["lines"]:
        lines = []
        for p in sys.argv[2:]:
            lines += needed(p)
        print(json.dumps(list(dict.fromkeys(lines)), ensure_ascii=False))
    elif cmd == ["fill"]:
        lines = json.load(open(sys.argv[2], encoding="utf-8"))
        mp3s = sorted(glob.glob(os.path.join(sys.argv[3], "[0-9][0-9][0-9].mp3")))
        if len(mp3s) != len(lines):
            sys.exit(f"{len(mp3s)} mp3 files for {len(lines)} lines - order must match exactly")
        for spec in sys.argv[4:]:
            out = json.load(open(spec, encoding="utf-8"))["out"]
            cache = os.path.join(os.path.dirname(os.path.abspath(out)), ".tts_cache"); os.makedirs(cache, exist_ok=True)
            for text in needed(spec):
                src = mp3s[lines.index(text)]
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ar", "44100", "-ac", "1",
                                R.xi_cache_path(text, cache)], check=True)
        print("cache filled")
    else:
        print(__doc__)
