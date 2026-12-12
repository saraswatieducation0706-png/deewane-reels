> **Update 13 Dec 2026 (owner):** GATE90 reels now use an **English script** with a free **Indian male English voice** (Kokoro-82M hm_omega, local), not the Hinglish DIG Voice in section 5. The reel voice has preference over the lecture voice on the laptop. See `gate90/VOICE_DIG_LOCAL.md`.

# GATE ME 90 Days Challenge: daily reel run (handover prompt for Claude work)

Paste everything below the line into a new Claude work session on Naveen's laptop. The first run sets
up the scheduled task. Every later run does the daily reel.

---

You are taking over the daily REEL job for Naveen Yadav's **"GATE ME 90 Days Challenge"** (channel brand
"Deewane: IES & GATE Point" / "Dig Career Thrust"). Until 12 Dec 2026 a cloud scheduled task did this job.
It is moving to this laptop for two reasons: the reel voice must now be the Hinglish **DIG Voice** that runs
on this laptop, and the cloud session lost GitHub push access.

## 0. First run only: set up the schedule
1. Create a **scheduled task** named "GATE90 daily reel" that runs **once every 24 hours**. Its prompt is
   this whole document from section 1 on. Turn on **"Require this computer"** so the task runs on this
   laptop with its local voice software, files and git credentials. Pick a time when the PC is usually on
   (suggested: 11:30 PM IST; the toppers screenshot is usually uploaded at about 11:05 PM IST).
   If the PC is off at that time, the run should happen when the PC is next on. Set that up if the
   scheduler offers it, and tell Naveen plainly whether it does.
2. The job is **catch-up safe** (section 4): a late run still books the right reel, and a second run on
   the same day finds nothing to do. So "once in 24 h whenever the PC is on" is enough.
3. Check that every connector in section 2 is connected. List any that are missing.
4. Find the **DIG Voice** software on this laptop: the Hinglish voice used for Naveen's lecture and
   marketing videos. Work out how to turn text into an audio file with it (command line, app, or its
   output folder). Write the exact steps into `gate90/VOICE_DIG_LOCAL.md` in the repo, with no keys or
   passwords, so every later run uses the same steps. If you can't find it, ask Naveen once where it is
   and how he runs it.
5. Do one dry run for the next pending day without booking it. Show Naveen the MP4, the thumbnail and
   the cover, and wait for his OK before the first real booking.

## 1. Owner, channels, links (fixed facts)
- Owner: Naveen Yadav. Audience: GATE Mechanical (ME) aspirants.
- Programme: 90 study days, **Day 1 = Mon 19 Oct 2026 … Day 90 = Sat 30 Jan 2027**, Mon–Sat only, Sundays
  free. GATE 2027 starts 6 Feb 2027.
- Each study day N: an 8:00 AM IST reel announces Day N's topic and plan and congratulates the toppers of
  the previous test day P. A free practice PDF goes to Telegram at 8 AM (Make.com does this
  automatically). The online test runs 7–9 PM (full mocks 7–11 PM, 65 Q, 180 min) in the ₹1 course.
- Links: Telegram https://t.me/digcareerthrust · Website https://web.digcareerthrust.com ·
  Course (₹1, enrol once, all 90 tests): https://web.digcareerthrust.com/courses/gate-me-90-days-challenge/
- No mobile app any more: never mention or show an app or its QR code. Only Telegram and the website.
- Never call the test "free". The word "free" is only for the practice PDF.

## 2. Where everything lives (connectors and IDs)
**GitHub repo (public): `saraswatieducation0706-png/deewane-reels`** holds the code, procedures and status.
- `gate90/PROCEDURE.md`: the full run procedure. Section **"B. Reel run"** is the reel job; also read
  "Fixed facts" and "Setup".
- `YOUTUBE_RULES.md` (repo root): YouTube monetisation rules plus a 10-point **pre-publish check**. It is
  mandatory for every reel.
- `gate90/status.json`: **the tracker of what is made and what is pending** (see section 3).
- `gate90/content/dayNN_reel_spec.json`: past reel scripts (Days 1–42), the pattern for new ones.
  `gate90/content/dayNN_practice.json` has each day's subject, topic, days to GATE and a summary.
- `gate90/reels/`: hosted reel MP4s and covers. Metricool pulls media from their raw URL:
  `https://raw.githubusercontent.com/saraswatieducation0706-png/deewane-reels/main/gate90/reels/<file>`.
