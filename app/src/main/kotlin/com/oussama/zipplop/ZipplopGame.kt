package com.oussama.zipplop

import com.badlogic.gdx.ApplicationAdapter
import com.badlogic.gdx.Gdx
import com.badlogic.gdx.audio.Sound
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.g2d.BitmapFont
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.graphics.glutils.ShapeRenderer
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.ScreenUtils
import com.badlogic.gdx.utils.viewport.ExtendViewport

private const val GROUND = 250f
private const val JUMP_TIME = 0.55f
private const val JUMP_HEIGHT = 170f
private const val BARRIER_HEIGHT = 260f

private enum class Power(val color: Color) { FIRE(Color.ORANGE), RUBBER(Color.PINK), ICE(Color.CYAN) }

// barrierX: a wooden wall in the gap before this platform. range > 0: the platform moves
private class Platform(
    var x: Float,
    val w: Float,
    var orb: Power? = null,
    var barrierX: Float? = null,
    var range: Float = 0f,
) {
    val baseX = x
    var phase = 0f
    operator fun contains(px: Float) = px >= x - w / 2 && px <= x + w / 2
}

private class Particle(var x: Float, var y: Float, val vx: Float, var vy: Float, val color: Color, var life: Float)

private enum class State { IDLE, CHARGING, JUMPING, FALLING, DEAD }

// Background colour of each world, one world every 10 points
private val WORLDS = listOf(
    Color(0.10f, 0.11f, 0.20f, 1f),
    Color(0.20f, 0.09f, 0.16f, 1f),
    Color(0.05f, 0.17f, 0.17f, 1f),
    Color(0.16f, 0.10f, 0.26f, 1f),
)

class ZipplopGame : ApplicationAdapter() {
    private lateinit var shapes: ShapeRenderer
    private lateinit var batch: SpriteBatch
    private lateinit var font: BitmapFont
    private val world = ExtendViewport(480f, 800f)
    private val hud = ExtendViewport(480f, 800f)

    private val platforms = mutableListOf<Platform>()
    private var state = State.IDLE
    private var x = 0f
    private var y = GROUND
    private var fallSpeed = 0f
    private var charge = 0f
    private var time = 0f
    private var startX = 0f
    private var targetX = 0f
    private var cameraX = 140f
    private var score = 0
    private var best = 0
    private var power: Power? = null
    private var iceJumps = 0
    private var current = 0
    private var startY = GROUND
    private var arc = JUMP_HEIGHT
    private var bounce = 0f
    private var shake = 0f
    private val particles = mutableListOf<Particle>()
    private val sounds = mutableMapOf<String, Sound>()
    private val background = Color()

    override fun create() {
        shapes = ShapeRenderer()
        batch = SpriteBatch()
        font = BitmapFont()
        for (name in listOf("jump", "land", "perfect", "burn", "power", "die")) {
            sounds[name] = Gdx.audio.newSound(Gdx.files.internal("$name.wav"))
        }
        background.set(WORLDS[0])
        best = Gdx.app.getPreferences("zipplop").getInteger("best", 0)
        reset()
    }

    private fun reset() {
        platforms.clear()
        platforms.add(Platform(0f, 130f))
        repeat(6) { addPlatform() }
        state = State.IDLE
        x = 0f
        y = GROUND
        cameraX = 140f
        score = 0
        power = null
        current = 0
        particles.clear()
    }

    private fun addPlatform() {
        val last = platforms.last()
        val w = MathUtils.random(70f, 130f)
        val gap = MathUtils.random(50f, 170f)
        val next = Platform(last.x + last.w / 2 + gap + w / 2, w)
        // Orbs and walls stay on still platforms, so a wall never gets covered
        if (platforms.size > 2 && last.orb == null && last.range == 0f && MathUtils.randomBoolean(0.25f)) {
            // A fire orb, followed by a wall that needs it
            last.orb = Power.FIRE
            next.barrierX = last.x + last.w / 2 + gap / 2
        } else if (platforms.size > 2 && last.orb == null && MathUtils.randomBoolean(0.2f)) {
            last.orb = if (MathUtils.randomBoolean()) Power.RUBBER else Power.ICE
        } else if (platforms.size > 8 && MathUtils.randomBoolean(0.3f)) {
            next.range = 25f
            next.phase = MathUtils.random(MathUtils.PI2)
        }
        platforms.add(next)
    }

