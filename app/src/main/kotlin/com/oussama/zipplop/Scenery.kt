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
    private val pebble = region("jelly")
    private val tuft = region("tuft")
    private val leaf = region("leaf")
    private val flake = region("flake")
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
        details(batch, p, THEMES.indexOf(theme), seed, x, GROUND - sink, time, alpha)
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

    private fun piece(batch: SpriteBatch, r: TextureRegion, x: Float, y: Float, w: Float, h: Float, angle: Float = 0f) {
        batch.draw(r, x - w / 2, y - h / 2, w / 2, h / 2, w, h, 1f, 1f, angle)
    }

    // Small things that make each stone its own. The seed keeps them in place from frame to frame,
    // and the middle of the top stays clear for the landing mark.
    private fun details(batch: SpriteBatch, p: Platform, world: Int, seed: Int, x: Float, top: Float, time: Float, alpha: Float) {
        val half = p.w / 2
        val side = if (seed % 2 == 0) 1f else -1f
        // A patch of lighter or darker stone
        if (seed % 3 == 0) batch.setColor(1f, 0.93f, 0.8f, 0.16f * alpha) else batch.setColor(0.1f, 0.07f, 0.12f, 0.2f * alpha)
        piece(batch, glow, x - side * half * 0.3f, top - 105f - seed % 50, p.w * 0.7f, 60f)
        // Cracks
        val cx = x + side * half * (0.15f + seed % 5 / 12f)
        val cy = top - 62f - seed % 37
        batch.setColor(0.08f, 0.05f, 0.05f, 0.75f * alpha)
        piece(batch, glow, cx, cy, 4f, 20f, 24f * side)
        piece(batch, glow, cx + 2f * side, cy - 13f, 3f, 15f, -30f * side)
        // Tiny stones resting on the edge
        batch.setColor(0.68f, 0.64f, 0.6f, alpha)
        piece(batch, pebble, x - side * (half - 9f), top + 2f, 9f, 6f)
        if (seed % 3 != 1) piece(batch, pebble, x - side * (half - 18f), top + 1f, 5f, 4f)
        // Light catching the top
        batch.setColor(1f, 0.97f, 0.85f, (0.2f + 0.08f * MathUtils.sin(time * 1.3f + seed)) * alpha)
        piece(batch, glow, x - half * 0.45f, top + 1f, half * 0.8f, 5f)

        if (world == 3) {
            // Snow that has settled on the ledges
            batch.setColor(0.95f, 0.98f, 1f, 0.95f * alpha)
            piece(batch, pebble, x + side * (half - 8f), top + 2f, 22f, 9f)
            piece(batch, pebble, cx, cy + 12f, 18f, 6f)
        } else {
            // Moss: green by day, blue-green at night, dry at sunset
            if (world == 1) batch.setColor(0.66f, 0.55f, 0.2f, alpha)
            else if (world == 2) batch.setColor(0.2f, 0.6f, 0.55f, alpha)
            else batch.setColor(0.36f, 0.68f, 0.2f, alpha)
            val mx = x - side * (half - 6f)
            val my = top - 45f - seed % 29
            piece(batch, pebble, mx, my, 17f, 9f)
            piece(batch, pebble, mx + side * 6f, my - 6f, 9f, 8f)
        }
        // A flower or dry blade swaying at one edge
        if (world != 3 && seed % 3 != 0) {
            val sway = 7f * MathUtils.sin(time * 1.8f + seed)
            val fx = x + side * (half - 7f)
            batch.setColor(0.4f, 0.7f, 0.25f, alpha)
            batch.draw(tuft, fx - 7f, top - 1f, 7f, 0f, 14f, 13f, 1f, 1f, sway)
            if (world == 0) batch.setColor(1f, if (seed % 2 == 0) 0.55f else 0.9f, 0.75f, alpha)
            else if (world == 1) batch.setColor(1f, 0.6f, 0.25f, alpha)
            else batch.setColor(0.55f, 0.85f, 1f, alpha)
            piece(batch, pebble, fx - sway * 0.22f, top + 13f, 7f, 6f)
        }
        // Landing shakes something loose: leaves, dust, sparks or snow
        if (p.dip > 0f) {
            val t = 1f - p.dip
            for (i in 0 until 6) {
                val dir = if (i % 2 == 0) 1f else -1f
                val px = x + dir * (half - 4f + (12f + i * 5f) * t)
                val py = top + 4f + (20f + i * 4f) * t - 34f * t * t
                when (world) {
                    0 -> { batch.setColor(0.55f, 0.8f, 0.25f, p.dip * alpha); piece(batch, leaf, px, py, 9f, 6f, t * 200f * dir) }
                    1 -> { batch.setColor(1f, 0.75f, 0.45f, p.dip * alpha); piece(batch, glow, px, py, 9f, 9f) }
                    2 -> { batch.setColor(0.7f, 1f, 0.6f, p.dip * alpha); piece(batch, sparkle, px, py, 9f, 9f) }
                    else -> { batch.setColor(1f, 1f, 1f, p.dip * alpha); piece(batch, flake, px, py, 8f, 8f, t * 120f) }
                }
            }
        }
        batch.setColor(1f, 1f, 1f, alpha)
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
