# Clean my voice

I record in a crowded café. My mic is good, but I still sounded like I was inside a bucket.

This is the skill I use to fix it. Give it a bad recording and it gives you a full, close voice. It runs on your own computer, and nothing is uploaded.

Listen to [before and after](examples/ab.wav). It is the same recording: the raw one first, then the clean one.

## Use it with Claude Code

```bash
git clone https://github.com/saitec/clean-my-voice ~/.claude/skills/clean-my-voice
```

Then say "clean the voice in this video" and give it the file.

## Use it by itself

You need [uv](https://docs.astral.sh/uv/). It installs the rest.

```bash
uv run clean_voice.py talk.mov
```

You get `talk (clean).mov` with the same picture and a new voice. Audio files work too. The first run downloads a model of about 900 MB.

## What it does

1. **Takes out the room.** Your voice reaches the mic straight, and then again off the table a few thousandths of a second later. That second copy is the hollow sound. A small AI model cuts the sound into 60 bands and decides, moment by moment, what is voice and what is not.
2. **Brings the body back.** It measures your voice and moves its tone towards a full, close one, then evens out the loud and quiet parts gently.
3. **Makes it work on small speakers.** A phone cannot really play deep notes. So the script adds the notes just above them, and your brain fills in the bass.

## What I measured

| Test | Before | After |
|---|---|---|
| My recording, how long words ring (12 seconds) | 169 ms | 75 ms |
| My recording, distance from a full voice | 3.8 dB | 1.2 dB |
| Voice above a made-up café crowd, in the pauses | 11 dB | 46 dB |

The crowd in the last row is a test I built from six voices and clinking cups. Your café will be different. I have only tested it on my own voice so far, so if yours sounds odd, open an issue.

## What it cannot do

It cannot bring back what the mic never heard. Stay about a fist away from the mic and put something soft on the table. Do not run it on a finished video with music, because it will try to remove the music.

Only clean recordings you have the right to use.

## Credits

- The model is [dereverb_mel_band_roformer](https://huggingface.co/anvuew/dereverb_mel_band_roformer) by anvuew, listed there as GPL-3.0. It is not in this repo. The script downloads it.
- It runs through [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator), which is MIT.
- The code in this repo is MIT.
