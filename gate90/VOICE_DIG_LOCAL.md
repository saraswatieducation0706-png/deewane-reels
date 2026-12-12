# GATE90 reels: voice with the local DIG Voice (text → WAV)

Since 13 Dec 2026 the GATE ME 90 Days Challenge reel is made on the owner's laptop, and its voice is the
Hinglish **DIG Voice**, the same voice as the video lectures. ElevenLabs is not used any more.
vidIQ "Raju" is only a fallback (see HANDOVER.md §2 and §5), and you must say so when you use it.
This file holds no keys or passwords, and none are needed.

## What DIG Voice is on this laptop
- **App:** `%USERPROFILE%\LocalVoice\dig_voice` ("DIG Voice", `app.pyw`). Its **worker** (`worker.py`) runs under
  `%USERPROFILE%\ToonStudio\tools\py312\python.exe` on the graphics card. Model: IndicF5 cloning an AI4Bharat
  Rasa Hindi male studio voice (CC BY 4.0). Voice id `rasa-m-explaining-v1`, speed 1.07.
- **Input:** a job file `dig_voice\jobs\<name>.json` =
  `{"name": ..., "items": [{"text": <Devanagari>, "style": <style>, "speed": 1.07, "out": <wav path>}]}`.
  The worker speaks every item whose `out` file is missing, writes 24 kHz mono WAVs, then moves the job to
  `jobs\done` (or `jobs\failed`). Status: `dig_voice\status.json` (the heartbeat is updated every few seconds).
- **Styles** (same speaker, different mood): `calm` (default), `explain`, `question`, `excited`, `warm`, `serious`.
- **It reads Devanagari only.** English words in Latin letters are silently dropped. So every English word is
  spelled in Devanagari first, using `gate90/voice/hinglish_words.json` (`hindi_text.py`, copied from the DIG Voice
  home `tooling/digvoice` on branch `sarvam-fallback-gate90-cb`). Digits become Hindi number words, and short
  capitals are spelled letter by letter ("I C" → आई सी).
- The lecture worker task (`som-lecture-worker`) uses the same queue. Jobs run oldest first, so a reel job may
  wait behind a lecture job. Never kill or restart a running worker. If none is running, the helper starts one
  exactly as the app does.

## Steps for each reel (all done by `gate90/voice/dig_voice_local.py`)
Use a work folder outside the repo, e.g. `%USERPROFILE%\GATE90_work\dayNN`, and run everything from that folder.

1. **Write the spec** (`gate90/content/dayNN_reel_spec.json`, copied into the work folder as `spec.json`):
   - `"welcome": false`: open with the hook. The renderer's welcome line is English.
   - `"end_voice"`: a Hinglish end line (copy Day 49's).
   - Each `voice`: Hindi in Devanagari, English technical words in Latin, at most about 30 words, short sentences.
     Write numbers as Hindi words (उनचास, सात से नौ बजे). Write toppers' names **in Devanagari**, so the word list
     does not fill up with names. One optional mood tag may go at the start: `[excited]`, `[warm]`, `[serious]`,
     `[calm]` or `[curious]`. The on-screen text stays English.
2. **Check the words** (this makes nothing):
   ```
   py -I <repo>\gate90\voice\dig_voice_local.py spec.json --check
   ```
   Exit code 7 lists English words that have no spelling yet. Add each one to `gate90/voice/hinglish_words.json`
   (lower-case key, Devanagari value), then run the check again. The check prints the exact Devanagari text each
   line will be spoken from, so read it once.
3. **Make the clips**:
   ```
   py -I <repo>\gate90\voice\dig_voice_local.py spec.json
   ```
   This queues one DIG Voice job (`gate90_<out>_<time>`) and waits for it, up to 45 minutes. It then turns each
   clip into a **44.1 kHz mono WAV**, levelled to -16 LUFS, and saves it in `.tts_cache\` next to the spec's `out`.
   The file name is the one the renderer looks for: `sha1("{voice_id}|{speed}|{tts_model}|{text}")[:16].wav`,
   with voice_id, speed and tts_model from `tooling/config.json` and the line exactly as written in the spec.
   It also writes `DayNN_reel_voice.json` (line → Devanagari text → file) for the record.
   Exit codes: 3 means the worker can't run, 4 means a clip failed, 7 means unknown words.
4. **Render**, with ffmpeg on PATH and `XI` set to a dummy value. With a dummy key, a clip missing from the cache
   makes the renderer stop with an ElevenLabs error instead of silently using a silent placeholder:
   ```powershell
   $env:PATH = "$env:USERPROFILE\ToonStudio\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin;$env:PATH"
   $env:XI = "dig-voice-local"
   py -I <repo>\tooling\scripts\render_challenge.py spec.json
   ```
   Never render with `--no-tts`, and never without `XI`: both give a silent reel.
5. **Check what was said** with the local speech-to-text model. Build a job file from
   `DayNN_reel_voice.json`: `{"items":[{"text": <its "text">, "out": <full path of .tts_cache\<its "file">>}, ...]}`.
   Then run:
   ```
   %USERPROFILE%\ToonStudio\tools\py312\python.exe -I "<Claude Work>\marketing\stress-video\src\stt_check.py" stt_job.json stt_report.json
   ```
   Compare each "heard" line with the text. IndicF5 sometimes drops words. In the Day 49 dry run it dropped the
   first word of a line ("दोस्तों", "दिन"), spaced letters ("M E"), and a word after a comma ("नाइंटी"). If a word is
   missing, reword the line: add a lead-in such as "नमस्ते दोस्तों!" or "अब बारी है,", or use a full word
   ("mechanical") instead of letters. Changed text means a new clip, so just repeat steps 3 and 4. Taking the
   same text again doesn't help. The STT model itself often mis-writes "dot", "सेम" and number words, so judge
   those by clip length or by ear.
6. **Look**: check 3 frames (hook, a middle scene, toppers) and the length (`ffprobe`).

## One-line test
```
py -I <repo>\gate90\voice\dig_voice_local.py say "आज का topic है I C engines"
```
This prints the style and the Devanagari text the voice will be given, without speaking.

## If DIG Voice can't run
Use the vidIQ voice "Raju" (voiceId `zT03pEAEi0VHKciJODfn`, `vidiq_voiceover_generate`). Save each clip with the
same cache name as in step 3, and tell the owner. If that fails too, don't book the reel. Send a push notification
instead (HANDOVER.md §9).
