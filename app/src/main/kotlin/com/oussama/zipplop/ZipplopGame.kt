package com.oussama.zipplop

import com.badlogic.gdx.ApplicationAdapter
import com.badlogic.gdx.Gdx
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

// barrierX: a wooden wall in the gap before this platform
private class Platform(val x: Float, val w: Float, var orb: Boolean = false, var barrierX: Float? = null) {
    operator fun contains(px: Float) = px >= x - w / 2 && px <= x + w / 2
}

private enum class State { IDLE, CHARGING, JUMPING, FALLING, DEAD }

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
    private var fire = false

    override fun create() {
        shapes = ShapeRenderer()
        batch = SpriteBatch()
        font = BitmapFont()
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
        fire = false
    }

    private fun addPlatform() {
        val last = platforms.last()
        val w = MathUtils.random(70f, 130f)
        val gap = MathUtils.random(50f, 170f)
        val next = Platform(last.x + last.w / 2 + gap + w / 2, w)
        // Every so often: a fire orb, followed by a wall that needs it
        if (platforms.size > 2 && !last.orb && MathUtils.randomBoolean(0.25f)) {
            last.orb = true
            next.barrierX = last.x + last.w / 2 + gap / 2
        }
        platforms.add(next)
    }

    private fun update(dt: Float) {
        when (state) {
            State.IDLE -> if (Gdx.input.justTouched()) {
                state = State.CHARGING
                charge = 0f
            }
            State.CHARGING -> if (Gdx.input.isTouched) {
                charge = minOf(charge + dt, 1.2f)
            } else {
                state = State.JUMPING
                time = 0f
                startX = x
                targetX = x + charge * 350f
            }
            State.JUMPING -> jump(dt)
            State.FALLING -> {
                fallSpeed += 2000f * dt
                y -= fallSpeed * dt
                if (y < -200f) die()
            }
            State.DEAD -> if (Gdx.input.justTouched()) reset()
        }
        cameraX = MathUtils.lerp(cameraX, x + 140f, minOf(1f, 6f * dt))
    }

    private fun jump(dt: Float) {
        time += dt
        val t = minOf(time / JUMP_TIME, 1f)
        x = MathUtils.lerp(startX, targetX, t)
        y = GROUND + 4 * JUMP_HEIGHT * t * (1 - t)

        for (p in platforms) {
            val wall = p.barrierX ?: continue
            if (startX < wall && x >= wall) {
                if (fire) {
                    p.barrierX = null
                    fire = false
                    score += 1
                } else {
                    x = wall - 25f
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
        val from = platforms.indexOfFirst { startX in it }
        if (to > from) {
            val p = platforms[to]
            score += if (kotlin.math.abs(x - p.x) < 12f) 2 else 1
            if (p.orb) {
                p.orb = false
                fire = true
            }
            while (platforms.size - to < 6) addPlatform()
        }
    }

    private fun die() {
        state = State.DEAD
        if (score > best) {
            best = score
            val prefs = Gdx.app.getPreferences("zipplop")
            prefs.putInteger("best", best)
            prefs.flush()
        }
    }

    override fun render() {
        update(minOf(Gdx.graphics.deltaTime, 1f / 30f))
        ScreenUtils.clear(0.10f, 0.11f, 0.20f, 1f)

        world.apply()
        world.camera.position.set(cameraX, 400f, 0f)
        world.camera.update()
        shapes.projectionMatrix = world.camera.combined
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        for (p in platforms) {
            shapes.color = Color.SLATE
            shapes.rect(p.x - p.w / 2, -400f, p.w, GROUND + 400f)
            shapes.color = Color.GOLD
            shapes.rect(p.x - 12f, GROUND - 6f, 24f, 6f)
            if (p.orb) {
                shapes.color = Color.ORANGE
                shapes.circle(p.x, GROUND + 70f, 14f)
            }
            p.barrierX?.let {
                shapes.color = Color.BROWN
                shapes.rect(it - 8f, GROUND, 16f, BARRIER_HEIGHT)
            }
        }
        // The jelly squashes while charging
        val squash = if (state == State.CHARGING) charge / 1.2f else 0f
        val w = 44f + 26f * squash
        val h = 44f - 22f * squash
        shapes.color = if (fire) Color.ORANGE else Color.LIME
        shapes.ellipse(x - w / 2, y, w, h)
        shapes.color = Color.BLACK
        shapes.circle(x - 7f, y + h * 0.6f, 4f)
        shapes.circle(x + 9f, y + h * 0.6f, 4f)
        shapes.end()

        hud.apply(true)
        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        font.data.setScale(3f)
        font.draw(batch, "$score", 30f, hud.worldHeight - 40f)
        font.data.setScale(1.5f)
        font.draw(batch, "BEST $best", 30f, hud.worldHeight - 100f)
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
    }
}
