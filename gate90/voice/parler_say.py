"""Speak English lines with AI4Bharat Indic Parler-TTS (Apache-2.0; Indian-English named speakers).
Run with ToonStudio's py312 (transformers 4.46.1); parler_tts lives in %USERPROFILE%\\LocalVoice\\pkgs_parler.
  python -I parler_say.py job.json
  job = {"speaker", "description" (optional, {speaker} filled in), "device" ("cpu"/"cuda"/"auto"),
         "items": [{"text", "out"}]}  -> 44.1 kHz mono WAVs (16-bit)
The model is gated on Hugging Face (owner accepted AI4Bharat's terms on 13 Dec 2026, account digcareerthrust);
it is read from the local cache LocalVoice\\models\\parler_indic."""
import glob, json, os, sys, time, warnings
warnings.filterwarnings("ignore")
HOME = os.path.expanduser("~")
sys.path.insert(0, os.path.join(HOME, "LocalVoice", "pkgs_parler"))
sys.path.insert(0, os.path.join(HOME, "LocalVoice", "pkgs_pb"))          # newer protobuf for sentencepiece
import numpy as np, soundfile as sf, torch
from transformers import AutoTokenizer
from parler_tts import ParlerTTSForConditionalGeneration

DESC = ("{speaker} speaks at a moderate pace with a slightly expressive and animated tone, like a friendly teacher. "
        "The recording is of very high quality, with the speaker's voice sounding clear and very close up.")

job = json.load(open(sys.argv[1], encoding="utf-8"))
snap = glob.glob(os.path.join(HOME, "LocalVoice", "models", "parler_indic", "models--ai4bharat--indic-parler-tts",
                              "snapshots", "*"))[0]
dev = job.get("device", "auto")
if dev == "auto":
    dev = "cuda" if torch.cuda.is_available() and torch.cuda.mem_get_info()[0] > 4.2e9 else "cpu"
if dev == "cpu":
    torch.set_num_threads(max(1, os.cpu_count() or 4))
model = ParlerTTSForConditionalGeneration.from_pretrained(snap).to(dev).eval()     # fp32 (GTX 1650: fp16 = NaN)
tok = AutoTokenizer.from_pretrained(snap)
dtok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path,
                                     cache_dir=os.path.join(HOME, "LocalVoice", "models", "parler_indic"))
desc = (job.get("description") or DESC).format(speaker=job["speaker"])
d = dtok(desc, return_tensors="pt").to(dev)
sr = model.config.sampling_rate
for it in job["items"]:
    t0 = time.time()
    p = tok(it["text"], return_tensors="pt").to(dev)
    torch.manual_seed(job.get("seed", 7))
    with torch.no_grad():
        g = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                           prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
    a = g.cpu().numpy().squeeze().astype(np.float32)
    if not np.isfinite(a).all() or len(a) < sr * 0.3:
        sys.exit(f"broken audio for: {it['text'][:60]}")
    sf.write(it["out"], a, sr, subtype="PCM_16")
    print(f"ok {len(a) / sr:.1f}s in {time.time() - t0:.0f}s on {dev}: {os.path.basename(it['out'])}", flush=True)