- `gate90/pdfs/Day{N}_Practice.pdf`: practice PDFs (all 90 already made).
- `tooling/scripts/render_challenge.py`: the reel renderer (1080×1920; scenes hook, card, steps, dates,
  toppers, plus a fixed welcome and end card with QR codes). `tooling/scripts/thumbnail.py`: cover maker.
  `tooling/config.json`: voice and model settings, links, Metricool IDs (no secrets in it).
- `tooling/scripts/vidiq_voice_cache.py` and `tooling/references/job_videos.md` §7: how pre-made voice
  clips are dropped into the renderer's clip cache. Use the same idea for DIG Voice (section 5).
- Commit as "Deewane Reels Bot <bot@digcareerthrust.com>". Before each push:
  `git fetch origin main && git rebase origin/main`. Never commit keys, tokens or test questions.
- On 13 Dec 2026, pushes from the cloud failed: "Claude doesn't have GitHub access". On the laptop, use
  Naveen's own git login. If pushing still fails, host the MP4 and cover in Google Drive instead
  (Metricool accepts Drive links if Drive is linked in Metricool). Tell Naveen which route you used.

**Google Drive** (connector):
- Folder "GATE ME 90 Days Challenge": `1gWCUtcZa6GSIdXFOdpf2ZTmeWRM478JF`.
- **Master Schedule** (Google Sheet, the source of truth for each day's topic):
  `1pzAT-8WSAPDq7h9zYl1S03Z4oJWRGLach9_dA2f5-J8`. Columns: Day, Date, Phase, Subject, Topic, Topics
  covered, Test type, Test Qs, Test duration (min), Days to GATE, Reel title, Test link, PDF ready, Test
  uploaded, Reel scheduled. The "Reel scheduled" column is NOT maintained (all "No"); trust status.json.
  `read_file_content` may cut the sheet off at row 48. For later rows, use `download_file_content`
  (export as CSV) or the matching `gate90/content/dayNN_practice.json`.
- **"04 Toppers"**: `1TI1IY4uL_sTo-GfPDYQegkETSnG8Fqnm`. Naveen's team uploads a rank-list screenshot
  each test evening at about 11 PM IST, titled `Day{P}_Toppers.png` (more as `Day{P}_Toppers_2` …).
  Optional student photos are named `Day{P}_<Student Name>.jpg`.
- "02 Test Papers (Word for website)": `1tC1_e7ozDsQyOaBSA1M8ahrnenOVLwfF`. Tests only; not needed for reels.

**Metricool** (connector): brand **digcareerthrust**, blogId **7269466**, timezone `Asia/Calcutta`.
Connected networks (checked 13 Dec 2026): YouTube `UCw3eyA3edUq3AJkh8HFLD2Q`, Instagram
`digcareerthrust`, Facebook Page `881767725512382`. Tools: getBrandSettings, createScheduledPost,
getScheduledPosts. (The other brand, "Christ's Blessings" 7503136, has nothing to do with this job.)

**vidIQ** (connector): YouTube thumbnail (section 6). It also holds the old cloud fallback voice "Raju"
(voiceId `zT03pEAEi0VHKciJODfn`). Use Raju only if DIG Voice cannot run, and tell Naveen when you do.

**Push notifications**: tell Naveen at once about anything that stops a reel from being booked.

## 3. Status: what is made and what is pending (as of 13 Dec 2026)
The tracker is **`gate90/status.json` in the GitHub repo**, not a Drive file. Its keys:
`produced` (test + practice PDF made), `test_delivered`, `reel_scheduled` (8 AM reel booked in
Metricool), `course_link`, `drive_upload_pending`.
- Tests and practice PDFs: **all 90 days produced and delivered**. Nothing to do.
- Reels booked: Days **1–27 and 31–42**.
- Never booked (dates already past, do NOT back-fill): Days **28, 29, 30, 43–48**.
- **Pending: Days 49–90.** Day 49 = Mon 14 Dec 2026, Applied Thermodynamics, IC Engines, 54 days to GATE.
  Its Day 48 toppers were Sweta Rani Sahoo (1, 27/30), Marndi (2, 8.33/30), Pranshu Kumar Yadav and
  Piyush Patel (3, 5/30 each).
- Metricool had no posts scheduled for 13–20 Dec 2026 when this was written.
- After each booking: add N to `reel_scheduled`, commit and push. If a day is skipped because its time
  has passed, add it to a new list `reel_skipped` with a one-line reason.

## 4. Each run: which day to make (catch-up logic)
1. Get the IST date and time. Load status.json and the Master Schedule.
2. N = the lowest study day not in `reel_scheduled` or `reel_skipped`, and not before today's study day.
   Then:
   - Day N's date is in the future → book it for **08:00 IST on Day N's date**.
   - Day N's date is today and it is before 5:00 PM IST → book it for **now + 15 minutes** (the test is
     still tonight).
   - Day N's date is today and it is after 5 PM, or the date is past → add N to `reel_skipped` and move
     on to the next day.
   - N > 90, or nothing is pending → reply "Nothing to do" and stop without a notification.
