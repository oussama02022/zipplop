package com.oussama.zipplop

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

/** Draws textured grids from the mascot atlas. Kept tiny so the animation code has no engine types. */
interface Painter {
    /** xy and uv hold (cols + 1) * (rows + 1) points, row by row. uv is 0..1 in the picture, v downwards. */
    fun mesh(region: String, cols: Int, rows: Int, xy: FloatArray, uv: FloatArray, r: Float, g: Float, b: Float, a: Float)
}

enum class Pose { IDLE, CHARGING, JUMPING, FALLING, DOWN }

enum class Reaction(val seconds: Float) {
    NONE(0f), PERFECT(0.9f), COIN(0.45f), FIRE(1.2f), ICE(1.4f), RUBBER(0.9f), SHIELD(1f), MAGNET(1f),
    SAVED(1.1f), VICTORY(1.6f), DAMAGE(3f)
}

private const val WIDTH = 56f // body size in world units at rest
private const val HEIGHT = 52f
private const val GRID = 10
private const val TAU = (PI * 2).toFloat()

private enum class Eyes { OPEN, HAPPY, SHUT, OUCH, DIZZY }

private class Tone {
    var r = 1f
    var g = 1f
    var b = 1f
    fun set(nr: Float, ng: Float, nb: Float) {
        r = nr; g = ng; b = nb
    }

    fun hsv(h: Float, s: Float, v: Float) {
        val k = ((h % 1f) + 1f) % 1f * 6f
        val i = k.toInt() % 6
        val f = k - k.toInt()
        val p = v * (1 - s)
        val q = v * (1 - s * f)
        val t = v * (1 - s * (1 - f))
        when (i) {
            0 -> set(v, t, p)
            1 -> set(q, v, p)
            2 -> set(p, v, t)
            3 -> set(p, q, v)
            4 -> set(t, p, v)
            else -> set(v, p, q)
        }
    }
}

/** A damped spring: the source of all squash, wobble and secondary motion. */
private class Spring(private val stiffness: Float, private val damping: Float) {
    var value = 0f
    var speed = 0f
    fun step(target: Float, dt: Float, damp: Float = damping) {
        speed += ((target - value) * stiffness - speed * damp) * dt
        value += speed * dt
    }

    fun reset() {
        value = 0f; speed = 0f
    }
}

class Mascot(seed: Int = 7) {
    private val random = Random(seed)

    private var clock = random.nextFloat() * 10f
    private var pose = Pose.IDLE
    private var charge = 0f
    private var vx = 0f
    private var vy = 0f
    private var power: Power? = null
    private var reaction = Reaction.NONE
    private var age = 0f // time since the reaction started
    private var sinceLanding = 9f

    private val squash = Spring(300f, 12f) // positive = flattened
    private val lean = Spring(170f, 11f)
    private val tilt = Spring(160f, 14f)
    private val jiggle = Spring(420f, 7f)
    private val curl = Spring(130f, 6.5f)
    private val hatLift = Spring(260f, 11f)
    private val bubbleX = Spring(60f, 6f)
    private val bubbleY = Spring(60f, 6f)

    private var blinkIn = 1f + random.nextFloat() * 3f
    private var blinkAge = 9f
    private var lookIn = 1.5f
    private var lookX = 0.3f
    private var lookY = 0f
    private var gazeX = 0.3f
    private var gazeY = 0f
    private var lidTop = 0f
    private var lidBottom = 0f
    private var lidTilt = 0f
    private var frost = 0f
    private var aura = 0f

    // What the face shows right now
    private var eyes = Eyes.OPEN
    private var mouth = "mouth_smile"
    private var mouthSize = 1f
    private var pupilSize = 1f
    private var browAlpha = 0f
    private var browTilt = 0f
    private var browLift = 0f
    private var cheek = 0.55f
    private var blinkLid = 0f

    private val tint = Tone()
    private val shade = Tone()
    private val light = Tone()
    private val rim = Tone()
    private val line = Tone()
    private val iris = Tone()
    private val white = Tone()
    private val ink = Tone().apply { set(0.14f, 0.08f, 0.2f) }
    private var tinted = false

    // Where the body is this frame
    private var baseX = 0f
    private var baseY = 0f
    private var scale = 1f
    private var w = WIDTH
    private var h = HEIGHT
    private var turn = 0f

    private val xy = FloatArray((GRID + 1) * (GRID + 1) * 2)
    private val uv = FloatArray((GRID + 1) * (GRID + 1) * 2)
    private var px = 0f
    private var py = 0f

    fun reset() {
        reaction = Reaction.NONE
        age = 0f
        sinceLanding = 9f
        listOf(squash, lean, tilt, jiggle, curl, hatLift, bubbleX, bubbleY).forEach { it.reset() }
        frost = 0f
        aura = 0f
    }

