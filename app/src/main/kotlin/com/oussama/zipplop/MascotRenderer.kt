package com.oussama.zipplop

import com.badlogic.gdx.Gdx
import com.badlogic.gdx.graphics.Color
import com.badlogic.gdx.graphics.g2d.SpriteBatch
import com.badlogic.gdx.graphics.g2d.TextureAtlas
import com.badlogic.gdx.graphics.g2d.TextureRegion
import com.badlogic.gdx.utils.Disposable

/** Puts the mascot's grids on screen through a SpriteBatch. [shared] supplies effects like sparkles. */
class MascotRenderer(private val batch: SpriteBatch, private val shared: TextureAtlas) : Painter, Disposable {
    private val atlas = TextureAtlas(Gdx.files.internal("mascot.atlas"))
    private val regions = HashMap<String, TextureRegion>()
    private var vertices = FloatArray(10 * 10 * 20)

    private fun region(name: String) = regions.getOrPut(name) {
        atlas.findRegion(name) ?: shared.findRegion(name) ?: error("Missing sprite: $name")
    }

    override fun mesh(region: String, cols: Int, rows: Int, xy: FloatArray, uv: FloatArray, r: Float, g: Float, b: Float, a: Float) {
        val picture = region(region)
        val count = cols * rows * 20
        if (vertices.size < count) vertices = FloatArray(count)
        val color = Color.toFloatBits(r, g, b, a.coerceIn(0f, 1f))
        val du = picture.u2 - picture.u
        val dv = picture.v2 - picture.v
        var v = 0
        fun corner(i: Int) {
            vertices[v++] = xy[i]
            vertices[v++] = xy[i + 1]
            vertices[v++] = color
            vertices[v++] = picture.u + uv[i] * du
            vertices[v++] = picture.v + uv[i + 1] * dv
        }
        for (row in 0 until rows) for (col in 0 until cols) {
            val i = (row * (cols + 1) + col) * 2
            val below = i + (cols + 1) * 2
            corner(i)
            corner(i + 2)
            corner(below + 2)
            corner(below)
        }
        batch.draw(picture.texture, vertices, 0, count)
    }

    override fun dispose() = atlas.dispose()
}