    private fun play(name: String) {
        sounds[name]?.play(0.7f)
    }

    private fun burst(px: Float, py: Float, color: Color, count: Int) {
        repeat(count) {
            particles.add(
                Particle(px, py, MathUtils.random(-160f, 160f), MathUtils.random(40f, 320f), color, MathUtils.random(0.3f, 0.8f))
            )
        }
    }

    private fun movePlatforms(dt: Float) {
        if (power == Power.ICE) return
        for ((i, p) in platforms.withIndex()) {
            if (p.range == 0f) continue
            val old = p.x
            p.phase += dt * 1.8f
            p.x = p.baseX + p.range * MathUtils.sin(p.phase)
            // The jelly rides the platform it stands on
            if (i == current && (state == State.IDLE || state == State.CHARGING)) x += p.x - old
        }
    }

    private fun startJump(distance: Float, height: Float) {
        state = State.JUMPING
        time = 0f
        startX = x
        startY = y
        targetX = x + distance
        arc = height
        play("jump")
    }

    private fun update(dt: Float) {
        movePlatforms(dt)
        when (state) {
            State.IDLE -> if (Gdx.input.justTouched()) {
                state = State.CHARGING
                charge = 0f
            }
            State.CHARGING -> if (Gdx.input.isTouched) {
                charge = minOf(charge + dt, 1.2f)
            } else {
                startJump(charge * 350f, JUMP_HEIGHT)
            }
            State.JUMPING -> {
                // Rubber: one extra jump in mid-air
                if (power == Power.RUBBER && Gdx.input.justTouched()) {
                    power = null
                    burst(x, y, Color.PINK, 12)
                    startJump(130f, JUMP_HEIGHT * 0.6f)
                }
                jump(dt)
            }
            State.FALLING -> {
                fallSpeed += 2000f * dt
                y -= fallSpeed * dt
                if (y < -200f) die()
            }
            State.DEAD -> if (Gdx.input.justTouched()) reset()
        }

        for (q in particles) {
            q.vy -= 900f * dt
            q.x += q.vx * dt
            q.y += q.vy * dt
            q.life -= dt
        }
        particles.removeAll { it.life <= 0f }
        bounce = maxOf(0f, bounce - dt * 4f)
        shake = maxOf(0f, shake - dt * 30f)
        background.lerp(WORLDS[(score / 10) % WORLDS.size], minOf(1f, 2f * dt))
        cameraX = MathUtils.lerp(cameraX, x + 140f, minOf(1f, 6f * dt))
    }

    private fun jump(dt: Float) {
        time += dt
        val t = minOf(time / JUMP_TIME, 1f)
        x = MathUtils.lerp(startX, targetX, t)
        y = MathUtils.lerp(startY, GROUND, t) + 4 * arc * t * (1 - t)

        for (p in platforms) {
            val wall = p.barrierX ?: continue
            if (startX < wall && x >= wall) {
                if (power == Power.FIRE) {
                    p.barrierX = null
                    power = null
                    score += 1
                    shake = 8f
                    burst(wall, y, Color.ORANGE, 30)
                    play("burn")
                } else {
                    x = wall - 25f
                    shake = 10f
                    state = State.FALLING
                    fallSpeed = 0f
                    return
                }
            }
        }
        if (t >= 1f) land()
    }

