"""Adds the same frame counter to the v0.6 sources, for a fair speed comparison."""
import sys
p = sys.argv[1] + "/app/src/main/kotlin/com/oussama/zipplop/ZipplopGame.kt"
s = open(p).read()
s = s.replace("    override fun render() {\n", """    private var statTime = 0f
    private var statFrames = 0

    override fun render() {
        statTime += Gdx.graphics.deltaTime
        statFrames++
        if (statTime >= 5f) {
            Gdx.app.log("PERF", "fps=${(statFrames / statTime).toInt()} v06")
            statTime = 0f
            statFrames = 0
        }
""", 1)
assert "statFrames++" in s
open(p, "w").write(s)