    // ------------------------------------------------------------- events

    fun jump() {
        if (reaction == Reaction.VICTORY || reaction == Reaction.DAMAGE) reaction = Reaction.NONE
        squash.speed -= 9f // push off
        curl.speed += 5f
        jiggle.speed += 1.2f
        sinceLanding = 9f
    }

    fun land(perfect: Boolean) {
        squash.speed += if (perfect) 12f else 9f
        jiggle.speed += 3.2f
        curl.speed -= 9f
        hatLift.speed += 75f
        bubbleY.speed -= 60f
        sinceLanding = 0f
        if (perfect) react(Reaction.PERFECT)
    }

    fun react(next: Reaction) {
        // A big moment is not interrupted by a smaller one
        if (reaction == Reaction.VICTORY && age < reaction.seconds && next != Reaction.DAMAGE) return
        if (reaction != Reaction.NONE && next == Reaction.COIN && age < reaction.seconds) return
        reaction = next
        age = 0f
        when (next) {
            Reaction.DAMAGE -> {
                squash.speed += 8f
                jiggle.speed += 6f
                tilt.speed += 9f
                curl.speed += 12f
            }
            Reaction.COIN -> squash.speed -= 2.5f
            Reaction.RUBBER -> {
                jiggle.speed += 7f
                squash.speed += 7f
            }
            Reaction.NONE -> {}
            else -> {
                jiggle.speed += 3f
                curl.speed += 8f
            }
        }
    }

    // ------------------------------------------------------------- update

    fun update(
        dt: Float, pose: Pose, charge: Float, vx: Float, vy: Float, power: Power?,
        r: Float, g: Float, b: Float,
    ) {
        if (pose != this.pose && pose == Pose.FALLING) curl.speed += 8f
        this.pose = pose
        this.charge = charge
        this.vx = vx
        this.vy = vy
        this.power = power
        // Charging the next jump ends a celebration, so the wind-up is always visible
        if (pose == Pose.CHARGING && reaction != Reaction.FIRE && reaction != Reaction.ICE) reaction = Reaction.NONE
        colours(dt, r, g, b)

        clock += dt
        age += dt
        sinceLanding += dt
        if (reaction != Reaction.NONE && age >= reaction.seconds) reaction = Reaction.NONE

        idleLife(dt)
        expression(dt)

        // Springs run in small steps so a slow frame cannot make them explode
        var left = dt
        while (left > 0f) {
            val step = min(left, 1f / 120f)
            left -= step
            body(step)
        }
        frost = approach(frost, if (power == Power.ICE) 1f else 0f, dt * 4f)
        aura = approach(aura, if (power == Power.SHIELD) 1f else 0f, dt * 4f)
    }

    private fun body(dt: Float) {
        val speed = clamp(vy / 1236f, -1f, 1f)
        val wantSquash = when (pose) {
            Pose.CHARGING -> 0.04f + 0.62f * charge
            Pose.JUMPING -> -0.36f * abs(speed)
            Pose.FALLING -> if (reaction == Reaction.DAMAGE) 0.08f else -0.3f
            Pose.DOWN -> 0.25f + 0.03f * sin(clock * 2f)
            Pose.IDLE -> 0.045f * sin(clock * 2.8f) // breathing
        }
        squash.step(wantSquash, dt, if (pose == Pose.CHARGING) 26f else 12f)
        squash.value = clamp(squash.value, -0.62f, 0.95f)

        val wantLean = when (pose) {
            Pose.JUMPING -> 0.16f * clamp(vx / 600f, -1f, 1f)
            Pose.CHARGING -> -0.11f * charge
            Pose.IDLE -> 0.025f * gazeX
            else -> 0f
        }
        lean.step(wantLean, dt)

        var wantTilt = when (pose) {
            Pose.JUMPING -> -speed * 0.16f
            Pose.FALLING -> if (reaction == Reaction.DAMAGE) 0.55f else 0.1f * sin(clock * 11f)
            else -> 0f
        }
        if (reaction == Reaction.VICTORY) wantTilt = 0.22f * sin(age * TAU * 1.5f)
        tilt.step(wantTilt, dt)

        jiggle.step(0f, dt, if (power == Power.RUBBER) 4f else 7f)
        // The curl trails behind the movement
        curl.step(clamp(-lean.speed * 0.12f + speed * 0.55f + vx / 1500f - squash.value * 0.5f + 0.08f * sin(clock * 2.1f), -1f, 1f), dt)
        hatLift.step(0f, dt)
        hatLift.value = clamp(hatLift.value, -3f, 9f)
        bubbleX.step(clamp(-vx * 0.008f, -4f, 4f) - lean.speed, dt)
        bubbleY.step(clamp(-vy * 0.004f, -5f, 5f) + 1.2f * sin(clock * 1.7f), dt)
    }

