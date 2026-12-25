---
name: roblox-vfx
description: Build Roblox VFX (slashes, hits, explosions, heals, level-ups, seals) as hand-painted textures played by layered ParticleEmitters, matched against a reference picture. Use for any request to make, copy, improve or review particles, emitters or ability effects in Roblox.
---

# Roblox VFX

The look comes from the textures. Paint each one to the picture you are matching, then let a few emitters move it.

## Files
- `lua/FxKit.luau` - builds and plays an effect from a plain table (`play`, `freeze`, `build`, `count`).
- `lua/Ground.luau` - turns picture pixels into floor positions for effects that lie on the ground.
- `lua/effects/*.luau` - finished effects. Read the closest one before writing a new one.
- `textures/` - their painted PNGs (1024x1024; `*_in` / `*_out` are 4x4 flipbooks).
- `scripts/brush.py` - paint in the reference picture's own pixel coordinates.
- `scripts/paint_refs.py` - the painters for every finished effect. `python paint_refs.py ../textures [name...]`
- `scripts/install_local.py` - copy textures into Studio so they show before any upload.

## Use an effect
1. `python scripts/install_local.py`
2. Put `FxKit` and `Ground` in a ReplicatedStorage folder, and the effect modules in an `effects` folder beside them.
3. From a LocalScript:
```lua
local FxKit = require(game.ReplicatedStorage.fx.FxKit)
FxKit.sounds.moon = "rbxassetid://..." -- optional: your own sound; unset is silent
FxKit.play(require(game.ReplicatedStorage.fx.effects.Moon), CFrame.new(0, 4, 0), { scale = 1.5 })
```
For a published game, upload the PNGs and set `FxKit.textures.<name>` to the ids.
Ask the user before uploading anything to their account.

## Make a new effect
1. Get one reference picture (or a few frames). Do not ship it: paint your own pixels.
2. In `paint_refs.py`, add a painter: `Canvas(box=(x0, y0, side), bg=<reference background colour>)`. Trace shapes with
   `shape` / `stroke` using the reference's pixel coordinates; use the colours you SEE there.
3. Paint the hard shapes first, then fringe, halo and hot core as blurred copies. Soft edges and glow are most of the gap.
4. Write the effect table: the held picture, a draw-on and a tear-off flipbook, sprites that move on their own.
   `billboard = true` faces the camera; `upright = true` stands on the floor and turns to face it.
5. Render it in Studio with `FxKit.freeze(spec, at, t)` in front of a flat backdrop of the reference colour
   (camera FieldOfView 20, distance `(studs / 2) / tan(10 deg)`), and put both pictures side by side.
6. Have a fresh agent that has not seen your work score the pair 0-10. Fix what it names. Keep the effect at 8 or more.
7. Play it in a playtest and record it: a still over a flat backdrop hides hard quad edges that show on a floor.

## Things that cost hours
- A ParticleEmitter draws at twice its `Size`.
- A size sequence that starts at 0 is invisible under `freeze`.
- Studio's default tonemapper shifts colours; set a ColorGradingEffect with `TonemapperPreset.Retro` when comparing.
- A flat ground particle: `orient = "flat"`, emission Top, texture mirrored left to right.
- Flipbooks: `FlipbookBlendFrames` off keeps hand-drawn frames crisp.