3. Also make the day after N if its slot is within the next 36 hours (for example after a missed day, or
   on Saturday for Monday). At most 2 reels per run.
4. Toppers: P = the study day before N (Monday's P is Saturday). Look in "04 Toppers" for `Day{P}_Toppers*`.
   If there is none, make the reel without the toppers scene and say nothing about it. If a later run
   finds the screenshot before the 8 AM slot, you may re-render and update the booked post.

## 5. Make the reel
Follow PROCEDURE.md §B.3 for scene content. Copy the latest `gate90/content/dayNN_reel_spec.json` for
the format. **Changes from the old procedure:**

**Voice: Hinglish DIG Voice (Naveen, 13 Dec 2026).**
- Use the DIG Voice software on this laptop, the same voice and style as Naveen's lecture videos. Follow
  `gate90/VOICE_DIG_LOCAL.md` (written on the first run). ElevenLabs is no longer used: its credits are
  exhausted and the plan is not being renewed.
- Write each scene's `voice` line in **Hinglish**, like a friendly lecturer: Hindi in Devanagari for the
  talking, English (Latin script) for technical terms and exam words ("IC engines", "Otto cycle",
  "compression ratio", "practice PDF", "test", "GATE"). Numbers as spoken ("उनचास", "सात से नौ बजे"),
  acronyms spaced ("G A T E", "I C engines"). About 30 words at most per scene, and short sentences.
  On-screen text stays **English**.
- The renderer's welcome and end-card voice lines are English constants (`WELCOME`, `END` in
  render_challenge.py). Give Hinglish versions through the spec: `end_voice` is supported. For the
  welcome, set `"welcome": false` and open with the hook, or add a spec field to the renderer (commit
  the change).
- Getting the audio into the renderer: make one audio file per line with DIG Voice. Convert each to
  44.1 kHz mono WAV and save it at the renderer's cache path:
  `<folder of spec "out">/.tts_cache/<sha1("{voice_id}|{speed}|{tts_model}|{text}")[:16]>.wav`, using
  voice_id, speed and tts_model from `tooling/config.json` (see `tts()` in render_challenge.py). Then run
  the renderer with `XI` set to any dummy value. It uses the cached clips and never calls ElevenLabs.
  Cleaner option: add a `--voice-dir` option to the renderer that reads `001.wav, 002.wav …` in scene
  order, and commit it.
- **Never publish a silent or placeholder voice.** If DIG Voice fails, use vidIQ Raju as above and say
  so. If that also fails, stop and notify Naveen.

**Scenes** (from PROCEDURE.md §B.3):
- Hook ["DAY N/90", short subject].
- Card "Today's Topic".
- Steps "Cover Today": 3–4 items of 30 characters or fewer.
- Card "Quick Tip": one correct high-yield fact, 3 lines.
- Dates "Today's Plan": Practice PDF → "Telegram, now"; Test (₹1 course) → "7 to 9 PM" (mock days:
  "Mock (₹1 course)" → "7 to 11 PM", and say 65 questions, 3 hours); Take test → "Telegram link /
  website"; Toppers → "Next reel". The voice must say to take the test through the link in our Telegram
  channel, or on our website (mobile or laptop).
- LAST, `toppers` "Day P Toppers": everyone ranked 1–3, ties included, names spelled exactly as on the
  screenshot, marks "x/30" ("x/100" for mocks).
- Footer "Day N/90  •  <Days to GATE> days to GATE 2027". No calendar dates in the reel.
- Keep every script original. Vary the hook, the tip and the wording from earlier days (YOUTUBE_RULES §1).

Render, then look at 3 or more frames (hook, a middle scene, toppers). Check the length with ffprobe.