    private fun land() {
        val to = platforms.indexOfFirst { x in it }
        if (to < 0) {
            state = State.FALLING
            fallSpeed = 300f
            return
        }
        state = State.IDLE
        bounce = 1f
        val p = platforms[to]
        val advanced = to > current
        current = to
        if (!advanced) {
            play("land")
            return
        }
        if (power == Power.ICE && --iceJumps <= 0) power = null
        if (kotlin.math.abs(x - p.x) < 12f) {
            score += 2
            burst(x, y, Color.GOLD, 20)
            play("perfect")
        } else {
            score += 1
            burst(x, y, Color.LIGHT_GRAY, 6)
            play("land")
        }
        p.orb?.let {
            power = it
            iceJumps = 3
            p.orb = null
            burst(x, y + 30f, it.color, 16)
            play("power")
        }
        while (platforms.size - to < 6) addPlatform()
    }

    private fun die() {
        state = State.DEAD
        play("die")
        if (score > best) {
            best = score
            val prefs = Gdx.app.getPreferences("zipplop")
            prefs.putInteger("best", best)
            prefs.flush()
        }
    }

    override fun render() {
        update(minOf(Gdx.graphics.deltaTime, 1f / 30f))
        ScreenUtils.clear(background)

        world.apply()
        world.camera.position.set(
            cameraX + MathUtils.random(-shake, shake),
            400f + MathUtils.random(-shake, shake),
            0f,
        )
        world.camera.update()
        shapes.projectionMatrix = world.camera.combined
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        for (p in platforms) {
            shapes.color = if (p.range > 0f) Color.ROYAL else Color.SLATE
            shapes.rect(p.x - p.w / 2, -400f, p.w, GROUND + 400f)
            shapes.color = Color.GOLD
            shapes.rect(p.x - 12f, GROUND - 6f, 24f, 6f)
            p.orb?.let {
                shapes.color = it.color
                shapes.circle(p.x, GROUND + 70f, 14f)
            }
            p.barrierX?.let {
                shapes.color = Color.BROWN
                shapes.rect(it - 8f, GROUND, 16f, BARRIER_HEIGHT)
            }
        }
        for (q in particles) {
            shapes.color = q.color
            shapes.circle(q.x, q.y, 2f + 5f * q.life)
        }
        // The jelly squashes while charging and wobbles after landing
        val squash = if (state == State.CHARGING) charge / 1.2f else bounce * MathUtils.sin(bounce * 9f) * 0.5f
        val w = 44f + 26f * squash
        val h = 44f - 22f * squash
        shapes.color = power?.color ?: Color.LIME
        shapes.ellipse(x - w / 2, y, w, h)
        shapes.color = Color.BLACK
        shapes.circle(x - 7f, y + h * 0.6f, 4f)
        shapes.circle(x + 9f, y + h * 0.6f, 4f)
        // Power bar while charging
        if (state == State.CHARGING) {
            shapes.color = Color.DARK_GRAY
            shapes.rect(x - 30f, y + 60f, 60f, 8f)
            shapes.color = Color.GOLD
            shapes.rect(x - 30f, y + 60f, 50f * charge, 8f)
        }
        shapes.end()

        hud.apply(true)
        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        font.data.setScale(3f)
        font.draw(batch, "$score", 30f, hud.worldHeight - 40f)
        font.data.setScale(1.5f)
        font.draw(batch, "BEST $best", 30f, hud.worldHeight - 100f)
        power?.let { font.draw(batch, it.name, 30f, hud.worldHeight - 135f) }
        if (state == State.DEAD) {
            font.data.setScale(2.5f)
            font.draw(batch, "TAP TO RETRY", 110f, hud.worldHeight / 2 + 150f)
        }
        batch.end()
    }

    override fun resize(width: Int, height: Int) {
        world.update(width, height)
        hud.update(width, height, true)
    }

    override fun dispose() {
        shapes.dispose()
        batch.dispose()
        font.dispose()
        sounds.values.forEach { it.dispose() }
    }
}