    private fun idleLife(dt: Float) {
        blinkAge += dt
        blinkIn -= dt
        if (blinkIn <= 0f) {
            blinkAge = 0f
            // Now and then a quick double blink
            blinkIn = if (random.nextFloat() < 0.18f) 0.24f else 1.6f + random.nextFloat() * 3f
        }
        lookIn -= dt
        if (lookIn <= 0f) {
            lookIn = 0.8f + random.nextFloat() * 2.2f
            when (random.nextInt(6)) {
                0 -> { lookX = -0.9f; lookY = 0.1f }
                1 -> { lookX = 0.2f; lookY = 0.9f }
                2 -> { lookX = 0f; lookY = 0f } // straight at the player
                3 -> { lookX = 1f; lookY = -0.3f }
                else -> { lookX = 0.8f; lookY = 0.05f } // towards the next platform
            }
        }
        var tx = lookX
        var ty = lookY
        var snap = 9f
        when (pose) {
            Pose.CHARGING -> { tx = 0.95f; ty = 0.25f }
            Pose.JUMPING -> { tx = 0.6f; ty = clamp(vy / 600f, -1f, 1f) }
            Pose.FALLING -> { tx = 0f; ty = -0.8f; snap = 18f }
            else -> {}
        }
        if (reaction == Reaction.MAGNET) { tx = sin(age * 11f) * 0.8f; ty = cos(age * 11f) * 0.8f; snap = 30f }
        gazeX = approach(gazeX, tx, dt * snap * max(0.2f, abs(tx - gazeX)))
        gazeY = approach(gazeY, ty, dt * snap * max(0.2f, abs(ty - gazeY)))
    }

    private fun expression(dt: Float) {
        eyes = Eyes.OPEN
        mouth = "mouth_smile"
        mouthSize = 1f
        pupilSize = 1f
        browAlpha = 0f
        browTilt = 0f
        browLift = 0f
        cheek = 0.55f
        var top = 0f
        var bottom = 0f
        var angry = 0f

        when (power) {
            Power.FIRE -> {
                top = 0.2f; angry = 0.55f; browAlpha = 1f; browTilt = 0.34f; mouth = "mouth_smirk"
            }
            Power.ICE -> {
                top = 0.12f; angry = -0.3f; browAlpha = 1f; browTilt = -0.26f; mouth = "mouth_wavy"; cheek = 0.3f
            }
            Power.RUBBER -> mouth = "mouth_smirk"
            Power.SHIELD -> { bottom = 0.16f; mouth = "mouth_smirk" }
            else -> {}
        }
        when (pose) {
            Pose.CHARGING -> {
                top = 0.14f + 0.2f * charge
                bottom = 0.06f + 0.12f * charge
                angry = 0.3f + 0.3f * charge
                browAlpha = 1f
                browTilt = 0.18f + 0.2f * charge
                browLift = -2f * charge
                mouth = if (charge > 0.55f) "mouth_grit" else "mouth_smirk"
                cheek = 0.55f + 0.35f * charge
            }
            Pose.JUMPING -> {
                top = 0f; bottom = 0f; angry = 0f; browAlpha = 0f
                mouth = if (vy > 0f) "mouth_grin" else "mouth_o"
                mouthSize = if (vy > 0f) 1f else 0.8f
            }
            Pose.FALLING -> {
                top = 0f; bottom = 0f; angry = -0.2f; browAlpha = 1f; browTilt = -0.34f; browLift = 2.5f
                mouth = "mouth_yell"
                pupilSize = 0.62f
                cheek = 0.3f
            }
            Pose.DOWN -> {
                eyes = Eyes.DIZZY; mouth = "mouth_wavy"; top = 0f; angry = 0f; browAlpha = 0f
            }
            Pose.IDLE -> if (sinceLanding < 0.16f) eyes = Eyes.SHUT
        }
        val t = age
        when (reaction) {
            Reaction.PERFECT, Reaction.VICTORY -> {
                eyes = Eyes.HAPPY; mouth = "mouth_grin"; browAlpha = 0f; cheek = 0.95f
                mouthSize = if (reaction == Reaction.VICTORY) 1.15f else 1f
            }
            Reaction.COIN -> { bottom = 0.34f; top = 0f; angry = 0f; mouth = "mouth_grin"; mouthSize = 0.85f; pupilSize = 1.18f; cheek = 0.8f }
            Reaction.FIRE -> {
                browAlpha = 1f; browTilt = 0.42f; angry = 0.75f; top = 0.26f; bottom = 0.1f
                mouth = if (t < 0.45f) "mouth_yell" else "mouth_grin"
            }
            Reaction.ICE -> {
                top = 0f; bottom = 0f; angry = 0f; browAlpha = 1f; browTilt = -0.3f; browLift = 2f
                pupilSize = 0.65f
                mouth = if (t < 0.4f) "mouth_o" else "mouth_grit"
                cheek = 0.2f
            }
            Reaction.RUBBER -> { eyes = if (t < 0.45f) Eyes.HAPPY else Eyes.OPEN; mouth = "mouth_grin" }
            Reaction.SHIELD -> { bottom = 0.3f; mouth = "mouth_grin"; browAlpha = 0f; pupilSize = 1.12f }
            Reaction.MAGNET -> { mouth = "mouth_o"; pupilSize = 1.2f; mouthSize = 0.75f }
            Reaction.SAVED -> {
                // A scare, then relief
                if (t < 0.4f) { mouth = "mouth_o"; pupilSize = 0.65f; browAlpha = 1f; browTilt = -0.3f }
                else { eyes = Eyes.HAPPY; mouth = "mouth_grin"; browAlpha = 0f }
            }
            Reaction.DAMAGE -> {
                eyes = if (pose == Pose.DOWN || t > 0.55f) Eyes.DIZZY else Eyes.OUCH
                mouth = if (t > 0.55f) "mouth_wavy" else "mouth_yell"
                browAlpha = 1f; browTilt = -0.4f; cheek = 0.2f
            }
            Reaction.NONE -> {}
        }
        // Eyes stay wide open in mid-air
        val blink = if (blinkAge < 0.17f && pose != Pose.JUMPING && pose != Pose.FALLING) sin(blinkAge / 0.17f * PI.toFloat()) else 0f
        lidTop = approach(lidTop, top, dt * 5f)
        lidBottom = approach(lidBottom, bottom, dt * 5f)
        lidTilt = approach(lidTilt, angry, dt * 8f)
        // A blink closes the lid on top of whatever the mood is
        blinkLid = blink
    }

