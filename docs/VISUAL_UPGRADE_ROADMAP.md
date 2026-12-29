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

## Phase 2 - Living backgrounds
- **Files:** `tools/paint.py`, `Scenery.kt`.
- **Assets:** repainted far/mid/near layers with landmarks (giant mushrooms, arches, frozen falls), clouds,
  aurora, foreground foliage frames.
- **Improves:** depth, sense of place, fewer visible repeats.
- **Performance:** keep layer count; foreground is a few atlas sprites, not a full-screen layer.
- **Testing:** long runs for tiling seams, world cross-fade.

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
