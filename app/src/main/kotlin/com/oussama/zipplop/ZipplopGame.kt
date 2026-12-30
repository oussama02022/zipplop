package com.oussama.zipplop

import com.badlogic.gdx.ApplicationAdapter
import com.badlogic.gdx.Gdx
import com.badlogic.gdx.Input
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

class ZipplopGame(
    private val startWorld: Int = 0,
    private val tourSeconds: Int = 0,
    private val showcaseMode: Boolean = false,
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
    private lateinit var painter: MascotRenderer
    private val hero = Mascot()
    private val panelHero = Mascot(11) // on the game-over panel
    private val shopHeroes = Skin.values().map { Mascot(20 + it.ordinal) }
    private var showcase: Showcase? = null
    private var celebratedBest = false
    private var shake = 0f
    private val fx = Fx()
    private var scorePulse = 0f
    private val sounds = mutableMapOf<String, Sound>()
    private lateinit var scenery: Scenery
    private lateinit var environment: Environment
    private var world1 = 0 // world being shown
    private var previousWorld = 0
    private var worldMix = 1f
    private lateinit var art: Art
    private lateinit var music: Music
    private val popups = mutableListOf<Popup>()
    private val touch = Vector2()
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
    private var made = 0
    private var uses = 0
    private var mission = Mission.PERFECT
    private var progress = 0

    override fun create() {
        shapes = ShapeRenderer()
        batch = SpriteBatch()
        art = Art(shapes)
        scenery = Scenery()
        environment = Environment(scenery.atlas)
        painter = MascotRenderer(batch, scenery.atlas)
        if (showcaseMode) showcase = Showcase()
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
        Gdx.input.setCatchKey(Input.Keys.BACK, true)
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
        fx.clear()
        scorePulse = 0f
        popups.clear()
        combo = 0
        newBest = false
        fade = 1f
        celebratedBest = false
        hero.reset()
        panelHero.reset()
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

    // Returns true when the touch was on the sound button
    private fun soundButton(): Boolean {
        if (!Gdx.input.justTouched()) return false
        hud.unproject(touch.set(Gdx.input.x.toFloat(), Gdx.input.y.toFloat()))
        if (touch.dst(hud.worldWidth - 50f, hud.worldHeight - 60f) > 45f) return false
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
        prefs.flush()
    }

    private fun owned(s: Skin) = s.price == 0 || Gdx.app.getPreferences("zipplop").getBoolean("own_${s.name}", false)

    private fun tapped(cx: Float, cy: Float, w: Float, h: Float): Boolean {
        if (!Gdx.input.justTouched()) return false
        hud.unproject(touch.set(Gdx.input.x.toFloat(), Gdx.input.y.toFloat()))
        return kotlin.math.abs(touch.x - cx) <= w / 2 && kotlin.math.abs(touch.y - cy) <= h / 2
    }

    private fun shopRow(i: Int) = hud.worldHeight - 250f - i * 95f

    private fun shop() {
        for ((i, s) in Skin.values().withIndex()) {
            if (!tapped(hud.worldWidth / 2, shopRow(i), 380f, 80f)) continue
            if (!owned(s)) {
                if (coins < s.price) return play("land")
                coins -= s.price
                val prefs = Gdx.app.getPreferences("zipplop")
                prefs.putBoolean("own_${s.name}", true)
                prefs.flush()
            }
            skin = s
            save()
            shopHeroes[i].react(Reaction.VICTORY)
            play("power")
        }
        if (tapped(hud.worldWidth / 2, 90f, 220f, 70f)) state = State.MENU
    }

    private val playing get() = state == State.IDLE || state == State.CHARGING || state == State.JUMPING || state == State.FALLING

    private fun pauseGame() {
        if (!playing) return
        resumeState = if (state == State.CHARGING) State.IDLE else state
        state = State.PAUSED
    }

    override fun pause() {
        pauseGame()
    }

    private fun backKey() {
        when {
            state == State.SHOP -> state = State.MENU
            state == State.MENU -> Gdx.app.exit()
            playing -> pauseGame()
            else -> {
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
                    fx.collapse(p.x, p.w)
                    if (i == current && (state == State.IDLE || state == State.CHARGING)) {
                        state = State.FALLING
                        fallSpeed = 0f
                    }
                }
            }
            if (p.crumble > 0f) fx.crumbling(p.x, p.w)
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
        hero.jump()
        fx.takeOff(x, y, power?.color ?: skin.color, charge / 1.2f)
        play("jump")
    }

    private fun update(dt: Float) {
        clock += dt
        fade = maxOf(0f, fade - dt * 3f)
        if (Gdx.input.isKeyJustPressed(Input.Keys.BACK)) backKey()
        val pressedSound = soundButton()
        if (state == State.PAUSED) {
            if (!pressedSound && Gdx.input.justTouched()) state = resumeState
            return
        }
        movePlatforms(dt)
        if (playing && tapped(50f, hud.worldHeight - 60f, 80f, 80f)) pauseGame()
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
                    fx.collect(x, y, Color.PINK)
                    startJump(130f, JUMP_HEIGHT * 0.6f)
                    hero.react(Reaction.RUBBER)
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

        fx.update(dt)
        scorePulse = maxOf(0f, scorePulse - dt * 2.5f)
        for (q in popups) {
            q.y += 60f * dt
            q.life -= dt
        }
        popups.removeAll { it.life <= 0f }
        if (state == State.JUMPING) fx.trail(x, y + 22f)
        if (state == State.CHARGING) fx.charging(x, y, charge / 1.2f, power?.color ?: skin.color, dt)
        else if (state == State.IDLE || state == State.JUMPING) power?.let { fx.aura(it, x, y, dt) }
        updateMascots(dt)
        shake = maxOf(0f, shake - dt * 30f)
        val toured = if (tourSeconds > 0) (clock / tourSeconds).toInt() else 0
        val wanted = (score / 10 + startWorld + toured) % THEMES.size
        if (wanted != world1) {
            previousWorld = world1
            world1 = wanted
            worldMix = 0f
        }
        worldMix = minOf(1f, worldMix + dt * 0.45f)
        cameraX = MathUtils.lerp(cameraX, x + 140f, minOf(1f, 6f * dt))
    }

    private fun updateMascots(dt: Float) {
        val pose = when (state) {
            State.CHARGING -> Pose.CHARGING
            State.JUMPING -> Pose.JUMPING
            State.FALLING -> Pose.FALLING
            State.DEAD -> Pose.DOWN
            else -> Pose.IDLE
        }
        var vx = 0f
        var vy = 0f
        if (state == State.JUMPING) {
            val t = minOf(time / JUMP_TIME, 1f)
            vx = (targetX - startX) / JUMP_TIME
            vy = (GROUND - startY + 4 * arc * (1 - 2 * t)) / JUMP_TIME
        } else if (state == State.FALLING) {
            vy = -fallSpeed
        }
        val color = power?.color ?: skin.color
        hero.update(dt, pose, charge / 1.2f, vx, vy, power, color.r, color.g, color.b)

        if (state == State.DEAD) {
            if (newBest && (deadTime % 2.2f) < dt) panelHero.react(Reaction.VICTORY)
            val c = skin.color
            panelHero.update(dt, if (newBest) Pose.IDLE else Pose.DOWN, 0f, 0f, 0f, null, c.r, c.g, c.b)
        }
        if (state == State.SHOP) for ((i, s) in Skin.values().withIndex()) {
            shopHeroes[i].update(dt, Pose.IDLE, 0f, 0f, 0f, null, s.color.r, s.color.g, s.color.b)
        }
        showcase?.update(dt)

        // Beating the best score is worth a little dance, once per run
        if (!celebratedBest && best > 0 && score > best && state == State.IDLE) {
            celebratedBest = true
            hero.react(Reaction.VICTORY)
        }
    }

    // The shield puts the jelly back on a safe platform
    private fun rescue() {
        power = null
        if (platforms[current].gone) current++
        val p = platforms[current]
        platforms.getOrNull(current + 1)?.barrierX = null
        x = p.x
        y = GROUND
        state = State.IDLE
        hero.react(Reaction.SAVED)
        fx.collect(x, y + 20f, Color.WHITE)
        popups.add(Popup("SAVED!", x, y + 100f, Color.WHITE))
        play("power")
    }

    private fun advance(type: Mission, amount: Int = 1) {
        if (mission != type) return
        progress += amount
        if (progress < mission.goal) return
        coins += MISSION_REWARD
        popups.add(Popup("MISSION DONE +$MISSION_REWARD COINS", x, y + 150f, Color.GOLD))
        play("perfect")
        hero.react(Reaction.VICTORY)
        progress = 0
        mission = Mission.values()[(mission.ordinal + 1) % Mission.values().size]
    }

    private fun takeCoin(p: Platform) {
        if (!p.coin) return
        p.coin = false
        coins++
        hero.react(Reaction.COIN)
        fx.coin(p.x, GROUND + 38f)
        popups.add(Popup("+1 COIN", p.x, GROUND + 70f, Color.GOLD))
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
                    hero.react(Reaction.FIRE)
                    score += 1
                    popups.add(Popup("BURN! +1", wall, y + 60f, Color.ORANGE))
                    shake = 8f
                    fx.burnWall(wall, y + 20f)
                    play("burn")
                } else {
                    x = wall - 25f
                    hero.react(Reaction.DAMAGE)
                    fx.burst(x, y + 20f, skin.color, 16)
                    fx.hitWall(wall, y + 10f)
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
        hero.land(false)
        val p = platforms[to]
        p.dip = 1f
        fx.land(x, y)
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
            hero.react(if (combo % 3 == 0) Reaction.VICTORY else Reaction.PERFECT)
            popups.add(Popup(if (combo > 1) "PERFECT x$combo  +$points" else "PERFECT +$points", x, y + 80f, Color.GOLD))
            fx.perfect(x, y, combo)
            scorePulse = 1f
            play("perfect")
        } else {
            combo = 0
            score += 1
            scorePulse = 0.45f
            popups.add(Popup("+1", x, y + 80f, Color.WHITE))
            play("land")
        }
        takeCoin(p)
        p.orb?.let {
            power = it
            uses = if (it == Power.MAGNET) 5 else 3
            p.orb = null
            hero.react(Reaction.valueOf(it.name))
            popups.add(Popup("${it.name}!", x, y + 120f, it.color))
            fx.collect(x, y + 30f, it.color)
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
            popups.add(Popup("BOING!", x, y + 130f, Color.RED))
        }
    }

    private fun die() {
        state = State.DEAD
        deadTime = 0f
        combo = 0
        fx.splash(x, skin.color)
        save()
        play("die")
        if (score > best) {
            newBest = true
            best = score
            val prefs = Gdx.app.getPreferences("zipplop")
            prefs.putInteger("best", best)
            prefs.flush()
        }
    }

    override fun render() {
        update(minOf(Gdx.graphics.deltaTime, 1f / 30f))
        ScreenUtils.clear(0f, 0f, 0f, 1f)

        val theme = THEMES[world1]

        // Painted background, in screen coordinates
        environment.stream(world1, previousWorld, worldMix)
        hud.apply(true)
        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        environment.background(batch, hud.worldWidth, hud.worldHeight, cameraX, clock, world1, previousWorld, worldMix)
        batch.end()

        // Game world
        world.apply()
        world.camera.position.set(
            cameraX + MathUtils.random(-shake, shake),
            400f + MathUtils.random(-shake, shake),
            0f,
        )
        world.camera.update()
        batch.projectionMatrix = world.camera.combined
        batch.begin()
        for (p in platforms) {
            if (p.drop > 900f) continue
            val px = p.x + art.shake(p, clock)
            // While the world changes, the old stone fades into the new
            if (worldMix < 1f) scenery.platform(batch, p, THEMES[previousWorld], px, art.sink(p), clock)
            scenery.platform(batch, p, theme, px, art.sink(p), clock, worldMix)
        }
        batch.end()
        shapes.projectionMatrix = world.camera.combined
        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        for (p in platforms) art.platform(p, clock)
        val color = power?.color ?: skin.color
        val dip = if (state == State.IDLE || state == State.CHARGING) 7f * MathUtils.sin(platforms[current].dip * MathUtils.PI) else 0f
        shapes.end()

        batch.begin()
        for (p in platforms) {
            if (p.drop > 900f) continue
            p.orb?.let { scenery.orb(batch, it, p.x, GROUND + 70f + 6f * MathUtils.sin(clock * 3f + p.baseX), clock) }
            if (p.coin) scenery.coin(batch, p.x, coinY(p), clock)
        }
        fx.drawTrail(batch, scenery, color)
        // A power's glow goes behind the jelly, so it never washes out the face
        power?.let {
            batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE)
            scenery.light(batch, x, y + 26f, 62f, it.color, 0.4f)
            batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
        }
        if (showcase == null) {
            if (platforms.any { x in it } && state != State.FALLING && state != State.DEAD) {
                hero.drawShadow(painter, x, GROUND - dip, y - GROUND)
            }
            // Trembles when the charge is nearly full
            val strain = if (state == State.CHARGING) maxOf(0f, charge / 1.2f - 0.7f) * 4f else 0f
            hero.draw(painter, x + strain * MathUtils.sin(clock * 55f), y - dip, skin.hat)
        }
        batch.end()

        if (state == State.CHARGING) {
            Gdx.gl.glEnable(GL20.GL_BLEND)
            shapes.begin(ShapeRenderer.ShapeType.Filled)
            art.powerBar(x, y + 74f, charge)
            shapes.end()
        }

        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        fx.drawShapes(shapes)
        shapes.end()

        batch.begin()
        fx.drawSprites(batch, scenery)
        // Glows use additive blending
        batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE)
        for (p in platforms) {
            if (p.drop > 900f) continue
            val pulse = MathUtils.sin(clock * 4f + p.baseX)
            p.orb?.let { scenery.light(batch, p.x, GROUND + 70f + 6f * MathUtils.sin(clock * 3f + p.baseX), 46f + 5f * pulse, it.color, 0.45f) }
            if (p.coin) scenery.light(batch, p.x, coinY(p), 26f + 4f * pulse, Color.GOLD, 0.35f)
        }
        batch.setBlendFunction(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)
        batch.end()

        hud.apply(true)
        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        environment.foreground(batch, hud.worldWidth, hud.worldHeight, cameraX, clock, world1, previousWorld, worldMix)
        batch.end()
        // The batch leaves its last blend mode in OpenGL; the HUD shapes need the normal one
        Gdx.gl.glBlendFunc(GL20.GL_SRC_ALPHA, GL20.GL_ONE_MINUS_SRC_ALPHA)

        drawHud()
    }

    private fun coinY(p: Platform) = GROUND + 38f + 4f * MathUtils.sin(clock * 3f + p.baseX)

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
        if (showcase != null) {
            hud.apply(true)
            batch.projectionMatrix = hud.camera.combined
            batch.begin()
            showcase!!.draw(painter, hud.worldWidth, hud.worldHeight)
            showcase!!.labels(hud.worldWidth, hud.worldHeight) { label, lx, ly -> text(label, lx, ly, 16f, Color.WHITE) }
            batch.end()
            return
        }
        // Floating texts follow the world
        world.apply()
        batch.projectionMatrix = world.camera.combined
        batch.begin()
        for (q in popups) {
            // Grows past its size, then settles
            val age = 1f - q.life
            val pop = if (age < 0.12f) 0.6f + age * 5f else maxOf(1f, 1.2f - (age - 0.12f) * 2f)
            val size = if (q.text.startsWith("PERFECT")) 30f else 24f
            text(q.text, q.x, q.y, size * pop, q.color, minOf(1f, q.life * 2f))
        }
        batch.end()

        hud.apply(true)
        val w = hud.worldWidth
        val h = hud.worldHeight
        shapes.projectionMatrix = hud.camera.combined
        Gdx.gl.glEnable(GL20.GL_BLEND)
        shapes.begin(ShapeRenderer.ShapeType.Filled)
        if (playing) art.progress(w / 2, h - 178f, 160f, progress.toFloat() / mission.goal)
        val left = 1f - minOf(1f, deadTime / 0.45f)
        val slide = if (state == State.DEAD) -90f * left * left * left else 0f
        val shown = 1f - left
        if (state == State.DEAD) {
            art.fade(w, h, 0.3f * shown)
            art.panel(w / 2 - 180f, h / 2 - 20f + slide, 360f, 280f, 0.6f * shown)
        }
        art.speaker(w - 50f, h - 60f, muted)
        if (playing) art.pauseIcon(50f, h - 60f)
        if (state == State.MENU) art.button(w / 2, 150f, 220f, 70f, Color.ROYAL)
        if (state == State.SHOP) {
            art.fade(w, h, 0.6f)
            art.speaker(w - 50f, h - 60f, muted)
            for ((i, s) in Skin.values().withIndex()) {
                val y = shopRow(i)
                art.button(w / 2, y, 380f, 80f, if (s == skin) Color.FOREST else Color.DARK_GRAY)
            }
            art.button(w / 2, 90f, 220f, 70f, Color.ROYAL)
            shapes.end()
            batch.projectionMatrix = hud.camera.combined
            batch.begin()
            for ((i, s) in Skin.values().withIndex()) {
                val jx = w / 2 - 138f
                val jy = shopRow(i) - 30f
                shopHeroes[i].drawShadow(painter, jx, jy, 0f, 0.9f)
                shopHeroes[i].draw(painter, jx, jy, s.hat, 0.9f)
            }
            batch.end()
            Gdx.gl.glEnable(GL20.GL_BLEND)
            shapes.begin(ShapeRenderer.ShapeType.Filled)
        }
        if (state == State.PAUSED) art.fade(w, h, 0.55f)
        if (fade > 0f) art.fade(w, h, fade * fade)
        shapes.end()

        batch.projectionMatrix = hud.camera.combined
        batch.begin()
        if (state == State.DEAD) {
            panelHero.drawShadow(painter, w / 2, h / 2 + 260f + slide, 0f, 1.4f)
            panelHero.draw(painter, w / 2, h / 2 + 260f + slide, skin.hat, 1.4f)
        }
        when (state) {
            State.MENU -> {
                text("ZIPPLOP", w / 2, h - 210f, 80f, Color.LIME)
                text("HOLD TO CHARGE, RELEASE TO JUMP", w / 2, h - 310f, 19f, Color.WHITE)
                text("TAP TO PLAY", w / 2, h - 455f, 34f, Color.GOLD, 0.6f + 0.4f * MathUtils.sin(clock * 5f))
                text("BEST $best", w / 2, h - 355f, 24f, Color.WHITE)
                text("COINS $coins", w / 2, h - 390f, 24f, Color.GOLD)
                text("SKINS", w / 2, 162f, 30f, Color.WHITE)
            }
            State.SHOP -> {
                text("SKINS", w / 2, h - 80f, 48f, Color.WHITE)
                text("COINS $coins", w / 2, h - 145f, 28f, Color.GOLD)
                for ((i, s) in Skin.values().withIndex()) {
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
                text("GAME OVER", w / 2, h / 2 + 230f + slide, 40f, Color.WHITE)
                text("$score", w / 2, h / 2 + 165f + slide, 70f, Color.GOLD)
                text(if (newBest) "NEW BEST!" else "BEST $best", w / 2, h / 2 + 75f + slide, 26f, Color.WHITE)
                text("TAP TO RETRY", w / 2, h / 2 + 25f + slide, 24f, Color.LIME)
            }
            else -> {
                text("$score", w / 2, h - 50f, 64f * (1f + 0.3f * scorePulse), if (scorePulse > 0.5f) Color.GOLD else Color.WHITE)
                text("BEST $best", w / 2, h - 122f, 20f, Color.WHITE, 0.7f)
                text("${mission.title} $progress/${mission.goal}", w / 2, h - 188f, 16f, Color.WHITE, 0.85f)
                power?.let {
                    val label = if (it == Power.ICE || it == Power.MAGNET) "${it.name} $uses" else it.name
                    text(label, w / 2, h - 220f, 24f, it.color)
                }
            }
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
        scenery.dispose()
        painter.dispose()
        environment.dispose()
        music.dispose()
        sounds.values.forEach { it.dispose() }
    }
}
