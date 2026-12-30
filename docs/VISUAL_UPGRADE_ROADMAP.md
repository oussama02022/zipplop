# Zipplop - Visual Upgrade Roadmap

Rule for every phase: gameplay (physics, sizes, hitboxes, spawn odds, scoring) does not change.
Every phase ends with a green **Build APK** run and a review of the emulator screenshots.

## Phase 1 - Hero, platforms, pickups (this change)
- **Files:** `tools/paint.py`, `Scenery.kt`, `Art.kt`, `ZipplopGame.kt` (drawing only).
- **Assets:** `sprites.png` + `sprites.atlas`: jelly body and gloss, tuft, eyes, mouths, cheeks, pillars and
  caps per world, coin, power orbs, glow, sparkle.
- **Improves:** hero identity and expression, world-specific platforms, consistent upper-right light,
  textured pickups, haze that separates the gameplay plane.
- **Performance:** one 2048x1024 atlas (about 11 MB with mipmaps); fewer primitive vertices than before.
- **Testing:** all four worlds, charge/jump/death poses, shop skins and hats, moving/crumbling/spring platforms.

## Phase 2 - Living environments (done in 0.8)
- **Files:** `tools/paint.py`, new `tools/flora.py`, new `Environment.kt`.
- **Assets:** repainted sky/far/mid/near per world, `env_<world>.atlas` (three landmarks, three foreground
  clumps, two hanging boughs), leaf and snowflake particles.
- **Improves:** depth, a distinct identity per world, less visible repetition, ambient life, layered
  world cross-fade.
- **Performance:** about 30 MB of textures per world; only the current and next world are resident,
  the next one loading in the background.
- **Testing:** every world at 16:9, 20:9, 22:9 and 16:10 (`ci/smoke.sh`), memory dump per size.

## Phase 3 - Motion and effects
- **Files:** `Scenery.kt`, `Art.kt`, new `Effects.kt`.
- **Assets:** leaf, petal, snowflake, ember, dust, splash sprites.
- **Improves:** textured weather, landing splashes, swaying vines, perfect-landing celebration.
- **Performance:** pooled particles with a hard cap of 200; no per-frame allocation.
- **Testing:** frame time during bursts; effects never hide the landing spot.

## Phase 4 - Interface
- **Files:** `Art.kt`, `ZipplopGame.kt` (HUD only), `tools/paint.py`, launcher icon.
- **Assets:** painted logo, nine-patch panels and buttons, icons, shop cards, adaptive icon.
- **Improves:** menu, shop and game-over screens match the world art.
- **Performance:** UI sprites join the atlas.
- **Testing:** 16:9 to 21:9 aspect ratios, display cutouts, touch target sizes.

## Phase 5 - Polish and devices
- **Files:** `MainActivity.kt`, `AndroidManifest.xml`, `ci/smoke.sh`.
- **Assets:** none required.
- **Improves:** cutout handling (black band at the top on notched screens), shader-based colour grading if budget allows.
- **Performance:** profile on a low-end device; consider a half-resolution asset set.
- **Testing:** real devices, 16 KB page check, release bundle.
