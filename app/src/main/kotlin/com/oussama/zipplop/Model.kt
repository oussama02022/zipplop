package com.oussama.zipplop

import com.badlogic.gdx.graphics.Color

const val GROUND = 250f
const val JUMP_TIME = 0.55f
const val JUMP_HEIGHT = 170f
const val BARRIER_HEIGHT = 260f

enum class Power(val color: Color) {
    FIRE(Color.ORANGE), RUBBER(Color.PINK), ICE(Color.CYAN), SHIELD(Color.valueOf("9fd4ff")), MAGNET(Color.MAGENTA)
}

enum class Kind { NORMAL, CRUMBLE, SPRING }

enum class Mission(val title: String, val goal: Int) {
    PERFECT("PERFECT LANDINGS", 3), COINS("COLLECT COINS", 5), JUMPS("LAND JUMPS", 12)
}

const val CRUMBLE_TIME = 1.8f
const val MISSION_REWARD = 10
const val POINTS_PER_WORLD = 30

enum class State { MENU, SHOP, IDLE, CHARGING, JUMPING, FALLING, DEAD, PAUSED }

enum class Hat { NONE, CAP, GLASSES, BOW, CROWN }

enum class Skin(val color: Color, val hat: Hat, val price: Int) {
    LIME(Color.valueOf("5ee04a"), Hat.NONE, 0),
    SKY(Color.valueOf("4aa8ff"), Hat.CAP, 10),
    VIOLET(Color.valueOf("a678ff"), Hat.GLASSES, 25),
    ROSE(Color.valueOf("ff6f8f"), Hat.BOW, 50),
    KING(Color.valueOf("ffc83d"), Hat.CROWN, 100),
}

// barrierX: a wooden wall in the gap before this platform. range > 0: the platform moves
class Platform(
    var x: Float,
    val w: Float,
    var orb: Power? = null,
    var barrierX: Float? = null,
    var range: Float = 0f,
) {
    val baseX = x
    var phase = 0f
    var coin = false
    var kind = Kind.NORMAL
    var dip = 0f
    var crumble = -1f // seconds left once touched; -1 = not touched
    var drop = 0f
    val gone get() = kind == Kind.CRUMBLE && crumble == 0f
    operator fun contains(px: Float) = px >= x - w / 2 && px <= x + w / 2
}

class Particle(var x: Float, var y: Float, val vx: Float, var vy: Float, val color: Color, var life: Float)

class Popup(val text: String, val x: Float, var y: Float, val color: Color, var life: Float = 1f)

class TrailDot(val x: Float, val y: Float, var life: Float = 0.25f)

// One world every POINTS_PER_WORLD points. Its painted layers are <name>_sky/far/mid/near.png
class Theme(val name: String, val rock: Color, val grass: Color, val weather: Int, val snow: Float = 0f)

val THEMES = listOf(
    Theme("forest", Color(1f, 1f, 1f, 1f), Color(1f, 1f, 1f, 1f), 2),
    Theme("sunset", Color(1f, 0.78f, 0.68f, 1f), Color(1f, 0.72f, 0.45f, 1f), 1),
    Theme("night", Color(0.55f, 0.65f, 0.95f, 1f), Color(0.42f, 0.62f, 0.8f, 1f), 0),
    Theme("snow", Color(0.82f, 0.9f, 1f, 1f), Color(0.8f, 0.92f, 1f, 1f), 3, snow = 1f),
)
