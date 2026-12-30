package com.oussama.zipplop

import com.badlogic.gdx.ApplicationAdapter
import com.badlogic.gdx.Gdx
import com.badlogic.gdx.audio.Music
import com.badlogic.gdx.graphics.GL20
import com.badlogic.gdx.graphics.Texture
import com.badlogic.gdx.graphics.g2d.GlyphLayout
import com.badlogic.gdx.math.Vector2
import com.badlogic.gdx.utils.Align
import com.badlogic.gdx.audio.Sound
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.g2d.BitmapFont
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.graphics.glutils.ShapeRenderer
import com.badlogic.gdx.math.MathUtils
import com.badlogic.gdx.utils.ScreenUtils
import com.badlogic.gdx.utils.viewport.ExtendViewport

/** startWorld, stats and autoPlay are only set by automatic tests on debug builds. */
class ZipplopGame(
    private val startWorld: Int = 0,
    private val stats: Boolean = false,
    private val autoPlay: Boolean = false,
) : ApplicationAdapter() {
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
    private var current = 0
    private var startY = GROUND
    private var arc = JUMP_HEIGHT
    private var bounce = 0f
    private var shake = 0f
    private val particles = mutableListOf<Particle>()
    private val sounds = mutableMapOf<String, Sound>()
    private lateinit var scenery: Scenery
    private var world1 = 0 // world being shown
    private var previousWorld = 0
    private var worldMix = 1f
    private lateinit var art: Art
    private lateinit var music: Music
    private val popups = mutableListOf<Popup>()
    private val trail = mutableListOf<TrailDot>()
    private val touch = Vector2()
    private val skins = Skin.values()
    private val ink = Color.valueOf("16203a")
    private val blue = Color.valueOf("3f74e8")
    private val green = Color.valueOf("2f8f3a")
    private val orange = Color.valueOf("f08a24")
    private val layout = GlyphLayout()
    private var clock = 0f
    private var deadTime = 0f
    private var combo = 0
    private var muted = false
    private var newBest = false
    private var coins = 0
    private var skin = Skin.LIME
    private var resumeState = State.IDLE
    private var fade = 1f
    private var wobble = 0f
    private var wobbleSpeed = 0f
    private var made = 0
    private var uses = 0
    private var mission = Mission.PERFECT
    private var progress = 0
    private val rockTint = Color()
    private val grassTint = Color()
    private var top = 800f // highest usable HUD position, below a camera notch
    private var idleTime = 0f
    private var statTime = 0f
    private var statFrames = 0
    private var statWorst = 0f
    private var jumps = 0

    override fun create() {
        shapes = ShapeRenderer()
        batch = SpriteBatch()
        art = Art(shapes)
        scenery = Scenery()
        world1 = startWorld % THEMES.size
        previousWorld = world1
        font = BitmapFont(Gdx.files.internal("font.fnt"))
        font.region.texture.setFilter(Texture.TextureFilter.Linear, Texture.TextureFilter.Linear)
        music = Gdx.audio.newMusic(Gdx.files.internal("music.wav"))
        music.isLooping = true
        music.volume = 0.35f
        muted = Gdx.app.getPreferences("zipplop").getBoolean("muted", false)
        if (!muted) music.play()
        val saved = Gdx.app.getPreferences("zipplop")
        coins = saved.getInteger("coins", 0)
        skin = Skin.values().firstOrNull { it.name == saved.getString("skin", "LIME") } ?: Skin.LIME
        mission = Mission.values()[saved.getInteger("mission", 0) % Mission.values().size]
        progress = saved.getInteger("progress", 0)
        for (name in listOf("jump", "land", "perfect", "burn", "power", "die", "coin")) {
            sounds[name] = Gdx.audio.newSound(Gdx.files.internal("$name.wav"))
        }
        best = Gdx.app.getPreferences("zipplop").getInteger("best", 0)
        reset()
        state = State.MENU
    }

    private fun reset() {
        platforms.clear()
        made = 0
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
        popups.clear()
        trail.clear()
        combo = 0
        newBest = false
        fade = 1f
    }

    private fun addPlatform() {
        val last = platforms.last()
        val w = MathUtils.random(70f, 130f)
        val gap = MathUtils.random(50f, 170f)
        val next = Platform(last.x + last.w / 2 + gap + w / 2, w)
        // Orbs and walls stay on still platforms, so a wall never gets covered
        made++
        val free = made > 2 && last.orb == null && last.kind == Kind.NORMAL
        if (free && last.range == 0f && MathUtils.randomBoolean(0.22f)) {
            // A fire orb, followed by a wall that needs it
            last.orb = Power.FIRE
            last.coin = false
            next.barrierX = last.x + last.w / 2 + gap / 2
        } else if (free && MathUtils.randomBoolean(0.25f)) {
            last.orb = listOf(Power.RUBBER, Power.ICE, Power.SHIELD, Power.MAGNET).random()
            last.coin = false
        }
        // Special platforms appear gradually
        val roll = MathUtils.random()
        if (next.barrierX == null) {
            if (made > 6 && roll < 0.15f) next.kind = Kind.CRUMBLE
            else if (made > 4 && roll < 0.25f) next.kind = Kind.SPRING
            else if (made > 8 && roll < 0.5f) {
                next.range = 25f
                next.phase = MathUtils.random(MathUtils.PI2)
            }
        }
        next.coin = MathUtils.randomBoolean(0.35f)
        platforms.add(next)
    }

    private fun play(name: String) {
        if (!muted) sounds[name]?.play(0.7f)
    }

    private fun popup(text: String, px: Float, py: Float, color: Color) {
        var y = py
        while (popups.any { kotlin.math.abs(it.y - y) < 28f && kotlin.math.abs(it.x - px) < 180f }) y += 28f
        popups.add(Popup(text, px, y, color))
    }

    private fun burst(px: Float, py: Float, color: Color, count: Int) {
        repeat(count) {
            particles.add(
                Particle(px, py, MathUtils.random(-160f, 160f), MathUtils.random(40f, 320f), color, MathUtils.random(0.3f, 0.8f))
            )
        }
    }

    // Returns true when the touch was on the sound button
    private fun soundButton(): Boolean {
        if (!Gdx.input.justTouched()) return false
        hud.unproject(touch.set(Gdx.input.x.toFloat(), Gdx.input.y.toFloat()))
        if (touch.dst(hud.worldWidth - 50f, top - 60f) > 45f) return false
        muted = !muted
        if (muted) music.pause() else music.play()
        val prefs = Gdx.app.getPreferences("zipplop")
        prefs.putBoolean("muted", muted)
        prefs.flush()
        return true
    }

    private fun save() {
        val prefs = Gdx.app.getPreferences("zipplop")
        prefs.putInteger("coins", coins)
        prefs.putString("skin", skin.name)
        prefs.putInteger("mission", mission.ordinal)
        prefs.putInteger("progress", progress)
        prefs.putInteger("best", maxOf(best, score))
        prefs.flush()
    }

    private fun owned(s: Skin) = s.price == 0 || bought[s.ordinal]

    private val bought by lazy { BooleanArray(skins.size) { Gdx.app.getPreferences("zipplop").getBoolean("own_${skins[it].name}", false) } }

    private fun tapped(cx: Float, cy: Float, w: Float, h: Float): Boolean {
        if (!Gdx.input.justTouched()) return false
        hud.unproject(touch.set(Gdx.input.x.toFloat(), Gdx.input.y.toFloat()))
        return kotlin.math.abs(touch.x - cx) <= w / 2 && kotlin.math.abs(touch.y - cy) <= h / 2
    }

    private fun shopRow(i: Int) = top - 235f - i * 92f

    private fun shop() {
        for ((i, s) in Skin.values().withIndex()) {
            if (!tapped(hud.worldWidth / 2, shopRow(i), 380f, 80f)) continue
            if (!owned(s)) {
                if (coins < s.price) return play("land")
                coins -= s.price
                val prefs = Gdx.app.getPreferences("zipplop")
                prefs.putBoolean("own_${s.name}", true)
                bought[s.ordinal] = true
                prefs.flush()
            }
            skin = s
            save()
            play("power")
        }
        if (tapped(hud.worldWidth / 2, 90f, 220f, 70f)) state = State.MENU
    }

    private val playing get() = state == State.IDLE || state == State.CHARGING || state == State.JUMPING || state == State.FALLING

    private fun pauseGame() {
        if (!playing) return
        resumeState = if (state == State.CHARGING) State.IDLE else state
        state = State.PAUSED
        shake = 0f
        save()
        if (stats) Gdx.app.log("PERF", "event paused")
    }

    // Called when the app goes to the background: never lose coins or progress
    override fun pause() {
        pauseGame()
        save()
    }

    /** The system back button or gesture (called on the game thread). */
    fun back() {
        when {
            state == State.SHOP -> state = State.MENU
            state == State.MENU -> Gdx.app.exit()
            playing -> pauseGame()
            else -> {
                best = maxOf(best, score)
                reset()
                state = State.MENU
            }
        }
    }

    private fun movePlatforms(dt: Float) {
        for ((i, p) in platforms.withIndex()) {
            p.dip = maxOf(0f, p.dip - dt * 4f)
            if (p.crumble > 0f) {
                p.crumble = maxOf(0f, p.crumble - dt)
                if (p.crumble == 0f) {
                    burst(p.x, GROUND, Color.TAN, 18)
                    if (i == current && (state == State.IDLE || state == State.CHARGING)) {
                        state = State.FALLING
                        fallSpeed = 0f
                    }
                }
            }
            if (p.gone) p.drop += 900f * dt
            if (p.range == 0f || power == Power.ICE) continue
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
        clock += dt
        fade = maxOf(0f, fade - dt * 3f)
        val pressedSound = soundButton()
        if (state == State.PAUSED) {
            if (!pressedSound && Gdx.input.justTouched()) state = resumeState
            return
        }
        movePlatforms(dt)
        if (autoPlay) playAlone(dt)
        wobbleSpeed += (-220f * wobble - 9f * wobbleSpeed) * dt
        wobble += wobbleSpeed * dt
        if (playing && tapped(50f, top - 60f, 80f, 80f)) pauseGame()
        else if (!pressedSound) when (state) {
            State.MENU -> if (tapped(hud.worldWidth / 2, 150f, 220f, 70f)) state = State.SHOP
                else if (Gdx.input.justTouched()) state = State.IDLE
            State.SHOP -> shop()
            State.PAUSED -> {}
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
                if (power == Power.SHIELD && y < 0f) rescue()
                else if (y < -200f) die()
            }
            State.DEAD -> {
                deadTime += dt
                // Short delay so a late tap does not skip the score panel
                if (deadTime > 0.6f && Gdx.input.justTouched()) reset()
            }
        }

        for (q in particles) {
            q.vy -= 900f * dt
            q.x += q.vx * dt
            q.y += q.vy * dt
            q.life -= dt
        }
        particles.removeAll { it.life <= 0f }
        for (q in popups) {
            q.y += 60f * dt
            q.life -= dt
        }
        popups.removeAll { it.life <= 0f }
        if (state == State.JUMPING) trail.add(TrailDot(x, y + 22f))
        for (d in trail) d.life -= dt
        trail.removeAll { it.life <= 0f }
        bounce = maxOf(0f, bounce - dt * 4f)
        shake = maxOf(0f, shake - dt * 30f)
        val wanted = (score / POINTS_PER_WORLD + startWorld) % THEMES.size
        if (wanted != world1) {
            previousWorld = world1
            world1 = wanted
            worldMix = 0f
        }
        worldMix = minOf(1f, worldMix + dt * 0.7f)
        cameraX = MathUtils.lerp(cameraX, x + 140f, minOf(1f, 6f * dt))
    }

    // Test player: jumps towards the next platform, now and then a little off centre
    private fun playAlone(dt: Float) {
        idleTime = if (state == State.IDLE || state == State.MENU || state == State.DEAD) idleTime + dt else 0f
        if (idleTime < 0.25f) return
        idleTime = 0f
        when (state) {
            State.MENU -> state = State.IDLE
            State.DEAD -> reset()
            State.IDLE -> {
                val t = platforms[current + 1]
                val landing = if (t.range > 0f && power != Power.ICE) t.baseX + t.range * MathUtils.sin(t.phase + 1.8f * JUMP_TIME) else t.x
                val miss = if (MathUtils.randomBoolean(0.5f)) MathUtils.random(-22f, 22f) else 0f
                startJump(landing + miss - x, JUMP_HEIGHT)
            }
            else -> {}
        }
    }

    // The shield puts the jelly back on a safe platform
    private fun rescue() {
        power = null
        if (platforms[current].gone) current++
        val p = platforms[current]
        platforms.getOrNull(current + 1)?.barrierX = null
        if (p.crumble > 0f) p.crumble = CRUMBLE_TIME
        x = p.x
        y = GROUND
        state = State.IDLE
        burst(x, y, Color.WHITE, 30)
        popup("SAVED!", x, y + 100f, Color.WHITE)
        play("power")
    }

    private fun advance(type: Mission, amount: Int = 1) {
        if (mission != type) return
        progress += amount
        if (progress < mission.goal) return
        coins += MISSION_REWARD
        popup("MISSION DONE +$MISSION_REWARD COINS", x, y + 150f, Color.GOLD)
        play("perfect")
        progress = 0
        mission = Mission.values()[(mission.ordinal + 1) % Mission.values().size]
    }

    private fun takeCoin(p: Platform) {
        if (!p.coin) return
        p.coin = false
        coins++
        burst(p.x, GROUND + 38f, Color.GOLD, 8)
        popup("+1 COIN", p.x, GROUND + 70f, Color.GOLD)
        play("coin")
        advance(Mission.COINS)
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
                    popup("BURN! +1", wall, y + 60f, Color.ORANGE)
                    shake = 8f
                    burst(wall, y, Color.ORANGE, 30)
                    play("burn")
                } else {
                    x = wall - 25f
                    burst(x, y + 20f, skin.color, 25)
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
        val to = platforms.indexOfFirst { x in it && !it.gone }
        if (to < 0) {
            state = State.FALLING
            fallSpeed = 300f
            return
        }
        state = State.IDLE
        jumps++
        bounce = 1f
        wobbleSpeed = 9f
        val p = platforms[to]
        p.dip = 1f
        burst(x, y, Color.LIGHT_GRAY, 5)
        val advanced = to > current
        current = to
        if (!advanced) {
            play("land")
            return
        }
        if ((power == Power.ICE || power == Power.MAGNET) && --uses <= 0) power = null
        advance(Mission.JUMPS)
        if (kotlin.math.abs(x - p.x) < 12f) {
            combo++
            // Perfect landings in a row are worth more
            val points = minOf(1 + combo, 5)
            score += points
            advance(Mission.PERFECT)
            popup(if (combo > 1) "PERFECT x$combo  +$points" else "PERFECT +$points", x, y + 80f, Color.GOLD)
            burst(x, y, Color.GOLD, 20)
            play("perfect")
        } else {
            combo = 0
            score += 1
            popup("+1", x, y + 80f, Color.WHITE)
            burst(x, y, Color.LIGHT_GRAY, 6)
            play("land")
        }
        takeCoin(p)
        p.orb?.let {
            power = it
            uses = if (it == Power.MAGNET) 5 else 3
            p.orb = null
            popup("${it.name}!", x, y + 120f, it.color)
            burst(x, y + 30f, it.color, 16)
            play("power")
        }
        // The magnet also pulls the coins ahead
        if (power == Power.MAGNET) for (i in 1..2) platforms.getOrNull(to + i)?.let { takeCoin(it) }
        while (platforms.size - current < 7) addPlatform()
        // Drop platforms left far behind, so long games stay fast
        while (current > 3) {
            platforms.removeAt(0)
            current--
        }
        if (p.kind == Kind.CRUMBLE && p.crumble < 0f) p.crumble = CRUMBLE_TIME
        if (p.kind == Kind.SPRING) {
            val target = platforms[current + 1]
            startJump(target.x - x, 230f)
            popup("BOING!", x, y + 130f, Color.RED)
        }
    }

    private fun die() {
        state = State.DEAD
        deadTime = 0f
        combo = 0
        save()
        play("die")
        if (stats) Gdx.app.log("PERF", "event dead")
        if (score > best) {
            newBest = true
            best = score
            val prefs = Gdx.app.getPreferences("zipplop")
            prefs.putInteger("best", best)
            prefs.flush()
        }
    }

    override fun render() {
        val delta = Gdx.graphics.deltaTime
        update(minOf(delta, 1f / 30f))
        ScreenUtils.clear(0f, 0f, 0f, 1f)
        drawBackground()
        drawWorld()
        drawHud()
        if (stats) logStats(delta)
    }

    private fun drawBackground() {
        val theme = THEMES[world1]
        val old = THEMES[previousWorld]
        rockTint.set(old.rock).lerp(theme.rock, worldMix)
        grassTint.set(old.grass).lerp(theme.grass, worldMix)

        hud.apply(true)
        val w = hud.worldWidth
        val h = hud.worldHeight
        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        if (worldMix < 1f) scenery.background(batch, w, h, cameraX, previousWorld, 1f)
        scenery.background(batch, w, h, cameraX, world1, worldMix)
        batch.end()
        shapes.projectionMatrix = hud.camera.combined
        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        art.weather(w, h, clock, if (worldMix < 0.5f) old.weather else theme.weather, cameraX)
        shapes.end()
    }

    private fun drawWorld() {
        val theme = THEMES[world1]
        val snow = MathUtils.lerp(THEMES[previousWorld].snow, theme.snow, worldMix)
        val color = power?.color ?: skin.color
        val squash = when (state) {
            State.CHARGING -> charge / 1.2f
            // Stretch with vertical speed while flying
            State.JUMPING -> -0.4f * kotlin.math.abs(1f - 2f * minOf(time / JUMP_TIME, 1f))
            State.MENU, State.IDLE -> 0.06f * MathUtils.sin(clock * 4f) + bounce * MathUtils.sin(bounce * 9f) * 0.5f
            else -> 0f
        } + wobble * 0.5f
        val falling = state == State.FALLING || state == State.DEAD
        val look = if (state == State.JUMPING) 1f else if (falling) -1f else 0f
        val dip = if (state == State.IDLE || state == State.CHARGING) 7f * MathUtils.sin(platforms[current].dip * MathUtils.PI) else 0f
        val jy = y - dip

        world.apply()
        world.camera.position.set(
            cameraX + MathUtils.random(-shake, shake),
            400f + MathUtils.random(-shake, shake),
            0f,
        )
        world.camera.update()

        batch.projectionMatrix = world.camera.combined
        batch.begin()
        for (p in platforms) if (p.drop <= 900f) {
            val px = p.x + art.shake(p, clock)
            scenery.platform(batch, p, rockTint, grassTint, snow, px, art.sink(p))
            p.orb?.let {
                scenery.lightsOn(batch)
                scenery.glow(batch, p.x, scenery.orbY(p, clock), 46f + 4f * MathUtils.sin(clock * 6f), it.color, 0.45f)
                scenery.lightsOff(batch)
            }
            scenery.props(batch, p, clock, px, art.sink(p))
        }
        for (d in trail) scenery.dot(batch, d.x, d.y, 130f * d.life, 130f * d.life, color, d.life * 1.6f)
        if (!falling && platforms.any { x in it }) {
            val k = 1f / (1f + (y - GROUND) / 90f)
            scenery.dot(batch, x, GROUND - 1f, 54f * k, 12f * k, Color.BLACK, 0.45f * k)
        }
        batch.end()

        shapes.projectionMatrix = world.camera.combined
        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        for (p in platforms) art.details(p, clock)
        shapes.end()

        batch.begin()
        scenery.jelly(batch, x, jy, squash, color)
        batch.end()

        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        art.face(x, jy, squash, clock, look, falling)
        if (state == State.CHARGING) art.powerBar(x, y + 70f, charge)
        shapes.end()

        batch.begin()
        scenery.hat(batch, x, jy, squash, skin.hat)
        for (q in particles) {
            val size = 4f + 10f * q.life
            scenery.dot(batch, q.x, q.y, size, size, q.color, minOf(1f, q.life * 2f))
        }
        scenery.lightsOn(batch)
        for (p in platforms) {
            if (p.coin) scenery.glow(batch, p.x, GROUND + 38f, 28f, Color.GOLD, 0.25f)
        }
        power?.let { scenery.glow(batch, x, y + 22f, 66f, it.color, 0.6f) }
        scenery.lightsOff(batch)
        batch.end()
    }

    private fun logStats(delta: Float) {
        statTime += delta
        statFrames++
        if (delta > statWorst) statWorst = delta
        if (statTime < 5f) return
        Gdx.app.log(
            "PERF",
            "fps=${(statFrames / statTime).toInt()} worstMs=${(statWorst * 1000).toInt()} " +
                "javaKB=${Gdx.app.javaHeap / 1024} nativeKB=${Gdx.app.nativeHeap / 1024} " +
                "platforms=${platforms.size} particles=${particles.size} jumps=$jumps score=$score world=$world1",
        )
        statTime = 0f
        statFrames = 0
        statWorst = 0f
    }

    private fun text(value: String, x: Float, y: Float, size: Float, color: Color, alpha: Float = 1f) {
        font.data.setScale(size / 64f)
        layout.setText(font, value, color, 0f, Align.left, false)
        val left = x - layout.width / 2
        font.setColor(0f, 0f, 0f, 0.65f * alpha)
        font.draw(batch, value, left + size * 0.07f, y - size * 0.07f)
        font.setColor(color.r, color.g, color.b, alpha)
        font.draw(batch, value, left, y)
    }

    private fun drawHud() {
        // Floating texts follow the world
        world.apply()
        batch.projectionMatrix = world.camera.combined
        batch.begin()
        for (q in popups) {
            font.data.setScale(24f / 64f)
            layout.setText(font, q.text)
            val half = layout.width / 2 + 10f
            val view = world.worldWidth / 2
            val px = MathUtils.clamp(q.x, cameraX - view + half, maxOf(cameraX - view + half, cameraX + view - half))
            text(q.text, px, q.y, 24f, q.color, minOf(1f, q.life * 2f))
        }
        batch.end()

        hud.apply(true)
        val w = hud.worldWidth
        val h = hud.worldHeight
        val dim = when (state) {
            State.SHOP -> 0.6f
            State.PAUSED -> 0.55f
            State.DEAD -> 0.25f
            else -> 0f
        }
        shapes.projectionMatrix = hud.camera.combined
        if (dim > 0f) {
            Gdx.gl.glEnable(GL20.GL_BLEND)
            shapes.begin(ShapeRenderer.ShapeType.Filled)
            art.fade(w, h, dim)
            shapes.end()
        }

        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        scenery.button(batch, w - 50f, top - 60f, 58f, 58f, ink, 0.55f)
        if (playing) {
            scenery.button(batch, 50f, top - 60f, 58f, 58f, ink, 0.55f)
            scenery.button(batch, w / 2, top - 130f, 230f, 190f, ink, 0.3f)
        }
        if (state == State.MENU) {
            scenery.button(batch, w / 2, h - 340f, 420f, 130f, ink, 0.45f)
            scenery.button(batch, w / 2, h - 455f, 300f, 76f, orange)
            scenery.button(batch, w / 2, 150f, 220f, 70f, blue)
        }
        if (state == State.DEAD) scenery.button(batch, w / 2, h / 2 + 125f, 370f, 300f, ink, 0.85f)
        if (state == State.SHOP) {
            for ((i, s) in skins.withIndex()) {
                val y = shopRow(i)
                scenery.button(batch, w / 2, y, 390f, 78f, if (s == skin) green else ink, 0.95f)
                scenery.jelly(batch, w / 2 - 145f, y - 28f, 0f, s.color)
            }
            scenery.button(batch, w / 2, 90f, 220f, 70f, blue)
        }
        batch.end()

        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        art.speaker(w - 50f, top - 60f, muted)
        if (playing) {
            art.pauseIcon(50f, top - 60f)
            art.progress(w / 2, top - 178f, 160f, progress.toFloat() / mission.goal)
        }
        if (state == State.SHOP) for ((i, _) in skins.withIndex()) art.face(w / 2 - 145f, shopRow(i) - 28f, 0f, clock, 0f, false)
        shapes.end()

        if (state == State.SHOP) {
            batch.begin()
            for ((i, s) in skins.withIndex()) scenery.hat(batch, w / 2 - 145f, shopRow(i) - 28f, 0f, s.hat)
            batch.end()
        }
        if (fade > 0f) {
            Gdx.gl.glEnable(GL20.GL_BLEND)
            shapes.begin(ShapeRenderer.ShapeType.Filled)
            art.fade(w, h, fade)
            shapes.end()
        }

        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        when (state) {
            State.MENU -> {
                text("ZIPPLOP", w / 2, h - 170f, 88f, Color.valueOf("fff2c2"))
                text("HOLD TO CHARGE, RELEASE TO JUMP", w / 2, h - 297f, 18f, Color.WHITE)
                text("TAP TO PLAY", w / 2, h - 442f, 32f, Color.WHITE, 0.75f + 0.25f * MathUtils.sin(clock * 5f))
                text("BEST $best", w / 2, h - 335f, 24f, Color.WHITE)
                text("COINS $coins", w / 2, h - 368f, 24f, Color.GOLD)
                text("SKINS", w / 2, 162f, 30f, Color.WHITE)
            }
            State.SHOP -> {
                text("SKINS", w / 2, top - 70f, 48f, Color.WHITE)
                text("COINS $coins", w / 2, top - 135f, 28f, Color.GOLD)
                for ((i, s) in skins.withIndex()) {
                    val y = shopRow(i) + 12f
                    text(s.name, w / 2 - 30f, y, 28f, Color.WHITE)
                    val label = if (s == skin) "IN USE" else if (owned(s)) "SELECT" else "${s.price} COINS"
                    text(label, w / 2 + 115f, y - 3f, 20f, Color.GOLD)
                }
                text("BACK", w / 2, 102f, 30f, Color.WHITE)
            }
            State.PAUSED -> {
                text("PAUSED", w / 2, h / 2 + 100f, 56f, Color.WHITE)
                text("TAP TO RESUME", w / 2, h / 2 + 10f, 28f, Color.GOLD)
            }
            State.DEAD -> {
                text("GAME OVER", w / 2, h / 2 + 230f, 40f, Color.WHITE)
                text("$score", w / 2, h / 2 + 165f, 70f, Color.GOLD)
                text(if (newBest) "NEW BEST!" else "BEST $best", w / 2, h / 2 + 75f, 26f, Color.WHITE)
                text("TAP TO RETRY", w / 2, h / 2 + 25f, 24f, Color.LIME)
            }
            else -> {
                text("$score", w / 2, top - 50f, 64f, Color.WHITE)
                text("BEST $best", w / 2, top - 122f, 20f, Color.WHITE, 0.7f)
                text("${mission.title} $progress/${mission.goal}", w / 2, top - 188f, 16f, Color.WHITE, 0.85f)
                power?.let {
                    val label = if (it == Power.ICE || it == Power.MAGNET) "${it.name} $uses" else it.name
                    text(label, w / 2, top - 238f, 24f, it.color)
                }
            }
        }
        batch.end()
    }

    override fun resize(width: Int, height: Int) {
        world.update(width, height)
        hud.update(width, height, true)
        top = hud.worldHeight - Gdx.graphics.safeInsetTop * hud.worldHeight / maxOf(1, height)
    }

    override fun dispose() {
        shapes.dispose()
        batch.dispose()
        font.dispose()
        scenery.dispose()
        music.dispose()
        sounds.values.forEach { it.dispose() }
    }
}