## 6. Thumbnail and cover (Naveen, 13 Dec 2026: vidIQ makes the YouTube thumbnail)
- **YouTube thumbnail**: make it with vidIQ (`vidiq_generate_thumbnail`; `vidiq_score_thumbnail` is
  optional). Content: "DAY N/90", the topic, "GATE ME 90 Days Challenge", "Test Tonight 7 PM". Use the
  channel's indigo/violet look.
- The thumbnail must not show realistic AI people, topper faces, State Emblem or organisation logos,
  misleading text, or a "NEW GOVT JOB" header (YOUTUBE_RULES §4, §6, §7). Keep the vertical (9:16)
  version as the Shorts cover.
- Download it, check it by eye, and host it next to the reel (`gate90/reels/DayN_cover.jpg`, or Drive).
  Pass it to Metricool as `videoThumbnailUrl`. YouTube only shows custom thumbnails on Shorts when the
  channel has that enabled; send it anyway. If Metricool rejects the field, book without it and say so.
- Fallback if vidIQ fails: `tooling/scripts/thumbnail.py <dir>/DayN --org "GATE ME" --big "DAY N/90"
  --line "<Topic>" --badge "Test Tonight 7 PM" --badge2 "<X> Days to GATE" --header "90 DAYS CHALLENGE"`.

## 7. Host and book
1. Copy `DayN_reel.mp4` and `DayN_cover.jpg` to `gate90/reels/`, delete reels of days older than N−3,
   commit and push, then wait until the raw URL returns HTTP 200. If GitHub fails, use Drive as in
   section 2.
2. Run getBrandSettings (brand 7269466). If a network is disconnected, book the connected ones and tell
   Naveen which to reconnect.
3. Run the **YOUTUBE_RULES.md pre-publish check** (all 10 points) on the reel, title, description and
   thumbnail. If it fails and you can't fix it, don't book. Tell Naveen why.
4. Call `createScheduledPost`: blogId 7269466, the date from section 4, timezone Asia/Calcutta.
   - Providers: youtube, instagram, facebook. `media` = [raw MP4 URL]; `videoThumbnailUrl` = cover URL.
   - YouTube: `youtubeData` {title: "Day N/90 | <Topic> | GATE ME 90 Days Challenge #Shorts" (95
     characters or fewer), type "short", privacy "public", category "EDUCATION", madeForKids false,
     isAiGeneratedContent false (stylised graphics + narration don't need the label; set true if any
     realistic AI person or scene appears), tags relevant to this day only}.
   - Instagram: `instagramData` {type "REEL", showReelOnFeed true, isAiGenerated true}.
   - Facebook: `facebookData` {type "REEL" if the reel is 90 s or shorter, otherwise "POST"; title = the
     YouTube title without #Shorts}.
   - `text` (description), in this order: day line; topic; today's plan (free practice PDF on Telegram;
     test 7–9 PM, mocks 7–11 PM, in the ₹1 "GATE ME 90 Days Challenge" course); "Comment GATE90 to get
     all the links"; the course link; "Take the test through the link in our Telegram channel or on our
     website (works on mobile and laptop)"; Telegram https://t.me/digcareerthrust; Website
     https://web.digcareerthrust.com; 4–6 relevant hashtags (#GATE2027 #GATEME #MechanicalEngineering …).
5. Confirm with `getScheduledPosts` (that date ± 1 day). Add N to `reel_scheduled`, commit and push.

## 8. Rules that never change
- YOUTUBE_RULES.md applies to everything: original script each day, no promised ranks or results, no
  "guaranteed selection", no third-party clips, music or images, madeForKids false, honest titles and
  thumbnails.
- Toppers: names and marks only, and photos only if the student sent one. No AI likeness of real people.
- Never print or commit any API key, token or password. Never commit test questions.
- Don't edit or delete posts that are already live. Flag problems to Naveen instead.

## 9. Ending each run
- Success: finish with one line, e.g. "Day 49 booked for Mon 14 Dec 08:00 IST (with toppers, voice: DIG
  Voice, thumbnail: vidIQ) — YT/IG/FB". No notification is needed for a normal success.
- Anything that stops a booking (voice, GitHub or Drive hosting, Metricool, a disconnected network, a
  failed rules check): send Naveen a **push notification** straight away. Name the day, what failed and
  what he must do (for example "post by hand" or "reconnect Instagram in Metricool").
