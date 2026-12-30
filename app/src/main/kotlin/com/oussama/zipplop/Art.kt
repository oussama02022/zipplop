package com.oussama.zipplop

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.glutils.ShapeRenderer
import com.badlogic.gdx.math.MathUtils

/** Small vector details drawn over the pictures: faces, cracks, icons and weather. */
class Art(private val s: ShapeRenderer) {
    private val tmp = Color()
    private val barColor = Color()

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

    /** Cracks on crumbling platforms and the pulsing centre mark. */
    fun details(p: Platform, time: Float) {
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
        if (p.kind != Kind.SPRING) {
            color(Color.GOLD, 0.55f + 0.35f * MathUtils.sin(time * 4f))
            roundRect(x - 12f, GROUND - 4f - sink, 24f, 5f, 2.5f)
        }
    }

    /** One weather per world: fireflies, embers, rain, snow. No allocations per frame. */
    fun weather(w: Float, h: Float, time: Float, kind: Int, scroll: Float) {
        for (i in 0 until 45) {
            val seed = i * 97.31f
            val speed = 0.6f + (i % 5) * 0.15f
            var x = ((seed * 3.7f - scroll * 0.25f) % w + w) % w
            var y = (seed * 7.3f) % h
            when (kind) {
                0 -> {
                    x += MathUtils.sin(time * speed + i) * 18f
                    y += MathUtils.cos(time * speed * 0.8f + i) * 14f
                    color(Color.YELLOW, 0.25f + 0.25f * MathUtils.sin(time * 3f + i))
                    s.circle(x, y, 2.5f, 8)
                }
                1 -> {
                    y = (y + time * 60f * speed) % h
                    color(Color.ORANGE, 0.5f * (1f - y / h))
                    s.circle(x + MathUtils.sin(time * 2f + i) * 8f, y, 3f, 8)
                }
                2 -> {
                    // Falling leaves
                    y = h - (seed * 7.3f + time * 45f * speed) % h
                    x += MathUtils.sin(time * 1.4f * speed + i) * 26f
                    val a = time * 2f * speed + i
                    if (i % 3 == 0) {
                        color(Color.OLIVE, 0.8f)
                        s.rectLine(x, y, x + MathUtils.cos(a) * 8f, y + MathUtils.sin(a) * 8f, 3.5f)
                    }
                }
                else -> {
                    y = h - (seed * 7.3f + time * 55f * speed) % h
                    color(Color.WHITE, 0.6f)
                    s.circle(x + MathUtils.sin(time + i) * 12f, y, 1.5f + i % 3, 8)
                }
            }
        }
    }

    fun progress(x: Float, y: Float, w: Float, fraction: Float) {
        color(Color.BLACK, 0.4f)
        roundRect(x - w / 2, y, w, 10f, 5f)
        color(Color.GOLD)
        roundRect(x - w / 2, y, maxOf(10f, w * fraction), 10f, 5f)
    }

    fun pauseIcon(x: Float, y: Float) {
        color(Color.WHITE)
        s.rect(x - 11f, y - 13f, 8f, 26f)
        s.rect(x + 3f, y - 13f, 8f, 26f)
    }

    fun fade(w: Float, h: Float, alpha: Float) {
        color(Color.BLACK, alpha)
        s.rect(0f, 0f, w, h)
    }

    fun face(x: Float, y: Float, squash: Float, time: Float, lookUp: Float, dizzy: Boolean) {
        val h = 46f - 22f * squash
        // Eyes blink now and then
        val eyeY = y + h * 0.55f
        val blink = time % 3f > 2.87f
        for (dx in floatArrayOf(-8f, 10f)) {
            if (dizzy) {
                color(Color.BLACK)
                s.rectLine(x + dx - 4f, eyeY - 4f, x + dx + 4f, eyeY + 4f, 2.5f)
                s.rectLine(x + dx - 4f, eyeY + 4f, x + dx + 4f, eyeY - 4f, 2.5f)
            } else if (blink) {
                color(Color.BLACK)
                s.rect(x + dx - 5f, eyeY - 1f, 10f, 2.5f)
            } else {
                color(Color.WHITE)
                s.circle(x + dx, eyeY, 6.5f)
                color(Color.BLACK)
                s.circle(x + dx + 2f, eyeY + lookUp * 2.5f, 3.5f)
            }
        }
        // Smile, or a surprised mouth while in the air
        color(Color.BLACK, 0.8f)
        if (lookUp != 0f) s.circle(x + 1f, y + h * 0.27f, 4f, 12) else s.rectLine(x - 4f, y + h * 0.28f, x + 6f, y + h * 0.28f, 2.5f)
    }

    fun powerBar(x: Float, y: Float, charge: Float) {
        color(Color.BLACK, 0.5f)
        roundRect(x - 34f, y - 2f, 68f, 14f, 7f)
        color(barColor.set(Color.GREEN).lerp(Color.RED, charge / 1.2f))
        roundRect(x - 31f, y + 1f, maxOf(8f, 62f * charge / 1.2f), 8f, 4f)
    }

    fun speaker(x: Float, y: Float, muted: Boolean) {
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