    private fun colours(dt: Float, r: Float, g: Float, b: Float) {
        // Colour changes (powers) flow instead of popping
        val k = if (tinted) min(1f, dt * 9f) else 1f
        tinted = true
        tint.set(tint.r + (r - tint.r) * k, tint.g + (g - tint.g) * k, tint.b + (b - tint.b) * k)

        val top = max(tint.r, max(tint.g, tint.b))
        val low = min(tint.r, min(tint.g, tint.b))
        val d = top - low
        var hue = when {
            d < 0.001f -> 0.62f
            top == tint.r -> ((tint.g - tint.b) / d) / 6f
            top == tint.g -> ((tint.b - tint.r) / d + 2f) / 6f
            else -> ((tint.r - tint.g) / d + 4f) / 6f
        }
        hue = (hue + 1f) % 1f
        var sat = if (top > 0f) d / top else 0f
        if (sat < 0.12f) {
            hue = 0.61f
            sat = 0.22f
        }
        fun towards(target: Float, amount: Float): Float {
            val gap = ((target - hue + 1.5f) % 1f) - 0.5f
            return hue + clamp(gap, -amount, amount)
        }
        shade.hsv(towards(0.68f, 0.09f), min(1f, sat * 1.25f), top * 0.46f)
        light.hsv(towards(0.15f, 0.085f), sat * 0.62f, min(1f, top * 1.2f))
        rim.set(tint.r * 0.3f + 0.7f, tint.g * 0.3f + 0.7f, tint.b * 0.3f + 0.7f)
        line.hsv(towards(0.7f, 0.11f), min(1f, sat * 1.2f), top * 0.27f)
        iris.hsv(towards(0.68f, 0.12f), min(1f, sat * 1.15f + 0.05f), 0.72f)
    }

    // ------------------------------------------------------------- drawing

    /** Soft contact shadow on a platform. */
    fun drawShadow(p: Painter, x: Float, ground: Float, height: Float, scale: Float = 1f) {
        val k = 1f / (1f + max(0f, height) / 75f)
        val width = WIDTH * scale * (1.12f + 0.3f * squash.value) * (0.45f + 0.55f * k)
        rect(p, "shadow", x, ground + 0.5f, width, 13f * scale * (0.5f + 0.5f * k), 0.05f, 0.03f, 0.1f, 0.4f * k)
        rect(p, "shadow", x, ground + 0.5f, width * 0.62f, 6f * scale, 0.05f, 0.03f, 0.1f, 0.38f * k * k * k)
    }

