"""Speak English lines with Kokoro-82M (run with the kokoro_env Python, called by dig_voice_local.py).
  python -I kokoro_say.py job.json      job = {"voice","lang","speed","items":[{"text","out"}]} -> 24 kHz mono WAVs"""
import json, sys
import numpy as np, soundfile as sf
from kokoro import KPipeline

job = json.load(open(sys.argv[1], encoding="utf-8"))
p = KPipeline(lang_code=job["lang"], repo_id="hexgrad/Kokoro-82M")
for it in job["items"]:
    parts = [np.asarray(r.audio, dtype=np.float32) for r in p(it["text"], voice=job["voice"], speed=float(job["speed"]))]
    if not parts:
        sys.exit(f"no audio for: {it['text'][:60]}")
    a = np.concatenate(parts)
    if not np.isfinite(a).all() or len(a) < 24000 * 0.3:
        sys.exit(f"broken audio for: {it['text'][:60]}")
    sf.write(it["out"], a, 24000, subtype="PCM_16")
    print(f"ok {len(a) / 24000:.1f}s {it['out']}", flush=True)
