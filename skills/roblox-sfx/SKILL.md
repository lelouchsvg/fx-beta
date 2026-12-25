---
name: roblox-sfx
description: Make game sound effects for Roblox by cutting, pitching and layering real CC0 recordings. Use for any request for SFX for attacks, spells, explosions, heals, level-ups or UI. Never synthesizes sound.
---

# Roblox SFX

Layer real recordings. Never use oscillators, noise generators or placeholder beeps.

`scripts/sfx.py` needs Python with numpy, and ffmpeg.

```
python scripts/sfx.py search "glass chime"                     # CC0 recordings on Freesound
python scripts/sfx.py fetch recipes/*.json                     # download what the recipes name
python scripts/sfx.py scan sfx_src                             # start, peak and bands of each file
python scripts/sfx.py build recipes/*.json -o out              # render (--variants 3 for takes)
python scripts/sfx.py check out/*.ogg
python scripts/sfx.py credits recipes/*.json -o CREDITS.md
```

Write one JSON recipe per sound in `recipes/` (format at the top of `sfx.py`). It is usually three or four layers:
- the transient (what says "it happened"), aligned by its peak to the moment in the picture;
- the body (what it is made of);
- the tail or sparkle, quieter, often the same hit replayed as `notes`.

Rules:
- Ask before downloading. `fetch` refuses any recording whose page does not say CC0.
- High-pass each layer: phone speakers drop everything under 300 Hz, so a sound built on rumble vanishes.
- One attack. A second bump reads as a double hit; shape the die-away with `env`.
- You cannot hear. Do not say how it sounds. Measure it (waveform, spectrogram, or the `earshot` tool if installed)
  and have the user listen.
- Upload to the user's Roblox account only after a yes.
