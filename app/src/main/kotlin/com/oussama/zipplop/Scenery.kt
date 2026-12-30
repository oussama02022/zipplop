package com.oussama.zipplop

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.graphics.g2d.TextureAtlas
import com.badlogic.gdx.graphics.g2d.TextureRegion
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.Disposable

private const val PILLAR_TILE = 256f
private const val PILLAR_BOTTOM = -270f // below the screen on the tallest phones
private const val CAP_HEIGHT = 64f
private const val CAP_SURFACE = 17f // walking surface, measured from the top of the cap

/** Platforms and pickups (see tools/sprites.py). Scenery around them is in Environment. */
class Scenery : Disposable {
    val atlas = TextureAtlas(Gdx.files.internal("sprites.atlas"))

    private fun region(name: String): TextureRegion =
        atlas.findRegion(name) ?: error("Missing sprite: $name")

    private val coin = region("coin")
    private val glow = region("glow")
    private val sparkle = region("sparkle")
    private val orbs = Power.values().associateWith { region("orb_${it.name.lowercase()}") }

    private class World(val narrow: TextureRegion, val wide: TextureRegion, val caps: List<TextureRegion>)

    private val worlds = THEMES.associate { t ->
        t.name to World(
            region("pillar_${t.name}_narrow"),
            region("pillar_${t.name}_wide"),
            listOf(region("cap_${t.name}_0"), region("cap_${t.name}_1")),
        )
    }

    fun platform(batch: SpriteBatch, p: Platform, theme: Theme, x: Float, sink: Float, time: Float, alpha: Float = 1f) {
        val world = worlds.getValue(theme.name)
        val seed = kotlin.math.abs(p.baseX.toInt())
        if (p.kind == Kind.CRUMBLE) batch.setColor(1f, 0.74f, 0.45f, alpha)
        else if (p.range > 0f) batch.setColor(0.62f, 0.85f, 1f, alpha)
        else batch.setColor(1f, 1f, 1f, alpha)
        pillar(batch, if (p.w < 100f) world.narrow else world.wide, x, GROUND - 10f - sink, p.w + 6f, seed % 7 / 7f)
        batch.setColor(1f, 1f, 1f, alpha)
        val cw = p.w + 20f
        batch.draw(world.caps[seed % 2], x - cw / 2, GROUND + CAP_SURFACE - CAP_HEIGHT - sink, cw, CAP_HEIGHT)
        if (p.kind != Kind.SPRING) {
            // The mark for a perfect landing
            val pulse = 0.5f + 0.5f * MathUtils.sin(time * 4f)
            batch.setColor(1f, 0.8f, 0.15f, 0.95f * alpha)
            batch.draw(glow, x - 22f, GROUND - 9f - sink, 44f, 16f)
            batch.setColor(1f, 0.96f, 0.7f, (0.65f + 0.35f * pulse) * alpha)
            batch.draw(sparkle, x - 8f, GROUND - 8f - sink, 16f, 14f)
            batch.color = Color.WHITE
        }
    }

    // Repeats a tileable piece of the atlas downwards, starting partway so neighbours differ
    private fun pillar(batch: SpriteBatch, r: TextureRegion, x: Float, top: Float, width: Float, offset: Float) {
        var from = offset
        var y = top
        while (y > PILLAR_BOTTOM) {
            val height = (1f - from) * PILLAR_TILE
            val vTop = r.v + (r.v2 - r.v) * from
            batch.draw(r.texture, x - width / 2, y - height, width, height, r.u, r.v2, r.u2, vTop)
            y -= height
            from = 0f
        }
    }

    private fun center(batch: SpriteBatch, r: TextureRegion, x: Float, y: Float, w: Float, h: Float) {
        batch.draw(r, x - w / 2, y - h / 2, w, h)
    }

    fun coin(batch: SpriteBatch, x: Float, y: Float, time: Float, alpha: Float = 1f) {
        val w = 8f + 18f * kotlin.math.abs(MathUtils.cos(time * 3f + x))
        batch.setColor(1f, 1f, 1f, alpha)
        center(batch, coin, x, y, w, 27f)
        batch.color = Color.WHITE
    }

    fun orb(batch: SpriteBatch, power: Power, x: Float, y: Float, time: Float) {
        val size = 34f + 1.5f * MathUtils.sin(time * 6f)
        center(batch, orbs.getValue(power), x, y, size, size)
    }

    /** A soft round light of the given colour. */
    fun light(batch: SpriteBatch, x: Float, y: Float, radius: Float, c: Color, alpha: Float) {
        batch.setColor(c.r, c.g, c.b, alpha)
        center(batch, glow, x, y, radius * 2f, radius * 2f)
        batch.color = Color.WHITE
    }

    fun star(batch: SpriteBatch, x: Float, y: Float, size: Float, c: Color, alpha: Float) {
        batch.setColor(c.r, c.g, c.b, alpha)
        center(batch, sparkle, x, y, size, size)
        batch.color = Color.WHITE
    }

    override fun dispose() = atlas.dispose()
}
