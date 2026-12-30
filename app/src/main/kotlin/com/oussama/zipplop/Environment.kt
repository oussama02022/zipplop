package com.oussama.zipplop

import com.badlogic.gdx.assets.AssetManager
import com.badlogic.gdx.assets.loaders.TextureLoader.TextureParameter
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.GL20
import com.badlogic.gdx.graphics.Texture
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.graphics.g2d.TextureAtlas
import com.badlogic.gdx.graphics.g2d.TextureRegion
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.Disposable

// Painted layers: width and height in world units (see tools/paint.py)
private const val FAR_W = 1280f
private const val FAR_H = 960f
private const val MID_W = 1360f
private const val MID_H = 850f
private const val NEAR_W = 1360f
private const val NEAR_H = 595f
private const val LAYER_BOTTOM = -430f // relative to the platform surface

/**
 * Everything around the platforms: painted parallax layers, landmarks, foreground plants,
 * ambient life and the change from one world to the next.
 * All drawing is in screen (HUD) units and allocates nothing per frame.
 */
class Environment(sprites: TextureAtlas) : Disposable {
    private val glow = sprites.findRegion("glow")
    private val ray = sprites.findRegion("ray")
    private val haze = sprites.findRegion("haze")
    private val sparkle = sprites.findRegion("sparkle")
    private val leaf = sprites.findRegion("leaf")
    private val flake = sprites.findRegion("flake")

    private class World(
        val sky: Texture, val far: Texture, val mid: Texture, val near: Texture,
        val heroes: Array<TextureRegion>, val fronts: Array<TextureRegion>, val hangs: Array<TextureRegion>,
    )

    private val assets = AssetManager()
    private val loaded = arrayOfNulls<World>(THEMES.size)
    private val queued = BooleanArray(THEMES.size)

    private val hazes = arrayOf(
        Color.valueOf("dcefd8"), Color.valueOf("f7b28c"), Color.valueOf("33508c"), Color.valueOf("8fb0d8"),
    )
    private val hazeStrength = floatArrayOf(0.26f, 0.26f, 0.26f, 0.44f)

    private fun files(i: Int) = listOf("sky", "far", "mid", "near").map { "${THEMES[i].name}_$it.png" }
    private fun atlasFile(i: Int) = "env_${THEMES[i].name}.atlas"

    private fun queue(i: Int) {
        if (queued[i]) return
        queued[i] = true
        val smooth = TextureParameter().apply {
            minFilter = Texture.TextureFilter.Linear
            magFilter = Texture.TextureFilter.Linear
        }
        for (f in files(i)) assets.load(f, Texture::class.java, smooth)
        assets.load(atlasFile(i), TextureAtlas::class.java)
    }

    private fun unload(i: Int) {
        if (!queued[i]) return
        queued[i] = false
        loaded[i] = null
        for (f in files(i)) assets.unload(f)
        assets.unload(atlasFile(i))
    }

    private fun world(i: Int): World {
        loaded[i]?.let { return it }
        queue(i)
        for (f in files(i)) assets.finishLoadingAsset<Texture>(f)
        assets.finishLoadingAsset<TextureAtlas>(atlasFile(i))
        val (sky, far, mid, near) = files(i).map { assets.get(it, Texture::class.java) }
        val atlas = assets.get(atlasFile(i), TextureAtlas::class.java)
        fun pieces(name: String, n: Int) = Array<TextureRegion>(n) { atlas.findRegion("${name}_$it") ?: error("Missing $name") }
        return World(sky, far, mid, near, pieces("hero", 3), pieces("front", 3), pieces("hang", 2)).also { loaded[i] = it }
    }

    /**
     * Keeps in memory only the world on screen, the one fading out, and afterwards the next one,
     * which loads in the background so reaching it does not stutter.
     */
    fun stream(current: Int, previous: Int, mix: Float) {
        val fading = mix < 1f
        val ahead = (current + 1) % THEMES.size
        for (i in THEMES.indices) {
            val wanted = i == current || (fading && i == previous) || (!fading && i == ahead)
            if (!wanted) unload(i)
        }
        if (!fading) queue(ahead)
        assets.update()
    }

