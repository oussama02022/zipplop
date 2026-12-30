package com.oussama.zipplop

import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.graphics.glutils.ShapeRenderer
import com.badlogic.gdx.math.MathUtils

private const val SIZE = 320
private const val TRAIL = 16

// GLOW, STAR and COIN are sprites; CHIP and RING are shapes
private enum class Look { GLOW, STAR, COIN, CHIP, RING }

private class P {
    var look = Look.GLOW
    var x = 0f
    var y = 0f
    var vx = 0f
    var vy = 0f
    var gravity = 0f
    var life = 0f
    var max = 1f
    var size = 0f
    var grow = 0f
    var angle = 0f
    var spin = 0f
    val color = Color()
}

/** All short-lived effects. Everything is allocated once; when the pool is full the oldest is reused. */
class Fx {
    private val pool = Array(SIZE) { P() }
    private var next = 0
    private var owed = 0f
    private val tx = FloatArray(TRAIL)
    private val ty = FloatArray(TRAIL)
    private val tl = FloatArray(TRAIL)
    private var head = 0
    private val wood = Color.valueOf("a96d39")
    private val stone = Color.valueOf("8f8478")
    private val dirt = Color.valueOf("d9cbb0")

    fun clear() {
        pool.forEach { it.life = 0f }
        tl.fill(0f)
        owed = 0f
    }

    private fun add(
        look: Look, x: Float, y: Float, vx: Float, vy: Float, c: Color, life: Float, size: Float,
        gravity: Float = 0f, grow: Float = 0f,
    ) {
        val p = pool[next]
        next = (next + 1) % SIZE
        p.look = look
        p.x = x
        p.y = y
        p.vx = vx
        p.vy = vy
        p.color.set(c)
        p.life = life
        p.max = life
        p.size = size
        p.gravity = gravity
        p.grow = grow
        p.angle = MathUtils.random(360f)
        p.spin = MathUtils.random(-420f, 420f)
    }

    private fun rnd(a: Float) = MathUtils.random(-a, a)

    fun burst(x: Float, y: Float, c: Color, count: Int, speed: Float = 190f) = repeat(count) {
        val a = MathUtils.random(360f)
        val v = MathUtils.random(speed * 0.35f, speed)
        add(Look.STAR, x, y, MathUtils.cosDeg(a) * v, MathUtils.sinDeg(a) * v + 80f, c,
            MathUtils.random(0.35f, 0.7f), MathUtils.random(9f, 17f), -520f)
    }

    fun ring(x: Float, y: Float, c: Color, radius: Float, life: Float = 0.35f) =
        add(Look.RING, x, y, 0f, 0f, c, life, 8f, grow = radius)

    private fun dust(x: Float, y: Float, count: Int, speed: Float) = repeat(count) {
        val side = if (it % 2 == 0) 1f else -1f
        add(Look.GLOW, x + side * MathUtils.random(8f, 22f), y + 3f, side * MathUtils.random(30f, speed),
            MathUtils.random(8f, 45f), dirt, MathUtils.random(0.25f, 0.5f), MathUtils.random(6f, 11f), -60f, 14f)
    }

    fun takeOff(x: Float, y: Float, c: Color, power: Float) {
        dust(x, y, 4 + (6 * power).toInt(), 90f + 80f * power)
        ring(x, y + 2f, c, 26f + 30f * power, 0.28f)
    }

    fun land(x: Float, y: Float) {
        dust(x, y, 10, 160f)
        ring(x, y + 1f, dirt, 52f)
        repeat(3) { add(Look.CHIP, x + rnd(24f), y - 4f, rnd(70f), MathUtils.random(40f, 110f), stone, 0.5f, 4f, -700f) }
    }

    fun perfect(x: Float, y: Float, combo: Int) {
        ring(x, y + 2f, Color.GOLD, 80f, 0.5f)
        ring(x, y + 2f, Color.WHITE, 48f, 0.3f)
        repeat(14 + 3 * minOf(combo, 5)) {
            add(Look.STAR, x + rnd(26f), y + MathUtils.random(4f, 24f), rnd(130f), MathUtils.random(120f, 330f),
                Color.GOLD, MathUtils.random(0.6f, 1f), MathUtils.random(10f, 20f), -430f)
        }
    }

    fun coin(x: Float, y: Float) {
        add(Look.COIN, x, y, 0f, 190f, Color.GOLD, 0.45f, 1f, -240f)
        ring(x, y, Color.GOLD, 32f, 0.3f)
        burst(x, y, Color.GOLD, 7, 140f)
    }

    fun collect(x: Float, y: Float, c: Color) {
        ring(x, y, c, 55f, 0.4f)
        burst(x, y, c, 14)
    }

    private fun chips(x: Float, y: Float, c: Color, count: Int, height: Float, size: Float) = repeat(count) {
        add(Look.CHIP, x + rnd(10f), y + MathUtils.random(height), rnd(230f), MathUtils.random(30f, 360f), c,
            MathUtils.random(0.6f, 1.1f), MathUtils.random(size * 0.5f, size), -850f)
    }

    fun burnWall(x: Float, y: Float) {
        chips(x, GROUND, wood, 22, BARRIER_HEIGHT * 0.7f, 11f)
        burst(x, y, Color.ORANGE, 18, 260f)
        ring(x, y, Color.ORANGE, 90f, 0.4f)
        repeat(7) {
            add(Look.GLOW, x + rnd(12f), y + rnd(50f), rnd(30f), MathUtils.random(30f, 90f), Color.DARK_GRAY,
                0.8f, 9f, grow = 20f)
        }
    }

