package com.oussama.zipplop

import com.badlogic.gdx.graphics.Color

const val GROUND = 250f
const val JUMP_TIME = 0.55f
const val JUMP_HEIGHT = 170f
const val BARRIER_HEIGHT = 260f

enum class Power(val color: Color) {
    FIRE(Color.ORANGE), RUBBER(Color.PINK), ICE(Color.CYAN), SHIELD(Color.WHITE), MAGNET(Color.MAGENTA)
}

enum class Kind { NORMAL, CRUMBLE, SPRING }

enum class Mission(val title: String, val goal: Int) {
    PERFECT("PERFECT LANDINGS", 3), COINS("COLLECT COINS", 5), JUMPS("LAND JUMPS", 12)
}

const val CRUMBLE_TIME = 1.8f
const val MISSION_REWARD = 10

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

// Sky colours (bottom, top) of each world, one world every 10 points
class Theme(val bottom: Color, val top: Color, val hill: Color, val stone: Color)

private fun c(hex: String) = Color.valueOf(hex)

val THEMES = listOf(
    Theme(c("3b4a8c"), c("0d1030"), c("252f66"), c("5b6b9a")),
    Theme(c("c45b6a"), c("2a1140"), c("6e2f58"), c("8d5f78")),
    Theme(c("2f8f83"), c("06212b"), c("15564f"), c("4f8279")),
    Theme(c("7b4fc0"), c("120a2e"), c("41277a"), c("73629f")),
)