    private fun smooth(v: Float): Float {
        val t = MathUtils.clamp(v, 0f, 1f)
        return t * t * (3f - 2f * t)
    }

    // Layers change one after another: sky first, plants last
    private fun step(mix: Float, k: Int) = smooth(mix * 1.6f - k * 0.2f)

    private fun hash(i: Int, salt: Int): Float {
        var h = i * 374761393 + salt * 668265263
        h = (h xor (h ushr 13)) * 1274126177
        return ((h xor (h ushr 16)) and 0xffff) / 65535f
    }

    private fun wrap(v: Float, size: Float) = ((v % size) + size) % size

    private fun additive(batch: SpriteBatch) = batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE)
    private fun normal(batch: SpriteBatch) = batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)

    private fun dot(batch: SpriteBatch, r: TextureRegion, x: Float, y: Float, w: Float, h: Float = w, angle: Float = 0f) {
        batch.draw(r, x - w / 2, y - h / 2, w / 2, h / 2, w, h, 1f, 1f, angle)
    }

    /** Everything behind the platforms. */
    fun background(batch: SpriteBatch, w: Float, h: Float, scroll: Float, time: Float, current: Int, previous: Int, mix: Float) {
        val next = world(current)
        val old = if (mix < 1f) world(previous) else null
        val ground = h / 2 - 150f
        val base = ground + LAYER_BOTTOM

        // Sky
        batch.color = Color.WHITE
        if (old != null) batch.draw(old.sky, 0f, 0f, w, h)
        batch.setColor(1f, 1f, 1f, if (old != null) step(mix, 0) else 1f)
        batch.draw(next.sky, 0f, 0f, w, h)
        if (old != null) skyLife(batch, w, h, time, previous, 1f - step(mix, 0))
        skyLife(batch, w, h, time, current, step(mix, 0))

        fade(batch, old?.far, next.far, w, base, scroll * 0.06f, FAR_W, FAR_H, step(mix, 1), mix)
        fade(batch, old?.mid, next.mid, w, base, scroll * 0.18f, MID_W, MID_H, step(mix, 2), mix)
        lightShafts(batch, w, h, time, current)

        if (old != null) landmarks(batch, old, previous, w, ground, scroll, time, 1f - step(mix, 2))
        landmarks(batch, next, current, w, ground, scroll, time, if (old != null) step(mix, 2) else 1f)

        if (old != null) distant(batch, w, h, ground, scroll, time, previous, 1f - step(mix, 2))
        distant(batch, w, h, ground, scroll, time, current, if (old != null) step(mix, 2) else 1f)

        fade(batch, old?.near, next.near, w, base, scroll * 0.4f, NEAR_W, NEAR_H, step(mix, 3), mix)

        // Air between the scenery and the platforms, so the game stays readable
        val from = hazes[previous]
        val to = hazes[current]
        val t = if (old != null) smooth(mix) else 1f
        batch.setColor(
            MathUtils.lerp(from.r, to.r, t), MathUtils.lerp(from.g, to.g, t), MathUtils.lerp(from.b, to.b, t),
            MathUtils.lerp(hazeStrength[previous], hazeStrength[current], t),
        )
        batch.draw(haze, 0f, 0f, w, ground + 60f)

        if (old != null) drifting(batch, w, h, scroll, time, previous, 1f - smooth(mix))
        drifting(batch, w, h, scroll, time, current, if (old != null) smooth(mix) else 1f)

        // A breath of light while one world turns into the next
        if (old != null) {
            additive(batch)
            batch.setColor(1f, 0.93f, 0.8f, 0.3f * MathUtils.sin(mix * MathUtils.PI))
            dot(batch, glow, w * 0.74f, h * 0.75f, h * 1.6f)
            normal(batch)
        }
        batch.color = Color.WHITE
    }

    private fun fade(
        batch: SpriteBatch, old: Texture?, next: Texture, w: Float, y: Float, scroll: Float,
        width: Float, height: Float, amount: Float, mix: Float,
    ) {
        if (old != null) {
            batch.setColor(1f, 1f, 1f, 1f - amount)
            tile(batch, old, w, y, scroll, width, height)
        }
        batch.setColor(1f, 1f, 1f, if (mix < 1f) amount else 1f)
        tile(batch, next, w, y, scroll, width, height)
    }

    private fun tile(batch: SpriteBatch, texture: Texture, w: Float, y: Float, scroll: Float, width: Float, height: Float) {
        var x = -wrap(scroll, width)
        while (x < w) {
            batch.draw(texture, x, y, width, height)
            x += width
        }
    }

    // Large pieces at uneven distances, so the painted layers never read as a repeating strip
    private fun landmarks(batch: SpriteBatch, world: World, index: Int, w: Float, ground: Float, scroll: Float, time: Float, alpha: Float) {
        val spacing = 540f
        val moved = scroll * 0.28f
        var cell = MathUtils.floor((moved - 300f) / spacing)
        while (cell * spacing - moved < w + 300f) {
            val x = cell * spacing - moved + hash(cell, index) * 240f
            val size = 0.72f + 0.3f * hash(cell, index + 11)
            val piece = world.heroes[((cell + index) % 3 + 3) % 3]
            val width = 240f * size
            val height = 360f * size
            val y = ground - 70f - 50f * hash(cell, index + 23)
            val sway = 0.5f * MathUtils.sin(time * 0.7f + cell)
            batch.setColor(0.93f, 0.93f, 0.95f, 0.94f * alpha)
            batch.draw(piece, x - width / 2, y, width / 2, 0f, width, height, 1f, 1f, sway)
            cell++
        }
    }

    // Stars, aurora and shooting stars sit on the sky, behind the mountains
    private fun skyLife(batch: SpriteBatch, w: Float, h: Float, time: Float, index: Int, alpha: Float) {
        if (alpha <= 0f) return
        if (index == 1) {
            // Slow clouds catching the last sun
            for (i in 0 until 5) {
                val width = 170f + 120f * hash(i, 91)
                val x = wrap(hash(i, 92) * w + time * (4f + 5f * hash(i, 93)), w + width * 2f) - width
                batch.setColor(1f, 0.72f + 0.16f * hash(i, 94), 0.62f, 0.3f * alpha)
                val y = h * (0.62f + 0.07f * i)
                dot(batch, glow, x, y, width, width * 0.22f)
                dot(batch, glow, x + width * 0.22f, y + 9f, width * 0.6f, width * 0.2f)
            }
            return
        }
        if (index != 2 && index != 3) return
        additive(batch)
        if (index == 2) {
            for (i in 0 until 36) {
                val twinkle = maxOf(0f, MathUtils.sin(time * (0.8f + hash(i, 3) * 1.6f) + i * 2.4f))
                batch.setColor(0.85f, 0.9f, 1f, alpha * twinkle * 0.9f)
                dot(batch, sparkle, hash(i, 1) * w, h * (0.56f + 0.43f * hash(i, 2)), 5f + 7f * hash(i, 4))
            }
            val phase = wrap(time, 9f)
            if (phase < 0.8f) {
                val t = phase / 0.8f
                val shot = MathUtils.floor(time / 9f)
                val x = w * (0.15f + 0.6f * hash(shot, 5)) - t * 190f
                val y = h * (0.93f - 0.12f * hash(shot, 6)) - t * 110f
                batch.setColor(0.9f, 0.95f, 1f, alpha * MathUtils.sin(t * MathUtils.PI))
                dot(batch, ray, x, y, 7f, 110f, -60f)
            }
        } else {
            for (i in 0 until 7) {
                val wave = MathUtils.sin(time * 0.35f + i * 1.3f)
                if (i % 2 == 0) batch.setColor(0.4f, 1f, 0.75f, alpha * (0.11f + 0.06f * wave))
                else batch.setColor(0.6f, 0.65f, 1f, alpha * (0.11f + 0.06f * wave))
                dot(batch, ray, w * (i + 0.5f) / 7f + 14f * wave, h * 0.8f + 18f * wave, 80f, h * 0.3f, -10f)
            }
        }
        normal(batch)
    }

    // Far-off movement, between the painted hills and the near plants
    private fun distant(batch: SpriteBatch, w: Float, h: Float, ground: Float, scroll: Float, time: Float, index: Int, alpha: Float) {
        if (alpha <= 0f) return
        if (index < 2) {
            // Now and then a few birds cross
            val phase = wrap(time + index * 7f, 17f)
            if (phase < 11f) for (i in 0 until 3) {
                val x = -40f + phase * (w + 120f) / 11f - i * 24f
                val y = h * 0.7f + 13f * hash(i, 95) * i + 6f * MathUtils.sin(time + i)
                val flap = 16f + 26f * MathUtils.sin(time * 8f + i * 2f)
                batch.setColor(0.16f, 0.2f, 0.25f, 0.55f * alpha)
                dot(batch, glow, x - 4f, y, 12f, 3f, -flap)
                dot(batch, glow, x + 4f, y, 12f, 3f, flap)
            }
        }
        when (index) {
            0 -> for (i in 0 until 5) {
                // Tiny insects hovering in pairs of wings
                val x = wrap(hash(i, 96) * w - scroll * 0.3f, w) + MathUtils.sin(time * 2.3f + i) * 18f + MathUtils.sin(time * 5.1f + i * 3f) * 5f
                val y = ground + 20f + 110f * hash(i, 97) + MathUtils.cos(time * 3.1f + i) * 9f
                batch.setColor(1f, 1f, 1f, 0.6f * alpha)
                dot(batch, glow, x, y + 2f, 7f, 2f + 2f * MathUtils.sin(time * 40f + i))
                batch.setColor(0.15f, 0.12f, 0.05f, 0.85f * alpha)
                dot(batch, glow, x, y, 5f, 4f)
            }
            1 -> {
                additive(batch)
                batch.setColor(1f, 0.5f, 0.2f, (0.07f + 0.04f * MathUtils.sin(time * 0.4f)) * alpha)
                dot(batch, glow, w * 0.7f, h * 0.62f, h * 0.9f)
                normal(batch)
            }
            2 -> {
                additive(batch)
                // The moon breathes, and small lamps glimmer far away
                batch.setColor(0.6f, 0.72f, 1f, (0.09f + 0.05f * MathUtils.sin(time * 0.3f)) * alpha)
                dot(batch, glow, w * 0.74f, h * 0.78f, h * 0.55f)
                for (i in 0 until 9) {
                    val x = wrap(hash(i, 98) * w - scroll * 0.1f, w)
                    val y = ground - 10f + 90f * hash(i, 99)
                    batch.setColor(if (i % 3 == 0) 0.5f else 1f, 0.8f, if (i % 3 == 0) 1f else 0.45f,
                        (0.35f + 0.25f * MathUtils.sin(time * (0.7f + hash(i, 100)) + i)) * alpha)
                    dot(batch, glow, x, y, 9f)
                }
                normal(batch)
            }
            else -> for (i in 0 until 4) {
                // Cold mist sliding along the ground
                val x = wrap(hash(i, 101) * w + time * (9f + 6f * i) + gust(time) * 0.5f - scroll * 0.12f, w + 400f) - 200f
                batch.setColor(0.86f, 0.93f, 1f, 0.2f * alpha)
                dot(batch, glow, x, ground - 30f + 34f * i, 360f, 46f)
            }
        }
    }

    // Distance the wind has pushed things: a soft gust every 11 seconds, never jumping back
    private fun gust(time: Float) = MathUtils.floor(time / 11f) * 190f + 190f * smooth((wrap(time, 11f) - 7f) / 3f)

    // 0 in calm air, 1 at the height of a gust
    private fun gustStrength(time: Float) = MathUtils.sin(MathUtils.clamp((wrap(time, 11f) - 7f) / 3f, 0f, 1f) * MathUtils.PI)

    // Slow beams falling from the sun or moon in the upper right
    private fun lightShafts(batch: SpriteBatch, w: Float, h: Float, time: Float, index: Int) {
        additive(batch)
        for (i in 0..2) {
            val strength = 0.07f + 0.035f * MathUtils.sin(time * 0.5f + i * 2.1f)
            if (index == 2) batch.setColor(0.6f, 0.75f, 1f, strength * 0.8f)
            else batch.setColor(1f, 0.92f, 0.7f, strength)
            val width = 70f + i * 25f
            val length = h * 0.85f
            val left = w * (0.2f + 0.27f * i) - width / 2
            val angle = -28f + 2.5f * MathUtils.sin(time * 0.23f + i)
            batch.draw(ray, left, h - length, width / 2, length, width, length, 1f, 1f, angle)
        }
        normal(batch)
    }

    // Small life behind the platforms: fireflies, motes, leaves and snow
    private fun drifting(batch: SpriteBatch, w: Float, h: Float, scroll: Float, time: Float, index: Int, alpha: Float) {
        if (alpha <= 0f) return
        if (index == 3) {
            for (i in 0 until 60) {
                val speed = 20f + 34f * hash(i, 31)
                val x = wrap(hash(i, 32) * w - scroll * 0.2f + MathUtils.sin(time * 0.8f + i) * 14f + gust(time) * (0.5f + 0.5f * hash(i, 34)), w)
                val y = h - wrap(hash(i, 33) * h + time * speed, h)
                batch.setColor(1f, 1f, 1f, alpha * (0.45f + 0.4f * hash(i, 34)))
                dot(batch, glow, x, y, 4f + 7f * hash(i, 31))
            }
            return
        }
        // Leaves on the wind
        if (index != 2) {
            for (i in 0 until 12) {
                val speed = 22f + 26f * hash(i, 41)
                val x = wrap(hash(i, 42) * w - scroll * 0.3f - time * 12f + MathUtils.sin(time * 1.3f + i) * 30f, w + 40f) - 20f
                val y = h - wrap(hash(i, 43) * h + time * speed, h)
                if (index == 0) batch.setColor(0.45f + 0.35f * hash(i, 44), 0.72f, 0.22f, 0.9f * alpha)
                else batch.setColor(0.95f, 0.3f + 0.4f * hash(i, 44), 0.18f, 0.9f * alpha)
                val size = 9f + 8f * hash(i, 45)
                val spin = time * (40f + 60f * hash(i, 46)) + i * 37f
                dot(batch, leaf, x, y, size, size * 0.66f * (0.35f + 0.65f * kotlin.math.abs(MathUtils.sin(time * 2f + i))), spin)
            }
        }
        // Lights: pollen, golden motes rising, or fireflies
        additive(batch)
        val count = if (index == 2) 34 else 24
        for (i in 0 until count) {
            var x = wrap(hash(i, 51) * w - scroll * 0.25f + MathUtils.sin(time * (0.4f + hash(i, 52)) + i) * 26f, w)
            var y = h * (0.08f + 0.62f * hash(i, 53)) + MathUtils.cos(time * (0.3f + hash(i, 54)) + i * 2f) * 22f
            val pulse = 0.5f + 0.5f * MathUtils.sin(time * (1.4f + 1.8f * hash(i, 55)) + i * 1.7f)
            when (index) {
                0 -> batch.setColor(1f, 0.95f, 0.45f, alpha * (0.2f + 0.5f * pulse))
                1 -> {
                    y = wrap(hash(i, 53) * h + time * (10f + 22f * hash(i, 56)), h)
                    batch.setColor(1f, 0.72f, 0.3f, alpha * (0.25f + 0.5f * pulse))
                }
                else -> {
                    x = wrap(x + MathUtils.sin(time * 0.6f + i * 3f) * 30f, w)
                    batch.setColor(0.65f + 0.3f * hash(i, 57), 1f, 0.55f, alpha * pulse)
                }
            }
            val size = if (index == 2) 13f else 9f
            dot(batch, glow, x, y, size + 6f * pulse)
            dot(batch, glow, x, y, 4f)
        }
        normal(batch)
    }

    /** Plants and branches in front of the platforms, kept to the screen edges. */
    fun foreground(batch: SpriteBatch, w: Float, h: Float, scroll: Float, time: Float, current: Int, previous: Int, mix: Float) {
        if (mix < 1f) edges(batch, world(previous), previous, w, h, scroll, time, 1f - smooth(mix))
        val alpha = if (mix < 1f) smooth(mix) else 1f
        edges(batch, world(current), current, w, h, scroll, time, alpha)
        if (current == 3) closeSnow(batch, w, h, scroll, time, alpha)
        batch.color = Color.WHITE
    }

    private fun edges(batch: SpriteBatch, world: World, index: Int, w: Float, h: Float, scroll: Float, time: Float, alpha: Float) {
        // Ground plants along the bottom edge
        var spacing = 290f
        var moved = scroll * 1.2f
        var cell = MathUtils.floor((moved - 260f) / spacing)
        while (cell * spacing - moved < w + 260f) {
            if (hash(cell, index + 61) < 0.8f) {
                val x = cell * spacing - moved + hash(cell, index + 62) * 120f
                val size = 0.65f + 0.3f * hash(cell, index + 63)
                val piece = world.fronts[(hash(cell, index + 64) * 2.99f).toInt()]
                val width = 240f * size
                val height = 140f * size
                batch.setColor(1f, 1f, 1f, alpha)
                batch.draw(piece, x - width / 2, -14f, width / 2, 0f, width, height, 1f, 1f, 1.6f * MathUtils.sin(time * 1.1f + cell))
                if (index == 2) {
                    additive(batch)
                    batch.setColor(0.4f, 0.85f, 1f, alpha * (0.14f + 0.08f * MathUtils.sin(time * 1.7f + cell)))
                    dot(batch, glow, x, height * 0.55f, 150f * size)
                    normal(batch)
                }
            }
            cell++
        }
        // Boughs hanging from the top edge
        spacing = 430f
        moved = scroll * 0.7f
        cell = MathUtils.floor((moved - 260f) / spacing)
        while (cell * spacing - moved < w + 260f) {
            val x = cell * spacing - moved + hash(cell, index + 71) * 150f
            val size = 0.6f + 0.2f * hash(cell, index + 72)
            val piece = world.hangs[(hash(cell, index + 73) * 1.99f).toInt()]
            val width = 240f * size
            val height = 180f * size
            batch.setColor(1f, 1f, 1f, 0.96f * alpha)
            batch.draw(piece, x - width / 2, h - height + 4f, width / 2, height, width, height, 1f, 1f, 1.4f * MathUtils.sin(time * 0.9f + cell * 2f))
            cell++
        }
    }

    private fun closeSnow(batch: SpriteBatch, w: Float, h: Float, scroll: Float, time: Float, alpha: Float) {
        for (i in 0 until 14) {
            val speed = 55f + 45f * hash(i, 81)
            val x = wrap(hash(i, 82) * w - scroll * 0.6f + MathUtils.sin(time + i) * 24f + gust(time) * 1.3f, w + 40f) - 20f
            val y = h - wrap(hash(i, 83) * h + time * speed, h)
            val size = 9f + 10f * hash(i, 84)
            batch.setColor(1f, 1f, 1f, 0.7f * alpha)
            dot(batch, flake, x, y, size, size, time * 30f + i * 50f)
        }
        val wind = gustStrength(time)
        if (wind > 0f) for (i in 0 until 7) {
            val x = wrap(hash(i, 85) * w + gust(time) * 2.6f, w + 200f) - 100f
            batch.setColor(0.95f, 0.98f, 1f, 0.22f * wind * alpha)
            dot(batch, glow, x, h * (0.12f + 0.7f * hash(i, 86)), 130f, 5f, -4f)
        }
    }

    override fun dispose() = assets.dispose()
}
