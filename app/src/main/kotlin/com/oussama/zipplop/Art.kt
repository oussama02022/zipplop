package com.oussama.zipplop

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.glutils.ShapeRenderer
import com.badlogic.gdx.math.MathUtils

/** All drawing is done with shapes, so there are no image files to manage. */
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

    fun sky(w: Float, h: Float, horizon: Float, scroll: Float, time: Float, theme: Theme) {
        s.rect(0f, 0f, w, h, theme.bottom, theme.bottom, theme.top, theme.top)
        // Twinkling stars, drifting slowly
        for (i in 0 until 60) {
            val x = ((i * 137.5f - scroll * 0.05f) % w + w) % w
            val y = horizon + 120f + (i * 89f) % maxOf(1f, h - horizon - 120f)
            color(Color.WHITE, 0.35f + 0.35f * MathUtils.sin(time * 2f + i))
            s.circle(x, y, 1f + i % 3 * 0.6f)
        }
        // Moon with a halo
        val mx = w * 0.78f
        val my = h - 120f
        color(Color.WHITE, 0.07f)
        s.circle(mx, my, 62f)
        s.circle(mx, my, 48f)
        color(Color.valueOf("fff3c4"))
        s.circle(mx, my, 34f)
        color(Color.valueOf("e8d9a0"))
        s.circle(mx - 10f, my + 8f, 7f)
        s.circle(mx + 12f, my - 10f, 5f)
        // Two layers of hills with parallax
        hills(w, horizon + 60f, scroll * 0.15f, 190f, 0.55f, theme.hill)
        hills(w, horizon - 20f, scroll * 0.35f, 130f, 0.9f, theme.hill)
    }

    private fun hills(w: Float, base: Float, scroll: Float, size: Float, alpha: Float, c: Color) {
        color(c, alpha)
        val step = size * 1.3f
        var x = -(scroll % step) - step
        while (x < w + step) {
            s.triangle(x - size, base, x + size, base, x, base + size * 0.8f)
            x += step
        }
        s.rect(0f, 0f, w, base)
    }

    fun platform(p: Platform, time: Float, theme: Theme) {
        if (p.drop > 900f) return
        val shaking = if (p.crumble > 0f) MathUtils.sin(time * 60f) * 2.5f else 0f
        val left = p.x - p.w / 2 + shaking
        // Everything on this platform sinks with it
        val sink = p.drop + 7f * MathUtils.sin(p.dip * MathUtils.PI)
        val body = when {
            p.kind == Kind.CRUMBLE -> Color.TAN
            p.range > 0f -> Color.ROYAL
            else -> theme.stone
        }
        color(Color.BLACK, 0.25f)
        s.rect(left + 8f, -400f, p.w, GROUND + 390f)
        color(body)
        s.rect(left, -400f, p.w, GROUND + 390f)
        color(Color.BLACK, 0.18f)
        s.rect(left + p.w * 0.7f, -400f, p.w * 0.3f, GROUND + 388f)
        // Windows
        var y = GROUND - 55f
        var row = 0
        while (y > -200f) {
            var x = left + 12f
            var col = 0
            while (x + 10f < left + p.w - 8f) {
                val lit = (row * 7 + col * 3 + (p.baseX / 50f).toInt()) % 5 == 0
                color(if (lit) Color.GOLD else Color.BLACK, if (lit) 0.8f else 0.25f)
                s.rect(x, y, 10f, 16f)
                x += 22f
                col++
            }
            y -= 40f
            row++
        }
        // Top ledge and centre target
        color(body, light = 0.3f)
        roundRect(left - 5f, GROUND - 16f - sink, p.w + 10f, 16f, 6f)
        if (p.kind == Kind.CRUMBLE) {
            color(Color.BLACK, 0.6f)
            for (i in 1..3) {
                val cx = left + p.w * i / 4f
                s.rectLine(cx, GROUND - sink, cx + 7f, GROUND - 9f - sink, 2f)
                s.rectLine(cx + 7f, GROUND - 9f - sink, cx + 2f, GROUND - 18f - sink, 2f)
            }
        }
        if (p.kind == Kind.SPRING) {
            color(Color.LIGHT_GRAY)
            for (i in 0..2) s.rectLine(p.x - 14f, GROUND - sink + i * 4f, p.x + 14f, GROUND - sink + i * 4f + 3f, 2.5f)
            color(Color.RED)
            roundRect(p.x - 22f, GROUND + 11f - sink, 44f, 8f, 4f)
        } else {
            color(Color.GOLD, 0.6f + 0.4f * MathUtils.sin(time * 4f))
            roundRect(p.x - 13f, GROUND - 6f - sink, 26f, 6f, 3f)
        }

        p.orb?.let {
            val oy = GROUND + 70f + 6f * MathUtils.sin(time * 3f + p.baseX)
            color(it.color, 0.2f)
            s.circle(p.x, oy, 26f + 3f * MathUtils.sin(time * 6f))
            color(it.color)
            s.circle(p.x, oy, 14f)
            color(Color.WHITE, 0.8f)
            s.circle(p.x - 4f, oy + 5f, 4f)
        }
        p.barrierX?.let { wall(it) }
    }

    fun coin(x: Float, y: Float, time: Float) {
        val w = 8f + 16f * kotlin.math.abs(MathUtils.cos(time * 3f + x))
        color(Color.valueOf("b9770e"))
        s.ellipse(x - w / 2 - 2f, y - 14f, w + 4f, 28f, 20)
        color(Color.GOLD)
        s.ellipse(x - w / 2, y - 12f, w, 24f, 20)
        color(Color.WHITE, 0.7f)
        s.ellipse(x - w * 0.2f, y - 6f, w * 0.18f, 12f, 8)
    }

    /** Soft light; call while additive blending is on. */
    fun glow(x: Float, y: Float, radius: Float, c: Color) {
        for (i in 1..4) {
            color(c, 0.06f)
            s.circle(x, y, radius * i / 4f, 24)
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
                    y = h - (seed * 7.3f + time * 650f * speed) % h
                    color(Color.SKY, 0.35f)
                    s.rectLine(x, y, x - 4f, y - 18f, 1.5f)
                }
                else -> {
                    y = h - (seed * 7.3f + time * 55f * speed) % h
                    color(Color.WHITE, 0.6f)
                    s.circle(x + MathUtils.sin(time + i) * 12f, y, 1.5f + i % 3, 8)
                }
            }
        }
    }

    fun hat(x: Float, top: Float, eyeY: Float, hat: Hat) {
        when (hat) {
            Hat.NONE -> {}
            Hat.CAP -> {
                color(Color.RED)
                s.arc(x, top - 6f, 17f, 0f, 180f, 20)
                s.rect(x, top - 7f, 27f, 5f)
            }
            Hat.GLASSES -> {
                color(Color.BLACK, 0.85f)
                roundRect(x - 19f, eyeY - 7f, 18f, 14f, 5f)
                roundRect(x + 2f, eyeY - 7f, 18f, 14f, 5f)
                s.rect(x - 3f, eyeY, 8f, 3f)
            }
            Hat.BOW -> {
                color(Color.valueOf("e0245e"))
                s.triangle(x + 8f, top - 2f, x - 6f, top + 9f, x - 6f, top - 11f)
                s.triangle(x + 8f, top - 2f, x + 22f, top + 9f, x + 22f, top - 11f)
                s.circle(x + 8f, top - 2f, 4f)
            }
            Hat.CROWN -> {
                color(Color.GOLD)
                s.rect(x - 16f, top - 4f, 32f, 9f)
                for (dx in floatArrayOf(-16f, -5f, 6f)) s.triangle(x + dx, top + 5f, x + dx + 10f, top + 5f, x + dx + 5f, top + 18f)
                color(Color.RED)
                s.circle(x, top, 3f)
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

    fun jelly(x: Float, y: Float, squash: Float, body: Color, time: Float, lookUp: Float, dizzy: Boolean, hat: Hat) {
        val w = 46f + 26f * squash
        val h = 46f - 22f * squash
        // Outline, body, shine
        color(body.cpy().mul(0.45f, 0.45f, 0.45f, 1f))
        s.ellipse(x - w / 2 - 3f, y - 2f, w + 6f, h + 5f, 32)
        color(body)
        s.ellipse(x - w / 2, y, w, h, 32)
        color(body, light = 0.35f)
        s.ellipse(x - w * 0.32f, y + h * 0.55f, w * 0.34f, h * 0.3f, 16)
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
        hat(x, y + h, eyeY, hat)
    }

    fun shadow(x: Float, height: Float) {
        val k = 1f / (1f + height / 90f)
        color(Color.BLACK, 0.35f * k)
        s.ellipse(x - 24f * k, GROUND - 5f, 48f * k, 9f * k)
    }

    fun dot(x: Float, y: Float, r: Float, c: Color, alpha: Float) {
        color(c, alpha)
        s.circle(x, y, r)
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
