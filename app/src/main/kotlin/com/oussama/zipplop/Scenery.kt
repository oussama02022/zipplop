package com.oussama.zipplop

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.GL20
import com.badlogic.gdx.graphics.Texture
import com.badlogic.gdx.graphics.g2d.NinePatch
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.Disposable

private const val LAYER = 1000f
private const val ROCK = 800f
private const val ROCKS = 5

/** Draws every picture of the game (made by tools/paint.py). */
class Scenery : Disposable {
    private val textures = HashMap<String, Texture>()
    private val tint = Color()
    private val rockNames = Array(ROCKS) { "rock$it" }
    private val skies = THEMES.map { get("${it.name}_sky") }
    private val layers = THEMES.map { t -> arrayOf(get("${t.name}_far"), get("${t.name}_mid"), get("${t.name}_near")) }
    private val patch: NinePatch

    init {
        // Load everything up front, so nothing stutters during play
        for (n in rockNames) get(n)
        for (n in listOf("grass", "grass_snow", "jelly", "shine", "glow", "dot", "coin", "orb", "wall", "spring",
            "hat_cap", "hat_glasses", "hat_bow", "hat_crown")) get(n)
        patch = NinePatch(get("ui"), 32, 32, 32, 32)
        patch.scale(0.75f, 0.75f)
    }

    private fun get(name: String) = textures.getOrPut(name) {
        Texture(Gdx.files.internal("$name.png")).apply {
            setFilter(Texture.TextureFilter.Linear, Texture.TextureFilter.Linear)
        }
    }

    fun background(batch: SpriteBatch, w: Float, h: Float, scroll: Float, world: Int, alpha: Float) {
        batch.setColor(1f, 1f, 1f, alpha)
        // The sky covers the screen without stretching the sun or the moon
        val sky = skies[world]
        val scale = maxOf(w / sky.width, h / sky.height)
        if (alpha >= 1f) batch.disableBlending()
        batch.draw(sky, (w - sky.width * scale) / 2, h - sky.height * scale, sky.width * scale, sky.height * scale)
        batch.enableBlending()
        val y = minOf(0f, h / 2 - 520f)
        val set = layers[world]
        layer(batch, set[0], w, y, scroll * 0.08f)
        layer(batch, set[1], w, y, scroll * 0.22f)
        layer(batch, set[2], w, y, scroll * 0.45f)
        batch.setColor(Color.WHITE)
    }

    private fun layer(batch: SpriteBatch, texture: Texture, w: Float, y: Float, scroll: Float) {
        val height = LAYER * texture.height / texture.width
        var x = -(((scroll % LAYER) + LAYER) % LAYER)
        while (x < w) {
            batch.draw(texture, x, y, LAYER, height)
            x += LAYER
        }
    }

    fun platform(batch: SpriteBatch, p: Platform, rockTint: Color, grassTint: Color, snow: Float, x: Float, sink: Float) {
        tint.set(rockTint)
        if (p.kind == Kind.CRUMBLE) tint.set(1f, 0.74f, 0.45f, 1f)
        if (p.range > 0f) tint.set(0.62f, 0.8f, 1f, 1f)
        batch.color = tint
        // The same platform always gets the same rock, sometimes mirrored
        val seed = kotlin.math.abs((p.baseX * 7f + p.w * 13f).toInt())
        val rock = get(rockNames[seed % ROCKS])
        val flip = seed % 2 == 0
        batch.draw(rock, x - p.w / 2, GROUND - ROCK - sink, p.w, ROCK, 0, 0, rock.width, rock.height, flip, false)
        val gw = p.w + 20f
        val gh = gw * 96f / 256f
        val gy = GROUND + gw * 40f / 256f - gh - sink
        batch.color = grassTint
        batch.draw(get("grass"), x - gw / 2, gy, gw, gh)
        if (snow > 0f) {
            batch.setColor(1f, 1f, 1f, snow)
            batch.draw(get("grass_snow"), x - gw / 2, gy, gw, gh)
        }
        batch.color = Color.WHITE
    }

