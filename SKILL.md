---
name: clean-my-voice
description: Clean up a voice recording made in a bad place (a café, an empty room, a bare desk) so it sounds full and close. Removes room echo, hollowness and background noise, then restores the body of the voice so it holds up on AirPods, laptop and phone speakers. Works on audio and on video files, keeps the picture untouched, and runs on the user's own computer. Use when someone says their audio sounds hollow, echoey, roomy, thin, tinny, noisy or "like a bathroom", or asks to clean, fix, enhance or master a voice recording, podcast, reel or talking-head video.
---

# Clean my voice

One script does the work: `clean_voice.py`, next to this file. It needs [uv](https://docs.astral.sh/uv/), which installs everything else on the first run.

## Do this

1. **Run it.** Quote paths that have spaces.
   ```bash
   uv run clean_voice.py "talk.mov" --compare "before-after.wav"
   ```
   It writes `talk (clean).mov` next to the original. The original is never changed. The first run downloads a model of about 900 MB, so tell the person before you start.
2. **Read the two lines it prints**, `before` and `after`.
   - `ring` is how long words hang in the air. Over 120 ms sounds like a room. Under 90 ms sounds close.
   - `tone off by` is the distance from a full, close voice. Under about 2.5 dB is good.
3. **Check the words.** If you have a way to transcribe, compare the transcript before and after. No word may be missing.
4. **Give them the comparison file** and ask them to listen on the speakers their audience uses. You cannot hear it. Say that you measured it, not that it sounds good.

## Options

- `--deeper 1` or `--deeper 2`: a slightly deeper voice. Only when asked.
- `--loudness -14`: louder. The default of -16 LUFS suits podcasts. Use -14 for reels and shorts.
- `--check file ...`: measures and changes nothing.
- A second file name sets the output: `.wav`, `.m4a`, `.mp3`, or a video when the input is a video.

## Order in an edit

Clean the raw recording first, then cut, then add music. Never run it on a finished mix, because it treats music as something to remove. Never run it twice on the same file.

## When it does not work

- **Still echoey:** the person was too far from the mic. Nothing brings back what the mic never got. Suggest a fist's distance and something soft on the table.
- **Words sound chewed:** the noise was as loud as the voice. Say so, and suggest a new take.
- **Two people talking:** it keeps the main voice and may damage the other one. Clean each person's track by itself.
- **It takes long:** a 20 second clip took about 20 seconds on a recent Mac, and computers without a graphics chip are slower.
