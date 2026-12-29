package com.oussama.zipplop

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.Texture
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.utils.Disposable

private const val LAYER = 1000f
private const val ROCK = 650f

/** The painted pictures (see tools/paint.py). */
class Scenery : Disposable {
    private val textures = mutableMapOf<String, Texture>()
    private val tint = Color()

    private fun get(name: String) = textures.getOrPut(name) {
        Texture(Gdx.files.internal("$name.png")).apply {
            setFilter(Texture.TextureFilter.Linear, Texture.TextureFilter.Linear)
        }
    }

    init {
        // Load everything up front, so a new world never stutters
        for (t in THEMES) for (part in listOf("sky", "far", "mid", "near")) get("${t.name}_$part")
    }

    fun background(batch: SpriteBatch, w: Float, h: Float, scroll: Float, theme: Theme, alpha: Float) {
        batch.setColor(1f, 1f, 1f, alpha)
        batch.draw(get("${theme.name}_sky"), 0f, 0f, w, h)
        val y = minOf(0f, h / 2 - 520f)
        layer(batch, get("${theme.name}_far"), w, y - 0f, scroll * 0.08f)
        layer(batch, get("${theme.name}_mid"), w, y, scroll * 0.22f)
        layer(batch, get("${theme.name}_near"), w, y, scroll * 0.45f)
        batch.setColor(Color.WHITE)
    }

    private fun layer(batch: SpriteBatch, texture: Texture, w: Float, y: Float, scroll: Float) {
        var x = -(((scroll % LAYER) + LAYER) % LAYER)
        while (x < w) {
            batch.draw(texture, x, y, LAYER, LAYER)
            x += LAYER
        }
    }

    fun platform(batch: SpriteBatch, p: Platform, theme: Theme, x: Float, sink: Float) {
        tint.set(theme.rock)
        if (p.kind == Kind.CRUMBLE) tint.set(1f, 0.74f, 0.45f, 1f)
        if (p.range > 0f) tint.set(0.62f, 0.8f, 1f, 1f)
        batch.color = tint
        val rock = get("rock${kotlin.math.abs(p.baseX.toInt()) % 3}")
        batch.draw(rock, x - p.w / 2, GROUND - ROCK - sink, p.w, ROCK)
        batch.color = Color.WHITE
        val grass = get(if (theme.snowy) "grass_snow" else "grass")
        val gw = p.w + 20f
        val gh = gw * 96f / 256f
        batch.draw(grass, x - gw / 2, GROUND + gw * 40f / 256f - gh - sink, gw, gh)
    }

    fun jelly(batch: SpriteBatch, x: Float, y: Float, squash: Float, body: Color) {
        val w = 50f + 28f * squash
        val h = 50f - 23f * squash
        batch.color = body
        batch.draw(get("jelly"), x - w / 2, y - 2f, w, h)
        batch.color = Color.WHITE
        batch.draw(get("shine"), x - w / 2, y - 2f, w, h)
    }

    override fun dispose() {
        textures.values.forEach { it.dispose() }
    }
}
