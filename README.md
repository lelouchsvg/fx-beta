# fx-beta

Free VFX and SFX skills for Claude Code (and anyone making Roblox games). Merry Christmas.

| Moon | Heal | Pop |
|---|---|---|
| ![Moon](examples/moon.gif) | ![Heal](examples/heal.gif) | ![Pop](examples/pop.gif) |

Recorded in a Studio playtest.

## What is inside
- `skills/roblox-vfx` - FxKit (plays an effect from a small table), three finished effects, their hand-painted
  textures, and the painting kit used to match a reference picture.
- `skills/roblox-sfx` - a tool that builds game sounds by layering real CC0 recordings. No synthesis.
  It ships without example sounds: the ones made so far did not pass review.

Each effect here was compared with its reference by a separate AI reviewer that had not seen the work, and only
those scoring 8 out of 10 were kept. No person scored them.

## Install for Claude Code
Copy the two folders in `skills/` into `~/.claude/skills/`, then ask Claude for the effect or sound you want.

## Use without Claude
1. `python skills/roblox-vfx/scripts/install_local.py` puts the textures into Studio on your PC.
2. Put `FxKit` and `Ground` (in `skills/roblox-vfx/lua`) in a ReplicatedStorage folder, with `effects` beside them.
3. In a LocalScript:

```lua
local fx = game.ReplicatedStorage.fx
local FxKit = require(fx.FxKit)
FxKit.play(require(fx.effects.Moon), CFrame.new(0, 4, 0))
```

`rbxasset://` files are seen only on your PC. To publish a game, upload the PNGs and set `FxKit.textures`
to the asset ids. Sounds are optional: set `FxKit.sounds.moon`, `.heal` or `.pop` to your own.

Painting needs Python with `numpy`, `scipy` and `pillow`. Sounds need `numpy` and `ffmpeg`.

## Licence
MIT.