    /** x, y: the point between the feet. */
    fun draw(p: Painter, x: Float, y: Float, hat: Hat, scale: Float = 1f) {
        this.scale = scale
        var sx = x
        var sy = y
        var s = squash.value
        if (reaction == Reaction.VICTORY) {
            val beat = abs(sin(age * PI.toFloat() * 2.5f))
            sy += beat * 15f * scale * (1f - age / reaction.seconds * 0.5f)
            s -= (beat - 0.5f) * 0.18f
        }
        // A little rebound off the ground after landing
        if (pose == Pose.IDLE && sinceLanding < 0.6f && s < 0f) sy += -s * 22f * scale
        if (pose == Pose.CHARGING && charge > 0.75f) sx += sin(clock * 70f) * (charge - 0.75f) * 3f * scale
        if (reaction == Reaction.ICE || power == Power.ICE && pose == Pose.IDLE) {
            val strength = if (reaction == Reaction.ICE) 1.3f else if (clock % 2.4f < 0.5f) 0.7f else 0f
            sx += sin(clock * 55f) * strength * scale
        }
        baseX = sx
        baseY = sy
        w = WIDTH * (1f + 0.5f * s)
        h = HEIGHT * (1f - 0.44f * s)
        turn = tilt.value

        val showCurl = hat == Hat.NONE || hat == Hat.GLASSES
        layer(p, "body_halo", light, if (power == null) 0.3f else 0.55f + 0.15f * sin(clock * 8f))
        if (showCurl) curlLayer(p, "curl_outline", line, 0.92f)
        layer(p, "body_outline", line, 0.92f)
        if (showCurl) {
            curlLayer(p, "curl_base", tint, 1f)
            curlLayer(p, "curl_shade", shade, 1f)
            curlLayer(p, "curl_gloss", white, 1f)
        }
        layer(p, "body_base", tint, 0.97f)
        layer(p, "body_shade", shade, 1f)
        layer(p, "body_glow", light, 0.88f + 0.08f * sin(clock * 2.4f))
        layer(p, "body_bubbles", rim, 0.55f, bubbleX.value * scale, bubbleY.value * scale)
        layer(p, "body_rim", rim, 0.9f)
        layer(p, "body_gloss", white, 0.95f)
        if (reaction == Reaction.DAMAGE && age < 0.5f && (age * 16f).toInt() % 2 == 0) layer(p, "body_base", white, 0.42f)

        face(p)
        head(p, hat)
        effects(p)
    }

    /** Maps a point of the body (u -1..1 across, v 0..1 upwards) to the world. */
    private fun point(u: Float, v: Float) {
        val up = max(0f, v)
        val wave = jiggle.value * 0.1f * sin(v * 4.6f - 0.6f)
        // Stretched in the air, the jelly turns into a drop: narrow below, round above
        val taper = max(0f, -squash.value) * 0.3f * (1f - min(1f, up)) * (1f - min(1f, up))
        var x = u * w / 2f * (1f + wave - taper)
        var y = v * h * (1f - jiggle.value * 0.05f)
        x += lean.value * h * up.pow(1.6f)
        val c = cos(turn)
        val s = sin(turn)
        val cy = h * 0.45f
        val ry = y - cy
        val nx = x * c - ry * s
        y = x * s + ry * c + cy
        px = baseX + nx * scale
        py = baseY + y * scale
    }

    private fun layer(p: Painter, region: String, tone: Tone, alpha: Float, dx: Float = 0f, dy: Float = 0f) {
        var i = 0
        for (row in 0..GRID) {
            val ty = row / GRID.toFloat()
            for (col in 0..GRID) {
                val tx = col / GRID.toFloat()
                // Matches the body pictures in tools/mascot.py
                point((tx * 256f - 128f) / 108f, (236f - ty * 256f) / 200f)
                xy[i] = px + dx
                uv[i] = tx
                xy[i + 1] = py + dy
                uv[i + 1] = ty
                i += 2
            }
        }
        p.mesh(region, GRID, GRID, xy, uv, tone.r, tone.g, tone.b, alpha)
    }

    // The curl bends along its length, more towards the tip
    private fun curlLayer(p: Painter, region: String, tone: Tone, alpha: Float) {
        point(0.02f, 0.93f)
        val rootX = px
        val rootY = py
        val size = 33f * scale
        var i = 0
        val n = 6
        for (row in 0..n) {
            val ty = row / n.toFloat()
            for (col in 0..n) {
                val tx = col / n.toFloat()
                val lx = (tx - 60f / 160f) * size
                val ly = (140f / 160f - ty) * size
                val along = clamp(ly / (size * 0.75f), 0f, 1f)
                val angle = turn - lean.value * 0.5f + curl.value * 0.75f * along
                val c = cos(angle)
                val s = sin(angle)
                xy[i] = rootX + lx * c - ly * s
                uv[i] = tx
                xy[i + 1] = rootY + lx * s + ly * c
                uv[i + 1] = ty
                i += 2
            }
        }
        p.mesh(region, n, n, xy, uv, tone.r, tone.g, tone.b, alpha)
    }