    fun hitWall(x: Float, y: Float) = chips(x, y, wood, 7, 30f, 7f)

    fun collapse(x: Float, width: Float) {
        repeat(5) { chips(x + rnd(width / 2), GROUND - 20f, if (it % 2 == 0) stone else wood, 4, 14f, 12f) }
        dust(x, GROUND - 10f, 10, 120f)
    }

    // Warning pebbles while a platform is about to give way
    fun crumbling(x: Float, width: Float) {
        if (MathUtils.random() < 0.2f) add(Look.CHIP, x + rnd(width / 2), GROUND - 8f, rnd(20f), 0f, stone, 0.6f, 5f, -600f)
    }

    fun splash(x: Float, c: Color) {
        repeat(18) {
            add(Look.GLOW, x + rnd(24f), 8f, rnd(150f), MathUtils.random(250f, 560f), c,
                MathUtils.random(0.6f, 1f), MathUtils.random(4f, 9f), -800f)
        }
    }

    // How hard the jelly is charging, 0..1: energy is drawn in from around it
    fun charging(x: Float, y: Float, charge: Float, c: Color, dt: Float) {
        owed += dt * (6f + 30f * charge)
        while (owed >= 1f) {
            owed -= 1f
            val a = MathUtils.random(360f)
            val r = MathUtils.random(38f, 60f)
            val dx = MathUtils.cosDeg(a) * r
            val dy = MathUtils.sinDeg(a) * r * 0.7f
            add(Look.GLOW, x + dx, y + 22f + dy, -dx / 0.3f, -dy / 0.3f, c, 0.3f, 2.5f + 3f * charge)
        }
    }

    // Each power moves in its own way
    fun aura(power: Power, x: Float, y: Float, dt: Float) {
        owed += dt * 11f
        while (owed >= 1f) {
            owed -= 1f
            val c = power.color
            val px = x + rnd(24f)
            val py = y + MathUtils.random(4f, 44f)
            when (power) {
                Power.FIRE -> add(Look.GLOW, px, py, rnd(18f), MathUtils.random(50f, 100f), c, 0.55f, 6f, 60f, -7f)
                Power.RUBBER -> add(Look.GLOW, px, py, rnd(90f), MathUtils.random(60f, 140f), c, 0.6f, 4f, -700f)
                Power.ICE -> add(Look.STAR, px, py + 16f, rnd(14f), -MathUtils.random(12f, 32f), c, 0.9f, 11f)
                Power.SHIELD -> add(Look.STAR, x + MathUtils.cosDeg(owed * 360f + py * 8f) * 40f,
                    y + 24f + MathUtils.sinDeg(owed * 360f + py * 8f) * 34f, 0f, 0f, c, 0.4f, 10f)
                Power.MAGNET -> {
                    val dx = if (MathUtils.randomBoolean()) 55f else -55f
                    add(Look.STAR, x + dx, py, -dx / 0.4f, (y + 24f - py) / 0.4f, c, 0.4f, 9f)
                }
            }
        }
    }

    fun trail(x: Float, y: Float) {
        tx[head] = x
        ty[head] = y
        tl[head] = 0.25f
        head = (head + 1) % TRAIL
    }

    fun update(dt: Float) {
        for (p in pool) {
            if (p.life <= 0f) continue
            p.life -= dt
            p.vy += p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.size += if (p.look == Look.RING) 0f else p.grow * dt
            p.angle += p.spin * dt
        }
        for (i in 0 until TRAIL) if (tl[i] > 0f) tl[i] -= dt
    }

    fun drawTrail(batch: SpriteBatch, art: Scenery, c: Color) {
        for (i in 0 until TRAIL) if (tl[i] > 0f) art.light(batch, tx[i], ty[i], 90f * tl[i], c, minOf(0.7f, tl[i] * 2.4f))
    }

    fun drawShapes(s: ShapeRenderer) {
        for (p in pool) {
            if (p.life <= 0f) continue
            val c = p.color
            val t = p.life / p.max
            if (p.look == Look.CHIP) {
                s.setColor(c.r, c.g, c.b, minOf(1f, t * 3f))
                val w = p.size
                val h = p.size * 0.45f
                s.rect(p.x - w / 2, p.y - h / 2, w / 2, h / 2, w, h, 1f, 1f, p.angle)
            } else if (p.look == Look.RING) {
                // A flat ellipse that opens fast and thins out
                val r = p.size + p.grow * (1f - t * t)
                s.setColor(c.r, c.g, c.b, t * 0.85f)
                for (i in 0 until 24) {
                    s.rectLine(
                        p.x + MathUtils.cosDeg(i * 15f) * r, p.y + MathUtils.sinDeg(i * 15f) * r * 0.32f,
                        p.x + MathUtils.cosDeg(i * 15f + 15f) * r, p.y + MathUtils.sinDeg(i * 15f + 15f) * r * 0.32f,
                        1f + 3f * t,
                    )
                }
            }
        }
    }

    fun drawSprites(batch: SpriteBatch, art: Scenery) {
        for (p in pool) {
            if (p.life <= 0f) continue
            val alpha = minOf(1f, p.life / p.max * 2f)
            when (p.look) {
                Look.GLOW -> art.light(batch, p.x, p.y, p.size * 1.7f, p.color, alpha * 0.8f)
                Look.STAR -> art.star(batch, p.x, p.y, p.size * (0.5f + 0.5f * alpha), p.color, alpha)
                Look.COIN -> art.coin(batch, p.x, p.y, p.life * 8f, alpha)
                else -> {}
            }
        }
    }
}
