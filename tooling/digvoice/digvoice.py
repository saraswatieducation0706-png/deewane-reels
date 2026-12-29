#!/usr/bin/env python3
"""DIG Voice - our own free voices, defined in ONE place (this folder; settings in voice.json).

Used by (Ritu, 30 Nov 2026: an upgrade here must reach all of them automatically):
  * the PC app LocalVoice\\dig_voice (video lectures): its engine.py updates its copy of this folder from the repo
    (git pull) every time it loads the voice, then uses HinglishVoice below;
  * cloud renders (job videos, Christ's Blessings) through tooling/scripts/tts_engine.py - every cloud run
    clones the repo, so it always has the latest version.

Voices:
  * "hinglish" - the lecture voice: IndicF5 cloning AI4Bharat Rasa Hindi male studio samples. Reads Devanagari
    only: English words are converted with hinglish_words.json (hindi_text.py). A word missing from that list
    raises UnknownWords (renderers stop with exit code 7 and the list, so the run adds the spellings and renders
    again).
  * "en-us" - American English male (Kokoro-82M am_michael). Gives word timings for captions.

Runs on the graphics card when there is one (PC), else on CPU (cloud: Hinglish ~9 s per second of speech on
4 threads, en-us ~0.2 s). In the cloud the IndicF5 model is downloaded with env HF_TOKEN (gated model); the
packages install themselves on first use (setup.sh).

CLI:  python3 digvoice.py say hinglish "<text>" out.wav [--style calm]
      python3 digvoice.py say en-us "<text>" out.wav
      python3 digvoice.py check        -> version, what is installed / missing
"""
import importlib, json, os, re, struct, subprocess, sys, types, warnings

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hindi_text  # noqa: E402
importlib.reload(hindi_text)            # an upgrade pulled while a process runs must not keep the old rules
import phrase_level  # noqa: E402
importlib.reload(phrase_level)