    private fun face(p: Painter) {
        val sq = squash.value
        val fx = scale * (1f + 0.16f * sq)
        val fy = scale * (1f - 0.22f * sq)
        val look = gazeX * 0.035f

        for (side in 0..1) {
            val u = (if (side == 0) -0.64f else 0.76f) + look
            point(u, 0.31f)
            rect(p, "cheek", px, py, 12.5f * fx, 7.5f * fy, 1f, 0.36f, 0.5f, cheek, turn)
        }

        for (side in 0..1) {
            val u = (if (side == 0) -0.31f else 0.41f) + look
            point(u, 0.55f)
            val cx = px
            val cy = py
            val inner = if (side == 0) 1f else -1f
            val rx = 8.4f * fx
            val ry = 10.2f * fy
            if (eyes != Eyes.OPEN) {
                val region = when (eyes) {
                    Eyes.HAPPY -> "eye_happy"
                    Eyes.SHUT -> "eye_shut"
                    Eyes.OUCH -> "eye_ouch"
                    else -> "eye_dizzy"
                }
                // The "ouch" eyes point at each other, the dizzy ones spin
                val flip = if (eyes == Eyes.OUCH) inner else 1f
                val spin = if (eyes == Eyes.DIZZY) clock * 7f * inner else turn
                rect(p, region, cx, cy, rx * 2f * flip, ry * 2f, ink.r, ink.g, ink.b, 1f, spin)
                continue
            }
            val top = min(1f, lidTop + blinkLid)
            if (top > 0.78f) {
                rect(p, "eye_shut", cx, cy, rx * 2f, ry * 2f, ink.r, ink.g, ink.b, 1f, turn)
                continue
            }
            eyePart(p, "eye_white", cx, cy, rx, ry, 0f, 0f, rx, ry, white, top, inner)
            val gx = gazeX * 2.3f * fx
            val gy = gazeY * 2.4f * fy
            val ix = 5.9f * fx * pupilSize.coerceAtMost(1.05f)
            val iy = 6.9f * fy * pupilSize.coerceAtMost(1.05f)
            eyePart(p, "iris", cx, cy, rx, ry, gx, gy - 0.5f * fy, ix, iy, iris, top, inner)
            eyePart(p, "pupil", cx, cy, rx, ry, gx * 1.08f, gy * 1.08f - 0.3f * fy, 3.4f * fx * pupilSize, 4.2f * fy * pupilSize, white, top, inner)
            // The reflections stay almost still while the eye turns
            eyePart(p, "catchlight", cx, cy, rx, ry, gx * 0.5f + 0.4f, gy * 0.5f, 5.6f * fx, 6.4f * fy, white, top, inner)
            if (top > 0.08f || lidBottom > 0.08f) lids(p, cx, cy, rx, ry, top, inner)
        }

        if (browAlpha > 0f) for (side in 0..1) {
            val inner = if (side == 0) 1f else -1f
            val u = (if (side == 0) -0.33f else 0.43f) + look
            point(u, 0.79f)
            // browTilt > 0 lowers the inner ends (determined), < 0 raises them (worried)
            rect(p, "brow", px, py + browLift * scale, 13.5f * fx, 5.4f * scale, line.r, line.g, line.b, browAlpha, turn - inner * browTilt)
        }

        point(0.05f + look * 1.5f, 0.255f)
        var ms = mouthSize
        if (mouth == "mouth_o") ms *= 1f + 0.06f * sin(clock * 13f)
        val chatter = if (mouth == "mouth_grit" && power == Power.ICE) sin(clock * 48f) * 0.6f else 0f
        rect(p, mouth, px, py + chatter, 17f * fx * ms, 13.4f * fy * ms, 1f, 1f, 1f, 1f, turn)
    }

    private fun lidLine(x: Float, ry: Float, top: Float, inner: Float) =
        ry * (1f - 2f * top) - lidTilt * inner * x * ry * 0.34f

    private fun lowLine(x: Float, ry: Float) =
        -ry * (1f - 2f * lidBottom) - (if (lidBottom > 0.01f) ry * 0.22f * x * x else 0f)

    // One piece of an open eye, cut off by the lids
    private fun eyePart(
        p: Painter, region: String, cx: Float, cy: Float, rx: Float, ry: Float,
        ox: Float, oy: Float, hw: Float, hh: Float, tone: Tone, top: Float, inner: Float,
    ) {
        val n = 8
        var i = 0
        for (row in 0..1) for (col in 0..n) {
            val lx = ox - hw + 2f * hw * col / n
            val x = lx / rx
            val high = min(oy + hh, lidLine(x, ry, top, inner))
            val low = max(oy - hh, lowLine(x, ry))
            val ly = if (row == 0) max(high, min(low, oy + hh)) else min(low, max(high, oy - hh))
            xy[i] = cx + lx
            uv[i] = col / n.toFloat()
            xy[i + 1] = cy + ly
            uv[i + 1] = clamp((oy + hh - ly) / (2f * hh), 0f, 1f)
            i += 2
        }
        p.mesh(region, n, 1, xy, uv, tone.r, tone.g, tone.b, 1f)
    }

