package com.oussama.zipplop

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.glutils.ShapeRenderer
import com.badlogic.gdx.math.MathUtils

/** Simple shapes: HUD and the parts that are not painted yet. */
class Art(private val s: ShapeRenderer) {
    private val tmp = Color()

    private fun color(c: Color, alpha: Float = 1f, light: Float = 0f) {
        tmp.set(c).lerp(Color.WHITE, light)
        tmp.a = alpha
        s.color = tmp
    }

    private fun roundRect(x: Float, y: Float, w: Float, h: Float, r: Float) {
        s.rect(x + r, y, w - 2 * r, h)
        s.rect(x, y + r, r, h - 2 * r)
        s.rect(x + w - r, y + r, r, h - 2 * r)
        s.arc(x + r, y + r, r, 180f, 90f, 10)
        s.arc(x + w - r, y + r, r, 270f, 90f, 10)
        s.arc(x + w - r, y + h - r, r, 0f, 90f, 10)
        s.arc(x + r, y + h - r, r, 90f, 90f, 10)
    }

    fun shake(p: Platform, time: Float) = if (p.crumble > 0f) MathUtils.sin(time * 60f) * 2.5f else 0f

    // Everything on a platform sinks with it
    fun sink(p: Platform) = p.drop + 7f * MathUtils.sin(p.dip * MathUtils.PI)

    fun platform(p: Platform, time: Float) {
        if (p.drop > 900f) return
        val x = p.x + shake(p, time)
        val sink = sink(p)
        if (p.kind == Kind.CRUMBLE) {
            color(Color.BLACK, 0.75f)
            for (i in 1..3) {
                val cx = x - p.w / 2 + p.w * i / 4f
                s.rectLine(cx, GROUND - 6f - sink, cx + 8f, GROUND - 24f - sink, 2.5f)
                s.rectLine(cx + 8f, GROUND - 24f - sink, cx + 1f, GROUND - 42f - sink, 2.5f)
            }
        }
        if (p.kind == Kind.SPRING) {
            color(Color.LIGHT_GRAY)
            for (i in 0..2) s.rectLine(x - 14f, GROUND - sink + i * 4f, x + 14f, GROUND - sink + i * 4f + 3f, 2.5f)
            color(Color.RED)
            roundRect(x - 22f, GROUND + 11f - sink, 44f, 8f, 4f)
        }
        p.barrierX?.let { wall(it) }
    }

    fun progress(x: Float, y: Float, w: Float, fraction: Float) {
        color(Color.BLACK, 0.4f)
        roundRect(x - w / 2, y, w, 10f, 5f)
        color(Color.GOLD)
        roundRect(x - w / 2, y, maxOf(10f, w * fraction), 10f, 5f)
    }

    fun pauseIcon(x: Float, y: Float) {
        panel(x - 28f, y - 28f, 56f, 56f, 0.35f)
        color(Color.WHITE)
        s.rect(x - 11f, y - 13f, 8f, 26f)
        s.rect(x + 3f, y - 13f, 8f, 26f)
    }

    fun button(x: Float, y: Float, w: Float, h: Float, c: Color) {
        color(Color.BLACK, 0.35f)
        roundRect(x - w / 2, y - h / 2 - 5f, w, h, 18f)
        color(c)
        roundRect(x - w / 2, y - h / 2, w, h, 18f)
    }

    fun fade(w: Float, h: Float, alpha: Float) {
        color(Color.BLACK, alpha)
        s.rect(0f, 0f, w, h)
    }

    private fun wall(x: Float) {
        color(Color.valueOf("7a4a24"))
        s.rect(x - 9f, GROUND - 16f, 18f, BARRIER_HEIGHT + 16f)
        color(Color.valueOf("a96d39"))
        var y = GROUND
        while (y < GROUND + BARRIER_HEIGHT - 20f) {
            s.rect(x - 7f, y, 14f, 26f)
            y += 30f
        }
        color(Color.valueOf("3d3d46"))
        s.rect(x - 12f, GROUND + 60f, 24f, 9f)
        s.rect(x - 12f, GROUND + BARRIER_HEIGHT - 50f, 24f, 9f)
    }

    fun powerBar(x: Float, y: Float, charge: Float) {
        color(Color.BLACK, 0.5f)
        roundRect(x - 34f, y - 2f, 68f, 14f, 7f)
        color(Color.GREEN.cpy().lerp(Color.RED, charge / 1.2f))
        roundRect(x - 31f, y + 1f, maxOf(8f, 62f * charge / 1.2f), 8f, 4f)
    }

    fun panel(x: Float, y: Float, w: Float, h: Float, alpha: Float) {
        color(Color.BLACK, alpha)
        roundRect(x, y, w, h, 24f)
    }

    fun speaker(x: Float, y: Float, muted: Boolean) {
        panel(x - 28f, y - 28f, 56f, 56f, 0.35f)
        color(Color.WHITE)
        s.rect(x - 15f, y - 7f, 9f, 14f)
        s.triangle(x - 8f, y, x + 4f, y + 15f, x + 4f, y - 15f)
        if (muted) {
            color(Color.RED)
            s.rectLine(x - 17f, y - 17f, x + 17f, y + 17f, 4f)
        } else {
            s.rectLine(x + 10f, y - 8f, x + 10f, y + 8f, 3f)
            s.rectLine(x + 16f, y - 13f, x + 16f, y + 13f, 3f)
        }
    }
}