    fun props(batch: SpriteBatch, p: Platform, time: Float, x: Float, sink: Float) {
        if (p.kind == Kind.SPRING) batch.draw(get("spring"), x - 26f, GROUND - 5f - sink, 52f, 24f)
        p.barrierX?.let { batch.draw(get("wall"), it - 10f, GROUND - 18f, 20f, BARRIER_HEIGHT + 18f) }
        if (p.coin) {
            val w = 5f + 21f * kotlin.math.abs(MathUtils.cos(time * 3f + p.baseX))
            batch.draw(get("coin"), p.x - w / 2, GROUND + 25f + 2f * MathUtils.sin(time * 4f + p.baseX), w, 26f)
        }
        p.orb?.let {
            val y = orbY(p, time)
            batch.color = it.color
            batch.draw(get("orb"), p.x - 15f, y - 15f, 30f, 30f)
            batch.color = Color.WHITE
        }
    }

    fun orbY(p: Platform, time: Float) = GROUND + 70f + 6f * MathUtils.sin(time * 3f + p.baseX)

    /** A round soft-edged dot: particles, trail and shadow. */
    fun dot(batch: SpriteBatch, x: Float, y: Float, w: Float, h: Float, c: Color, alpha: Float) {
        batch.setColor(c.r, c.g, c.b, alpha)
        batch.draw(get("dot"), x - w / 2, y - h / 2, w, h)
        batch.color = Color.WHITE
    }

    /** Lights blend additively; wrap calls between lightsOn and lightsOff. */
    fun lightsOn(batch: SpriteBatch) = batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE)

    fun lightsOff(batch: SpriteBatch) {
        batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
        // The batch only applies this at its next draw; shapes drawn before that need it now
        Gdx.gl.glBlendFunc(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
    }

    fun glow(batch: SpriteBatch, x: Float, y: Float, radius: Float, c: Color, alpha: Float) {
        batch.setColor(c.r, c.g, c.b, alpha)
        batch.draw(get("glow"), x - radius, y - radius, radius * 2, radius * 2)
        batch.color = Color.WHITE
    }

    fun jelly(batch: SpriteBatch, x: Float, y: Float, squash: Float, body: Color) {
        val w = 50f + 28f * squash
        val h = 50f - 23f * squash
        batch.color = body
        batch.draw(get("jelly"), x - w / 2, y - 2f, w, h)
        batch.color = Color.WHITE
        batch.draw(get("shine"), x - w / 2, y - 2f, w, h)
    }

    fun hat(batch: SpriteBatch, x: Float, y: Float, squash: Float, hat: Hat) {
        val top = y + 46f - 22f * squash
        val eyeY = y + (46f - 22f * squash) * 0.55f
        when (hat) {
            Hat.NONE -> {}
            Hat.CAP -> batch.draw(get("hat_cap"), x - 21f, top - 15f, 46f, 34.5f)
            Hat.GLASSES -> batch.draw(get("hat_glasses"), x - 23f, eyeY - 18f, 48f, 36f)
            Hat.BOW -> batch.draw(get("hat_bow"), x - 9f, top - 17f, 36f, 27f)
            Hat.CROWN -> batch.draw(get("hat_crown"), x - 21f, top - 9f, 42f, 31.5f)
        }
    }

    /** A rounded button or panel with a soft shadow. */
    fun button(batch: SpriteBatch, cx: Float, cy: Float, w: Float, h: Float, c: Color, alpha: Float = 1f) {
        batch.setColor(0f, 0f, 0f, 0.3f * alpha)
        patch.draw(batch, cx - w / 2, cy - h / 2 - 6f, w, h)
        batch.setColor(c.r, c.g, c.b, alpha)
        patch.draw(batch, cx - w / 2, cy - h / 2, w, h)
        batch.color = Color.WHITE
    }

    override fun dispose() {
        textures.values.forEach { it.dispose() }
    }
}