    // The dark line along a lid that has come down (or up)
    private fun lids(p: Painter, cx: Float, cy: Float, rx: Float, ry: Float, top: Float, inner: Float) {
        for (lower in 0..1) {
            if (if (lower == 0) top <= 0.08f else lidBottom <= 0.08f) continue
            val n = 8
            var i = 0
            for (row in 0..1) for (col in 0..n) {
                val x = -1f + 2f * col / n
                val round = ry * sqrt(max(0f, 1f - x * x))
                val line = if (lower == 0) lidLine(x * 1f, ry, top, inner) else lowLine(x, ry)
                val y = clamp(line, -round, round)
                val thick = (if (lower == 0) 0.75f else 0.45f) * scale
                xy[i] = cx + x * rx
                uv[i] = 0.5f
                xy[i + 1] = cy + y + if (row == 0) thick else -thick
                uv[i + 1] = 0.5f
                i += 2
            }
            p.mesh("dot", n, 1, xy, uv, ink.r, ink.g, ink.b, 1f)
        }
    }

    private fun head(p: Painter, hat: Hat) {
        val lift = max(-1f, hatLift.value) + if (pose == Pose.FALLING) 7f else 0f
        val wide = scale * (1f + 0.3f * squash.value)
        val angle = turn - lean.value * 0.6f
        if (frost > 0f) {
            point(-0.05f, 0.9f)
            anchored(p, "frost", px, py, 160f, 80f, 80f, 66f, 0.21f * wide, 0.19f * scale * (0.5f + 0.5f * frost), angle, frost)
        }
        when (hat) {
            Hat.NONE -> {}
            Hat.CAP -> {
                point(-0.04f, 0.89f)
                anchored(p, "hat_cap", px, py + lift * scale, 256f, 144f, 104f, 108f, 0.285f * wide, 0.28f * scale, angle + 0.07f, 1f)
            }
            Hat.GLASSES -> {
                point(0.05f + gazeX * 0.035f, 0.55f)
                val slip = max(-2f, min(4f, hatLift.value * 0.4f))
                anchored(p, "hat_glasses", px, py - slip * scale, 256f, 120f, 128f, 60f, 0.169f * wide, 0.19f * scale, turn, 1f)
            }
            Hat.BOW -> {
                point(0.36f, 0.91f)
                anchored(p, "hat_bow", px, py + lift * 0.7f * scale, 200f, 144f, 100f, 70f, 0.19f * wide, 0.19f * scale, angle - 0.22f + curl.value * 0.14f, 1f)
            }
            Hat.CROWN -> {
                point(-0.03f, 0.9f)
                anchored(p, "hat_crown", px, py + lift * scale, 224f, 144f, 112f, 126f, 0.2f * wide, 0.195f * scale, angle - 0.08f, 1f)
                if (clock % 2.6f < 0.4f) {
                    val k = sin(clock % 2.6f / 0.4f * PI.toFloat())
                    rect(p, "sparkle", px + 11f * wide, py + (lift + 16f) * scale, 13f * k, 13f * k, 1f, 1f, 0.85f, 1f)
                }
            }
        }
    }

