# GATE90 reels: voice on this laptop (English script, Indian male voice)

**Owner's decision, 13 Dec 2026:** GATE ME 90 Days Challenge reels use an **English script** and an **Indian
male English voice from a free model**. The reel voice also gets **preference over the lecture voice** on this
laptop. This replaces the Hinglish IndicF5 voice that was tried in the first Day 49 dry run.
ElevenLabs is not used. vidIQ "Raju" is only a fallback (see the end of this file).
This file holds no keys or passwords, and none are needed.

## The voice
**In use since 13 Dec 2026 (owner's pick, sample I):** AI4Bharat Indic Parler-TTS, speaker **Raghav**
(`"engine": "parler"` in `voice_en.json`). It runs on the processor and takes about 15 minutes per reel. Details
are under "Second engine" below. Kokoro, described next, is the backup engine. Switch to it if Parler fails, and
say so.

- **Backup model:** Kokoro-82M (`hexgrad/Kokoro-82M`, Apache-2.0, free for commercial use, not gated), running
  locally. Voice `hm_omega` (Hindi male) speaking English with British pronunciation rules (`lang "b"`, which is
  non-rhotic and closer to Indian English than American). Speed 1.0. Settings: `gate90/voice/voice_en.json`.
- **Python:** `%USERPROFILE%\LocalVoice\kokoro_env\Scripts\python.exe` (the venv already used for the Christ's
  Blessings en-us voice). The model is in the Hugging Face cache.
- **Speed:** about 2 s per clip on the graphics card. A whole reel takes under 30 s.
- **Changing the voice:** edit `voice_en.json` (`voice`, `lang`, `speed`) and raise `voice_tag`. Old clips have the
  old tag in their `.voice` file, so they are made again automatically.
- **Preference over lectures:** the reel voice does not use the lecture job queue
  (`LocalVoice\dig_voice\jobs`), so it never waits behind a lecture. While it speaks, the helper creates
  `dig_voice\PAUSE`, which pauses the lecture worker between clips. It removes the file afterwards, but only if
  it created it. The lecture then carries on from the same clip. Nothing in the queue is moved or lost.

## Steps for each reel
Use a work folder outside the repo, e.g. `%USERPROFILE%\GATE90_work\dayNN`, and run everything from that folder.

1. **Write the spec** (`gate90/content/dayNN_reel_spec.json`, copied into the work folder as `spec.json`):
   - The `voice` lines are plain English, like a friendly lecturer. Keep them to 30 words or fewer and use
     short sentences.
   - Write numbers as words ("forty nine", "seven to nine P M"), and write spaced letters for acronyms that are
     said letter by letter ("I C engines", "b s f c", "P M"). Say "GATE Mechanical", not "M. E.".
   - Copy Day 49's spec as the pattern. It uses `"welcome": false` and the renderer's default English end line.
     A reel must stay under 90 s, because that is the limit for a Facebook Reel. Raghav speaks more slowly
     than Kokoro, so keep most lines to about 25 words. Day 49 came to 94.5 s at first and 85.2 s after two lines
     were shortened.
2. **Check:** `py -I <repo>\gate90\voice\dig_voice_local.py spec.json --check`. This lists every spoken line,
   including the renderer's fixed end line, and shows which clips still have to be made.
3. **Make the clips:** `py -I <repo>\gate90\voice\dig_voice_local.py spec.json`. This writes 44.1 kHz mono WAVs,
   levelled to -16 LUFS, into `.tts_cache\` next to the spec's `out`, under the exact name the renderer looks for:
   `sha1("{voice_id}|{speed}|{tts_model}|{text}")[:16].wav`, with the values from `tooling/config.json`. It also
   writes `DayNN_reel_voice.json`. To make one line again: `--redo N`. Exit code 4 means a clip failed.
4. **Render**, with ffmpeg on PATH and `XI` set to a dummy value. With a dummy key, a clip missing from the cache
   makes the renderer stop with an error instead of producing a silent reel:
   ```powershell
   $env:PATH = "$env:USERPROFILE\ToonStudio\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin;$env:PATH"
   $env:XI = "dig-voice-local"
   py -I <repo>\tooling\scripts\render_challenge.py spec.json
   ```
   Never use `--no-tts`, and never render without `XI`: both give a silent reel.
5. **Look**: check 3 frames (hook, a middle scene, toppers) and the length (`ffprobe`, under 90 s).
   If a word is said oddly (a name, an acronym), change its spelling in the line and run step 3 again with
   `--redo N`. Names can be written the way they sound.

## If the voice can't run
Use the vidIQ voice "Raju" (voiceId `zT03pEAEi0VHKciJODfn`, `vidiq_voiceover_generate`, English). Save each clip
under the same cache name as in step 3, and tell the owner. If that fails too, don't book the reel. Send a push
notification instead (HANDOVER.md §9).

## Second engine: AI4Bharat Indic Parler-TTS (set up 13 Dec 2026)
- **Model:** `ai4bharat/indic-parler-tts` (Apache-2.0), built for Indian-English accents. It is gated on Hugging
  Face; the owner accepted AI4Bharat's terms on 13 Dec 2026. It is cached in `LocalVoice\models\parler_indic`
  (3.75 GB).
- **Code:** `gate90/voice/parler_say.py`, run with ToonStudio's py312 (transformers 4.46.1). The parler_tts
  library is in `LocalVoice\pkgs_parler` and the newer protobuf in `LocalVoice\pkgs_pb`.
- **Male English speakers:** Thoma, Dinesh, Jatin, Aakash, Kabir, Tarun, Raghav, Ravi and Vikas. The voice is
  steered by a text description (`parler.description` in `voice_en.json`; the default is "friendly teacher").
- **Speed:** CPU only, because the 4 GB graphics card can't hold it next to the lecture voice. It takes about
  11 s per second of speech, so a reel takes about 15 minutes. That's fine for the nightly run.
- **To use it:** in `voice_en.json` set `"engine": "parler"`, set `parler.speaker`, raise `voice_tag`
  (e.g. `parler-Thoma-1`), and commit.
- If a Hugging Face download is needed again and stalls, set `HF_HUB_DISABLE_XET=1`.
