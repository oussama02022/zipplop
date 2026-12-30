package com.oussama.zipplop

/** Test builds only: every state of the mascot side by side, drawn by the real game over a real world. */
class Showcase {
    private class Entry(
        val label: String, val pose: Pose = Pose.IDLE, val skin: Skin = Skin.LIME, val power: Power? = null,
        val reaction: Reaction = Reaction.NONE, val charge: Float = 0f, val vy: Float = 0f,
    ) {
        val mascot = Mascot(label.hashCode())
    }

    private val entries = listOf(
        Entry("LIME"), Entry("SKY", skin = Skin.SKY), Entry("VIOLET", skin = Skin.VIOLET), Entry("ROSE", skin = Skin.ROSE),
        Entry("KING", skin = Skin.KING), Entry("CHARGE", Pose.CHARGING, charge = 1f), Entry("JUMP", Pose.JUMPING, vy = 1000f),
        Entry("DESCEND", Pose.JUMPING, vy = -900f),
        Entry("FIRE", power = Power.FIRE, reaction = Reaction.FIRE), Entry("ICE", power = Power.ICE, reaction = Reaction.ICE),
        Entry("RUBBER", power = Power.RUBBER, reaction = Reaction.RUBBER), Entry("SHIELD", power = Power.SHIELD, reaction = Reaction.SHIELD),
        Entry("MAGNET", power = Power.MAGNET, reaction = Reaction.MAGNET), Entry("PERFECT", reaction = Reaction.PERFECT),
        Entry("DAMAGE", Pose.FALLING, reaction = Reaction.DAMAGE, vy = -300f), Entry("FALL", Pose.FALLING, vy = -900f),
        Entry("VICTORY", reaction = Reaction.VICTORY), Entry("DOWN", Pose.DOWN),
    )
    private var clock = 0f
    private var replay = 0f

    fun update(dt: Float) {
        clock += dt
        replay -= dt
        val again = replay <= 0f
        if (again) replay = 1.6f
        for (e in entries) {
            if (again && e.reaction != Reaction.NONE) e.mascot.react(e.reaction)
            val c = e.power?.color ?: e.skin.color
            e.mascot.update(dt, e.pose, e.charge, 0f, e.vy, e.power, c.r, c.g, c.b)
        }
    }

    private fun column(i: Int, width: Float) = width * (i % 3 + 0.5f) / 3f
    private fun row(i: Int, height: Float) = height - 150f - (i / 3) * (height - 170f) / 6f

    fun draw(painter: Painter, width: Float, height: Float) {
        for ((i, e) in entries.withIndex()) {
            val x = column(i, width)
            val y = row(i, height)
            e.mascot.drawShadow(painter, x, y, 0f, 1.2f)
            e.mascot.draw(painter, x, y, e.skin.hat, 1.2f)
        }
    }

    fun labels(width: Float, height: Float, write: (String, Float, Float) -> Unit) {
        for ((i, e) in entries.withIndex()) write(e.label, column(i, width), row(i, height) - 8f)
    }
}