    private fun effects(p: Painter) {
        point(0f, 0.5f)
        val cx = px
        val cy = py
        val s = scale

        if (power == Power.FIRE || reaction == Reaction.FIRE) {
            val burst = if (reaction == Reaction.FIRE) 1f + 0.6f * max(0f, 1f - age) else 1f
            point(0f, 0.96f)
            for (i in 0..2) {
                val off = (i - 1) * 13f * s
                val flick = 1f + 0.2f * sin(clock * (13f + i * 3f) + i * 2f)
                val size = (if (i == 1) 21f else 14f) * s * burst * flick
                rect(p, "flame", px + off - vx * 0.012f, py + size * 0.55f - (if (i == 1) 0f else 4f * s), size * 0.78f, size, 1f, 1f, 1f, 0.95f,
                    turn + (i - 1) * -0.25f + 0.12f * sin(clock * 9f + i))
            }
        }
        if (power == Power.ICE) for (i in 0..2) {
            val t = (clock * 0.8f + i / 3f) % 1f
            val k = sin(t * PI.toFloat()) * 9f * s
            rect(p, "sparkle", cx + (i - 1) * 27f * s, cy + (20f - 34f * t) * s, k, k, 0.8f, 0.97f, 1f, 0.95f)
        }
        if (aura > 0f) {
            val pulse = 1f + 0.03f * sin(clock * 5f) + if (reaction == Reaction.SHIELD) 0.3f * max(0f, 0.35f - age) else 0f
            val size = max(w, h) * 1.45f * s * pulse * (0.7f + 0.3f * aura)
            rect(p, "bubble", cx, cy + 3f * s, size, size * 0.96f, 0.82f, 0.9f, 1f, 0.9f * aura)
        }
        if (power == Power.MAGNET) for (i in 0..2) {
            val t = 1f - (clock * 1.1f + i / 3f) % 1f // rings drawn in towards the jelly
            val size = (56f + 46f * t) * s
            rect(p, "bubble", cx, cy, size, size, 1f, 0.45f, 1f, 0.55f * sin(t * PI.toFloat()))
        }

        when (reaction) {
            Reaction.DAMAGE -> stars(p, 3, 1f)
            Reaction.PERFECT, Reaction.SAVED -> ring(p, cx, cy, 1f, 0.92f, 0.45f)
            Reaction.COIN -> ring(p, cx, cy, 1f, 0.85f, 0.3f)
            Reaction.VICTORY -> for (i in 0..5) {
                val a = i * TAU / 6f + age * 2.2f
                val k = (0.6f + 0.4f * sin(age * 12f + i * 1.7f)) * 14f * s * min(1f, (reaction.seconds - age) * 3f)
                rect(p, "sparkle", cx + cos(a) * 46f * s, cy + sin(a) * 38f * s, k, k, 1f, 0.9f, 0.4f, 1f)
            }
            else -> {}
        }
        if (pose == Pose.DOWN && reaction != Reaction.DAMAGE) stars(p, 2, 0.8f)
        if (pose == Pose.FALLING && reaction != Reaction.DAMAGE) {
            val bob = sin(clock * 9f) * 2f
            point(0.95f, 0.85f)
            rect(p, "drop", px + 5f * s, py + (6f + bob) * s, 9f * s, 12f * s, 1f, 1f, 1f, 1f, -0.5f)
        }
    }

    private fun stars(p: Painter, count: Int, size: Float) {
        point(0f, 1.12f)
        val cx = px
        val cy = py
        for (i in 0 until count) {
            val a = clock * 6f + i * TAU / count
            val k = (11f + 4f * sin(a)) * scale * size
            rect(p, "sparkle", cx + cos(a) * 23f * scale, cy + sin(a) * 6f * scale, k, k, 1f, 0.88f, 0.25f, 1f)
        }
    }

    // A ring of light that opens and fades: the answer to a good moment
    private fun ring(p: Painter, cx: Float, cy: Float, r: Float, g: Float, b: Float) {
        val t = age / 0.4f
        if (t >= 1f) return
        val size = (44f + 62f * (1f - exp(-t * 3f))) * scale
        rect(p, "bubble", cx, cy, size, size, r, g, b, (1f - t) * 0.9f)
    }

    // A picture placed by one of its pixels
    private fun anchored(
        p: Painter, region: String, x: Float, y: Float, pw: Float, ph: Float, ax: Float, ay: Float,
        kx: Float, ky: Float, angle: Float, alpha: Float,
    ) {
        val ox = (pw / 2f - ax) * kx
        val oy = (ay - ph / 2f) * ky
        val c = cos(angle)
        val s = sin(angle)
        rect(p, region, x + ox * c - oy * s, y + ox * s + oy * c, pw * kx, ph * ky, 1f, 1f, 1f, alpha, angle)
    }

    private val quadXy = FloatArray(8)
    private val quadUv = floatArrayOf(0f, 0f, 1f, 0f, 0f, 1f, 1f, 1f)

    private fun rect(
        p: Painter, region: String, cx: Float, cy: Float, width: Float, height: Float,
        r: Float, g: Float, b: Float, a: Float, angle: Float = 0f,
    ) {
        if (a <= 0f) return
        val c = cos(angle)
        val s = sin(angle)
        for (i in 0..3) {
            val x = (if (i % 2 == 0) -0.5f else 0.5f) * width
            val y = (if (i < 2) 0.5f else -0.5f) * height
            quadXy[i * 2] = cx + x * c - y * s
            quadXy[i * 2 + 1] = cy + x * s + y * c
        }
        p.mesh(region, 1, 1, quadXy, quadUv, r, g, b, a)
    }
}

private fun clamp(v: Float, lo: Float, hi: Float) = max(lo, min(hi, v))

private fun approach(value: Float, target: Float, step: Float) =
    if (value < target) min(target, value + step) else max(target, value - step)