MANIFEST = json.load(open(os.path.join(HERE, "voice.json"), encoding="utf-8"))
VERSION = MANIFEST["version"]
HI, US = MANIFEST["hinglish"], MANIFEST["en_us"]
VOICE_TAG = f"{HI['voice_id']}+{US['voice_id']}"      # goes into cloud cache names: a new voice = new clips
CACHE = os.environ.get("DIGVOICE_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "digvoice")
SR = 24000
# ElevenLabs v3 tone tags used in the job/GATE90 scripts -> the matching mood sample of the same speaker
TAG_STYLE = {"excited": "excited", "confident": "explain", "calm": "calm", "serious": "serious", "warmly": "warm",
             "warm": "warm", "curious": "question", "happy": "warm"}


class UnknownWords(Exception):
    def __init__(self, words):
        super().__init__("DIGVOICE: English words without a Hindi spelling: " + ", ".join(words))
        self.words = words


def _download(repo, need_token=False):
    env = {HI["model_repo"]: "DIGVOICE_INDICF5_DIR", HI["vocoder_repo"]: "DIGVOICE_VOCOS_DIR"}.get(repo)
    local = os.environ.get(env) if env else None
    if local and os.path.isdir(local):          # a copy already on disk (Ritu's PC: LocalVoice\models\...)
        return local
    from huggingface_hub import snapshot_download
    tok = os.environ.get("HF_TOKEN") or None
    if need_token and not tok:
        sys.exit("STOP: DIG Voice (Hinglish) needs env HF_TOKEN to download the IndicF5 model")
    return snapshot_download(repo, token=tok, cache_dir=os.path.join(CACHE, "hf"))


def _trim(np, a, sr, thr_db=-42, keep=0.05):
    """cut silence at the very start and end only"""
    hop = int(sr * 0.01)
    if len(a) < hop * 3:
        return a
    n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9
    loud = np.where(20 * np.log10(rms) > thr_db)[0]
    if not len(loud):
        return a
    return a[max(0, loud[0] * hop - int(keep * sr)):min(len(a), (loud[-1] + 1) * hop + int(keep * sr))]


# ---------------------------------------------------------------- Hinglish (IndicF5)
class HinglishVoice:
    """The lecture voice. speak(devanagari_text, speed, style) -> (float32 mono numpy, 24000)."""
    VOICE_ID = HI["voice_id"]

    def __init__(self, device=None, log=lambda *a: None):
        mdir = _download(HI["model_repo"], need_token=True)
        if mdir not in sys.path:
            sys.path.insert(0, mdir)
        _t = types.ModuleType("f5_tts.model.trainer"); _t.Trainer = None
        sys.modules["f5_tts.model.trainer"] = _t                 # trainer pulls in wandb etc. - not needed
        import numpy as np, soundfile as sf, torch
        import f5_tts.infer.utils_infer as u
        from f5_tts.model import CFM, DiT
        from f5_tts.model.utils import get_tokenizer

        def sf_load(path, *a, **k):       # torchaudio may need torchcodec; read with soundfile
            d, r = sf.read(path, dtype="float32", always_2d=True)
            return torch.from_numpy(d.T.copy()), r
        u.torchaudio.load = sf_load
        self.np, self.torch, self.u = np, torch, u
        self.dev = device or ("cuda" if torch.cuda.is_available() else "cpu")   # fp32 always (GTX 1650: fp16 = NaN)
        if self.dev == "cpu":
            torch.set_num_threads(max(1, os.cpu_count() or 4))
        vmap, vsize = get_tokenizer(os.path.join(mdir, "checkpoints", "vocab.txt"), "custom")
        model = CFM(
            transformer=DiT(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4,
                            text_num_embeds=vsize, mel_dim=u.n_mel_channels),
            mel_spec_kwargs=dict(n_fft=u.n_fft, hop_length=u.hop_length, win_length=u.win_length,
                                 n_mel_channels=u.n_mel_channels, target_sample_rate=u.target_sample_rate,
                                 mel_spec_type="vocos"),
            odeint_kwargs=dict(method=u.ode_method), vocab_char_map=vmap)
        st, P, n_ok = model.state_dict(), "ema_model._orig_mod.", 0
        dts = {"F16": torch.float16, "F32": torch.float32, "BF16": torch.bfloat16, "I64": torch.int64}
        with open(os.path.join(mdir, "model.safetensors"), "rb") as f:   # plain reads: no memory-mapping
            n = struct.unpack("<Q", f.read(8))[0]; head = json.loads(f.read(n)); base = 8 + n
            for k, m in head.items():
                kk = k[len(P):] if k.startswith(P) else None
                if kk not in st:
                    continue
                a, b = m["data_offsets"]; f.seek(base + a)
                x = torch.frombuffer(bytearray(f.read(b - a)), dtype=dts[m["dtype"]]).reshape(m["shape"])
                with torch.no_grad():
                    st[kk].copy_(x)
                n_ok += 1
        if n_ok != len(st):
            raise RuntimeError(f"voice model incomplete: {n_ok}/{len(st)} weights")
        self.model = model.to(self.dev).eval()
        self.voc = u.load_vocoder("vocos", is_local=True, local_path=_download(HI["vocoder_repo"]), device=self.dev)
        self.refs = {}
        self.ref("calm")
        log(f"DIG Voice {VERSION} ({self.VOICE_ID}) ready on {self.dev}")

    def ref(self, style):
        """reference sample for a delivery style (same speaker, different mood) -> cached (audio, text)"""
        name = HI["styles"].get(style or "calm") or HI["styles"]["calm"]
        if name not in self.refs:
            base = os.path.join(HERE, "voice", name)
            txt = open(base + ".txt", encoding="utf-8").read().strip()
            self.refs[name] = self.u.preprocess_ref_audio_text(base + ".wav", txt, show_info=lambda *a: None)
        return self.refs[name]

    def speak(self, text, speed=None, style=None):
        """Devanagari text -> float32 mono numpy at 24 kHz, silence trimmed at both ends."""
        ra, rt = self.ref(style)
        wav, sr, _ = self.u.infer_process(ra, rt, text, self.model, self.voc, mel_spec_type="vocos",
                                          speed=float(speed or HI["default_speed"]), nfe_step=HI["nfe_step"],
                                          cfg_strength=HI["cfg_strength"], device=self.dev,
                                          show_info=lambda *a: None)
        wav = self.np.asarray(wav, dtype=self.np.float32)
        if not self.np.isfinite(wav).all() or len(wav) < sr * 0.2:
            raise RuntimeError("voice output was empty or broken")
        wav = _trim(self.np, wav, sr)
        if HI.get("phrase_level"):     # 1.1 (Ritu, 14 Dec 2026): no sudden loud/soft phrases inside a sentence
            wav, _ = phrase_level.even(wav, sr)
        return wav, sr

    def close(self):
        del self.model, self.voc
        if self.torch.cuda.is_available():
            self.torch.cuda.empty_cache()


ONNX_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def _kokoro_onnx():
    """Kokoro-82M as ONNX (fp32 model: faster than int8 on cloud CPUs). Downloads ~350 MB from GitHub once."""
    try:
        from kokoro_onnx import Kokoro
    except ImportError:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "kokoro-onnx",
                            "soundfile"], capture_output=True)
        if r.returncode:
            return None
        importlib.invalidate_caches()
        from kokoro_onnx import Kokoro
    d = os.path.join(CACHE, "kokoro-onnx"); os.makedirs(d, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        dst = os.path.join(d, f)
        if not os.path.exists(dst):
            print(f"DIG Voice: downloading {f} (kokoro-onnx, GitHub)", file=sys.stderr, flush=True)
            r = subprocess.run(["curl", "-sfL", "-o", dst + ".part", ONNX_RELEASE + f])
            if r.returncode:
                return None
            os.replace(dst + ".part", dst)
    return Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"))


# ---------------------------------------------------------------- American English (Kokoro)
class USVoice:
    """American male. speak(text, speed) -> (float32 mono numpy 24 kHz, words [(word, start_s, end_s)])."""
    VOICE_ID = US["voice_id"]

    def __init__(self):
        self.onnx = None
        try:
            import torch
            if not torch.cuda.is_available():
                torch.set_num_threads(max(1, os.cpu_count() or 4))
            from kokoro import KPipeline
            self.p = KPipeline(lang_code="a", repo_id=US["model_repo"])
        except ImportError:
            # Cloud runs where download.pytorch.org / huggingface.co are blocked (Dec 2026): the same Kokoro-82M
            # model as ONNX from GitHub releases (kokoro-onnx, MIT; model Apache-2.0), pip install kokoro-onnx.
            self.onnx = _kokoro_onnx()
            if self.onnx is None:
                raise

    def _speak_onnx(self, text, speed):
        """ONNX backend: one call per sentence; word timings spread over each sentence by length."""
        import numpy as np
        parts = [p for p in re.split(r"(?<=[.!?;:])\s+", text) if p.strip()] or [text]
        audio, words, off = [], [], 0.0
        for part in parts:
            a, sr = self.onnx.create(part, voice=US["voice"], speed=float(speed or US["default_speed"]), lang="en-us")
            a = np.asarray(a, dtype=np.float32)
            if sr != SR:
                raise RuntimeError(f"kokoro-onnx returned {sr} Hz")
            dur = len(a) / SR
            ws = part.split()
            wts = [len(w) + 2.0 * bool(re.search(r"[.,!?;:]$", w)) + 1.0 for w in ws]
            tot, acc, lead, span = sum(wts) or 1.0, 0.0, 0.05, max(0.1, dur - 0.2)
            for w, x in zip(ws, wts):
                words.append((w.strip(".,!?;:\"'()"), off + lead + span * acc / tot, off + lead + span * (acc + x) / tot))
                acc += x
            audio.append(a); off += dur
        return np.concatenate(audio), words

    def speak(self, text, speed=None):
        import numpy as np
        if self.onnx is not None:
            return self._speak_onnx(text, speed)
        audio, words, off = [], [], 0.0
        for r in self.p(text, voice=US["voice"], speed=float(speed or US["default_speed"])):
            a = np.asarray(r.audio, dtype=np.float32)
            for t in (r.tokens or []):
                if t.start_ts is not None and t.end_ts is not None and t.text.strip():
                    words.append((t.text, off + t.start_ts, off + t.end_ts))
            audio.append(a); off += len(a) / SR
        if not audio:
            raise RuntimeError("DIG Voice (en-us) returned no audio")
        return np.concatenate(audio), words


_engines = {}


def _engine(kind):
    if kind not in _engines:
        make = HinglishVoice if kind == "hinglish" else USVoice
        try:
            _engines[kind] = make()
        except ImportError as e:                 # first use in a fresh cloud run: install, then try once more
            setup = os.path.join(HERE, "setup.sh")
            if os.name == "nt" or not os.path.exists(setup):
                raise
            print(f"DIG Voice: installing ({type(e).__name__}: {e}) - takes a few minutes", file=sys.stderr, flush=True)
            subprocess.run(["bash", setup], check=True)
            importlib.invalidate_caches()
            _engines[kind] = make()
    return _engines[kind]


def _write_44k(audio, sr, out):
    """Write mono 16-bit WAV at 44.1 kHz (same as the ElevenLabs clips)."""
    import numpy as np, soundfile as sf
    tmp = out + ".24k.wav"
    sf.write(tmp, np.clip(audio, -1, 1), sr, subtype="PCM_16")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-ar", "44100", "-ac", "1", out], check=True)
    os.remove(tmp)


def hinglish_text(text, words=None):
    """Script line -> (Devanagari text the voice reads, style). Raises UnknownWords."""
    tags = re.findall(r"\[([A-Za-z ]+)\]", text)
    style = next((TAG_STYLE[t.strip().lower()] for t in tags if t.strip().lower() in TAG_STYLE), None)
    if style is None:
        style = "question" if text.rstrip().endswith("?") else "calm"
    dev, unknown = hindi_text.to_devanagari(text, words)
    if unknown:
        raise UnknownWords(unknown)
    return dev, style


def missing_words(texts):
    """English words in these lines that hinglish_words.json cannot spell yet (check before rendering)."""
    words, miss = hindi_text.load_words(), {}
    for t in texts:
        for w in hindi_text.to_devanagari(t, words)[1]:
            miss.setdefault(w.lower(), w)
    return sorted(miss.values(), key=str.lower)


def say_hinglish(text, out_wav, speed=None):
    """Hinglish/Hindi line (Devanagari + English words, tone tags allowed) -> out_wav (44.1 kHz mono)."""
    dev, style = hinglish_text(text)
    audio, sr = _engine("hinglish").speak(dev, speed, style)
    _write_44k(audio, sr, out_wav)


def say_us(text, out_wav, speed=None):
    """English line -> out_wav (44.1 kHz mono); returns word timings [(word, start_s, end_s)]."""
    clean = re.sub(r"\s+", " ", re.sub(r"\[[A-Za-z][A-Za-z ,'\-]{0,40}\]", " ", text)).strip()
    audio, words = _engine("en-us").speak(clean, speed)
    _write_44k(audio, SR, out_wav)
    return words


def check():
    out = {"version": VERSION, "hinglish voice": HI["voice_id"], "en-us voice": US["voice_id"]}
    for mod in ("torch", "f5_tts_deps", "kokoro", "soundfile"):
        try:
            if mod == "f5_tts_deps":
                import vocos, x_transformers, torchdiffeq, pydub, jieba, pypinyin, librosa  # noqa: F401
            else:
                __import__(mod)
            out[mod] = "ok"
        except Exception as e:
            out[mod] = f"MISSING ({type(e).__name__})"
    out["HF_TOKEN"] = "set" if os.environ.get("HF_TOKEN") else "NOT set (needed in the cloud for the Hinglish voice)"
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["check"]:
        for k, v in check().items():
            print(f"{k}: {v}")
    elif len(a) >= 4 and a[0] == "say":
        style = a[a.index("--style") + 1] if "--style" in a else None
        try:
            if a[1] == "en-us":
                say_us(a[2], a[3])
            else:
                say_hinglish(f"[{style}] {a[2]}" if style else a[2], a[3])
        except UnknownWords as e:
            print(e, file=sys.stderr); sys.exit(7)
        print(a[3])
    else:
        print(__doc__)
